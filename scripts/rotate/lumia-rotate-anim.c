/*
 * lumia-rotate-anim: turns the Lumia 950's X screen for lumia-rotate, with an animation and without the panel going
 * dark.
 *
 * Built 2026-12-21 (user: "i want the turns smooth its like the desktop reorganizes itself / i need that animation
 * that pulls in the desktop and switches it"). lumia-rotate runs it as the desktop's user for each turn:
 *   lumia-rotate-anim [--no-anim | --still] [--verbose] OUTPUT normal|left|right|inverted
 *
 * The dark panel: between portrait (1440x2560) and landscape (2560x1440), xrandr --rotate switches the output off,
 * because the old picture does not fit in the new screen size. The panel driver then puts the panel to sleep and
 * sets the DSI links up again: 0.5-0.67 s of black on each sideways turn of rotation build 2. Here the screen first
 * grows to a square (2560x2560) that holds both, then the output turns (same mode: only the picture changes, as on
 * a 180 degree turn, which never went dark), then the screen shrinks to its new size. All three happen under one
 * server grab.
 *
 * The animation uses X RENDER, which the X server draws on the GPU (glamor); KWin composites the window:
 *  1. copies what is on the screen (the root window with everything on it) into a pixmap;
 *  2. covers the screen with a window (override-redirect: KWin does not manage it) showing that copy unchanged,
 *     then waits until KWin has drawn it (the root window's damage goes quiet);
 *  3. pulls the copy in from the screen's edges to 92% of its size (a dark border shows), in 0.15 s: the first
 *     sign of the turn;
 *  4. turns the screen as above, drawing the same picture for the new orientation into the window and straight
 *     onto the screen (each resize clears the screen until KWin draws again): the picture does not move;
 *  5. holds it while Plasma lays the desktop out again, at least 0.45 s after the screen turned, until no top-level
 *     window has changed for 0.25 s and, for 0.2 s:
 *     - on a turn between portrait and landscape: the desktop window (plasmashell's, _NET_WM_WINDOW_TYPE_DESKTOP)
 *       covers the new screen and its newly uncovered part is painted: 5 of 9 small spots there (4x4 pixels, read
 *       with GetImage) not black. Plasma redraws its wallpaper image for the new size seconds after the windows
 *       have moved (build 2's test: the rest of the screen stayed black). At most 3 s;
 *     - otherwise (a half turn, or no desktop window): plasmashell, kwin_x11 and Xorg back within 40% of a core of
 *       the CPU use they had before the turn. At most 1.2 s;
 *  6. turns the copy a quarter (or half) turn, so that it ends upright for the user, while fading the window out
 *     into the new desktop (_NET_WM_WINDOW_OPACITY, which KWin applies): 0.42 s.
 * Frames are drawn at 30 Hz: on build 1's test KWin showed only 12-30 of the 60 drawn each second.
 * Build 1 (same day) shrank the copy to fit the new screen (to 0.56) and its hold always ran to 1.6 s (the desktop's
 * processes use ~100% of a core even when settled), ~3.3 s a turn; the user: "the animation is too extreme i just
 * wanted it like windows devices tablets where only the edges Detouch and pull in on rotation".
 * --no-anim does step 4 only (the turn without the dark panel).
 * --still (2026-12-22; user: "lets remove the animation as well", then "Saw black areas" with --no-anim: the part of
 * the new screen the desktop had not drawn yet): steps 1, 2, 4 and 5 with the copy at its full size (no pull-in),
 * then the window goes at once (made transparent for one KWin frame, so no close effect shows): the picture stays as
 * it was until the new layout is drawn, then the new desktop appears in one cut. No motion, no fade.
 * Its first test ("Still see black"): the cut came 0.6-0.7 s after the turn, as soon as the new part showed any
 * colour. Plasma 5.26's image wallpaper keeps each picture at the size it had when it was made, so after a turn the
 * new part is its black background until a picture for the new size is decoded and faded in over it (~1 s). So with
 * --still the hold (step 5) between portrait and landscape also waits until that part stops changing: the 9 spots'
 * brightness added up moves by at most 2% (or 4) for 2 samples (0.2 s) in a row; at most 3.5 s.
 *
 * Build 3 (same day) added the wait for the desktop's new part (step 5); the lumia overlay also gives the default
 * wallpaper (North, one 5120x2880 PNG) 2560x1440 and 1440x2560 JPEG copies, which Plasma picks for the screen's
 * size, so that it has a quarter of the pixels to decode on each turn.
 *
 * Build 4 (2026-12-21; user: "still a bit glitchy when turning not smooth a slight black flash", then "Add the kernel
 * fix too"). The flash: each resize and each rotation makes Xorg show a NEW buffer, cleared, and the panel (command
 * mode: a frame per commit) gets that black frame. The picture drawn onto it went to the panel only when the server
 * next went idle, and on turns to landscape that was after the rotation, whose new shadow buffer msm refreshed only
 * 200 ms later: black for most of the switch. Now step 4 syncs after each step's drawing while the grab holds (the
 * server goes idle: Xorg sends the drawing to the panel), and msm patch #53 shows a new buffer's first GPU drawing at
 * once. Diagnostics for the slow turns to landscape (the hold ran to its 3 s cap): every desktop window is listed and
 * the hold follows the one that covers the new screen; with --verbose each 0.1 s sample logs that window's new part
 * and a row of 8 spots across the new screen (# painted, . dark); the image files plasmashell has open during the
 * hold are listed with when they were seen (read from /proc/PID/fd).
 *
 * Build 5 (same day): logs the switch steps' times on CLOCK_MONOTONIC (to line them up with msm's #53/#54 lines in
 * the kernel log). The overlay adds the landscape wallpaper copy again as 5120x2880.jpg (Plasma, at QT_SCALE_FACTOR
 * 2, asks for twice the screen and had picked the 16.6 MB PNG on every turn to landscape).
 *
 * It writes nothing to hardware; it only talks to the X server. The window and the server grab end with the
 * process, and it gives up after 6 s (SIGALRM).
 *
 * Exit codes: 0 turned (rotation and screen size read back); 1 nothing changed (usage, no display, the output or
 * rotation is not there); 2 the turn failed and the screen is back as it was (read back); 3 the turn failed and the
 * screen was not read back as either; 4 gave up after 6 s.
 */
#define _GNU_SOURCE
#include <math.h>

/* ---- Geometry. No X here: the PC test builds this part alone (-DANIM_GEOMETRY_ONLY). ---- */

/* RandR's rotation bits (checked against Xrandr.h below). */
enum { ROT_0 = 1, ROT_90 = 2, ROT_180 = 4, ROT_270 = 8, ROT_MASK = 15 };

#define PULL_MS 150.0       /* the copy pulls in from the edges */
#define PULL_SCALE 0.92     /* to this share of its size */
#define SPIN_MS 420.0       /* then turns while the window fades out */
#define FADE_FROM 0.15      /* the fade runs over this part of the turn */
#define FADE_TO 0.9
#define HOLD_MIN_MS 450.0   /* the hold, counted from the end of the screen's turn */
#define HOLD_MAX_MS 1200.0
#define HOLD_SIDE_MAX_MS 3000.0 /* when it waits for the desktop's new part to be painted */
#define HOLD_STILL_MAX_MS 3500.0 /* --still: when it also waits for that part to stop changing */
#define STEADY_SAMPLES 2    /* --still: the new part's spots unchanged for this many 0.1 s samples in a row */
#define STEADY_MIN 4        /* unchanged: the spots' summed brightness moved by at most this, or by 1/STEADY_DIV */
#define STEADY_DIV 50       /* of it (2%; Plasma fades a new wallpaper in by ~10% each 0.1 s) */
#define SPOTS 9             /* spots checked in the desktop's new part: 3 x 3 */
#define SPOT_PX 4           /* each SPOT_PX x SPOT_PX pixels */
#define SPOT_DARK 8         /* a spot is dark when none of its pixels has a colour channel above this: the part
                               not painted yet is black (0); North's darkest spots measure 24-26 */
#define BUSY_MARGIN 40.0    /* settled: the desktop's processes at most this many % of a core above their level
                               before the turn */
#define CONF_QUIET_MS 250.0 /* and no top-level window changed for this long */
#define QUIET_SAMPLES 2     /* of 0.1 s each, in a row */
#define ROW_SPOTS 8         /* diagnostics: spots along the middle of the new screen's long side */

/* x' = a x + b y + c, y' = d x + e y + f */
typedef struct { double a, b, c, d, e, f; } Aff;

static Aff aff(double a, double b, double c, double d, double e, double f)
{
    Aff m = { a, b, c, d, e, f };
    return m;
}

/* p after q */
static Aff aff_mul(Aff p, Aff q)
{
    return aff(p.a * q.a + p.b * q.d, p.a * q.b + p.b * q.e, p.a * q.c + p.b * q.f + p.c,
               p.d * q.a + p.e * q.d, p.d * q.b + p.e * q.e, p.d * q.c + p.e * q.f + p.f);
}

static Aff aff_inv(Aff m)
{
    double det = m.a * m.e - m.b * m.d;
    double a = m.e / det, b = -m.b / det, d = -m.d / det, e = m.a / det;
    return aff(a, b, -(a * m.c + b * m.f), d, e, -(d * m.c + e * m.f));
}

/* Screen coordinates -> panel coordinates for a RandR rotation; the panel (the mode) is pw x ph. Continuous
 * coordinates: pixel centres at +0.5, as RENDER samples them. */
static Aff screen_to_panel(int rot, double pw, double ph)
{
    switch (rot & ROT_MASK) {
    case ROT_90:  return aff(0, 1, 0, -1, 0, ph);    /* left: the picture turned a quarter anticlockwise */
    case ROT_180: return aff(-1, 0, pw, 0, -1, ph);
    case ROT_270: return aff(0, -1, pw, 1, 0, 0);    /* right: a quarter clockwise */
    default:      return aff(1, 0, 0, 0, 1, 0);
    }
}

static int quarter(int rot)
{
    return (rot & (ROT_90 | ROT_270)) != 0;
}

typedef struct {
    double pw, ph;          /* the panel (the mode) */
    double w0, h0, w1, h1;  /* the screen before and after the turn */
    Aff m0, m1;             /* screen -> panel, before and after */
    double theta1;          /* how far the copy turns on the panel (radians, y down: positive = clockwise) */
    double s;               /* its scale at the end: it fits the new screen */
} Geo;

static void geo_init(Geo *g, double pw, double ph, int r0, int r1)
{
    Aff l0, l1, r;

    g->pw = pw;
    g->ph = ph;
    g->w0 = quarter(r0) ? ph : pw;
    g->h0 = quarter(r0) ? pw : ph;
    g->w1 = quarter(r1) ? ph : pw;
    g->h1 = quarter(r1) ? pw : ph;
    g->m0 = screen_to_panel(r0, pw, ph);
    g->m1 = screen_to_panel(r1, pw, ph);
    l0 = g->m0;
    l1 = g->m1;
    l0.c = l0.f = l1.c = l1.f = 0;
    r = aff_mul(l1, aff_inv(l0));       /* the copy's turn on the panel: from the old screen's way up to the new */
    g->theta1 = atan2(r.d, r.a);
    if (fabs(fabs(g->theta1) - M_PI) < 1e-6)
        g->theta1 = M_PI;               /* upside down: clockwise */
    g->s = fmin(g->w1 / g->w0, g->h1 / g->h0);
}

/* The copy at angle theta and scale sigma sits on the panel at P = C + sigma R(theta) L0 (u - c0): C the panel's
 * centre, L0 the old screen's turn, u a point of the copy, c0 its centre. At theta 0, sigma 1 that is exactly where
 * the screen showed it. Returns screen -> copy coordinates (before the turn of the screen, or after), which is the
 * transform RENDER wants. */
static Aff frame_xform(const Geo *g, double theta, double sigma, int after)
{
    Aff l0 = g->m0, rot, p;
    double c = cos(theta), s = sin(theta);

    l0.c = l0.f = 0;
    rot = aff(sigma * c, -sigma * s, 0, sigma * s, sigma * c, 0);
    p = aff_mul(aff(1, 0, g->pw / 2, 0, 1, g->ph / 2),
                aff_mul(rot, aff_mul(l0, aff(1, 0, -g->w0 / 2, 0, 1, -g->h0 / 2))));
    return aff_mul(aff_inv(p), after ? g->m1 : g->m0);
}

static double ease_in_out(double t)
{
    return t < 0.5 ? 4 * t * t * t : 1 - pow(-2 * t + 2, 3) / 2;
}

static double ease_out(double t)
{
    return 1 - pow(1 - t, 3);
}

static double smoothstep(double t)
{
    return t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t);
}

/* The copy's scale at time t (0..1) of the pull-in. */
static double pull_pose(double t)
{
    return 1 + (PULL_SCALE - 1) * ease_out(t);
}

/* The copy at time t (0..1) of the turn: its angle and scale, and the window's opacity. */
static void spin_pose(const Geo *g, double t, double *theta, double *sigma, double *opacity)
{
    *theta = g->theta1 * ease_in_out(t);
    *sigma = PULL_SCALE;
    *opacity = 1 - smoothstep((t - FADE_FROM) / (FADE_TO - FADE_FROM));
}

/* Whether the hold is over: for QUIET_SAMPLES samples in a row, no top-level window changed for CONF_QUIET_MS and
 * - desk >= 0 (a turn between portrait and landscape, with a desktop window): desk is 1 (its new part painted);
 *   at side_max_ms at the latest (HOLD_SIDE_MAX_MS; --still: HOLD_STILL_MAX_MS);
 * - desk < 0: the desktop's processes within BUSY_MARGIN of their level before the turn (base; busy or base < 0:
 *   not measured, then the windows alone decide); at HOLD_MAX_MS at the latest;
 * not before HOLD_MIN_MS. */
static int settle_done(double elapsed_ms, double busy, double base, double since_conf_ms, int desk, int *quiet,
                       double side_max_ms)
{
    int calm = since_conf_ms >= CONF_QUIET_MS &&
               (desk >= 0 ? desk == 1 : busy < 0 || base < 0 || busy <= base + BUSY_MARGIN);

    *quiet = calm ? *quiet + 1 : 0;
    if (elapsed_ms >= (desk >= 0 ? side_max_ms : HOLD_MAX_MS))
        return 1;
    return elapsed_ms >= HOLD_MIN_MS && *quiet >= QUIET_SAMPLES;
}

/* The centre of spot i (0..SPOTS-1) in the part of the new screen the old one did not cover (screen coordinates):
 * a 3 x 3 grid at 1/6, 1/2 and 5/6 of it. 0 if the turn uncovers nothing (a half turn). */
static int spot_at(const Geo *g, int i, double *x, double *y)
{
    double x0 = 0, y0 = 0, w = g->w1, h = g->h1;

    if (g->w1 > g->w0) {                /* to landscape: the part right of the old width */
        x0 = g->w0;
        w = g->w1 - g->w0;
    } else if (g->h1 > g->h0) {         /* to portrait: the part below the old height */
        y0 = g->h0;
        h = g->h1 - g->h0;
    } else {
        return 0;
    }
    *x = floor(x0 + w * (1 + 2 * (i % 3)) / 6);
    *y = floor(y0 + h * (1 + 2 * (i / 3)) / 6);
    return 1;
}

/* Painted: most spots lit. */
static int painted_enough(int lit)
{
    return 2 * lit > SPOTS;
}

/* The centre of row spot k (0..ROW_SPOTS-1), diagnostics only: along the middle line of the new screen's long side,
 * so that the row shows where the desktop's picture ends. */
static void row_spot(const Geo *g, int k, double *x, double *y)
{
    if (g->w1 >= g->h1) {
        *x = floor(g->w1 * (2 * k + 1) / (2 * ROW_SPOTS));
        *y = floor(g->h1 / 2);
    } else {
        *x = floor(g->w1 / 2);
        *y = floor(g->h1 * (2 * k + 1) / (2 * ROW_SPOTS));
    }
}

/* A pixel's brightest colour channel (24- or 32-bit TrueColor, 8 bits a channel). */
static unsigned brightest(unsigned long p)
{
    unsigned r = (unsigned)(p >> 16) & 255, gr = (unsigned)(p >> 8) & 255, b = (unsigned)p & 255;

    return r > gr ? (r > b ? r : b) : (gr > b ? gr : b);
}

/* A screen size in millimetres the way xrandr works it out (from the screen's height before the turn). */
static int mm_of(int px, double dpi)
{
    return (int)((25.4 * px) / dpi);
}

#ifndef ANIM_GEOMETRY_ONLY

#include <X11/Xatom.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/extensions/Xdamage.h>
#include <X11/extensions/Xfixes.h>
#include <X11/extensions/Xrandr.h>
#include <X11/extensions/Xrender.h>
#include <ctype.h>
#include <dirent.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

_Static_assert(ROT_0 == RR_Rotate_0 && ROT_90 == RR_Rotate_90 && ROT_180 == RR_Rotate_180 &&
               ROT_270 == RR_Rotate_270, "RandR rotation bits");

#define DEADLINE_S 6
#define FRAME_MS (1000.0 / 30.0)
#define QUIET_MS 80.0           /* KWin has drawn the window: no new frame for this long */
#define MAP_WAIT_MS 450.0       /* longest wait for that */
#define FIRST_FRAME_MS 400.0    /* longest wait for KWin's first frame after the screen turned */
#define SAMPLE_MS 100.0
#define CLOSE_WAIT_MS 50.0      /* lets KWin show the window fully faded before it goes */
#define MAX_PROCS 8

static Display *dpy;
static int scr;
static Window root, win;
static Picture snap_pic, win_pic, root_pic;
static Pixmap snap;
static Atom a_opacity;
static Geo g;
static double t_start;
static int verbose;
static int still;                   /* --still: no pull-in, no spin or fade; the copy held at full size, then cut */
static double hold_scale = PULL_SCALE; /* the copy's size while the screen turns and during the hold */
static int x_errors;
static char x_error[200];
static int have_damage, damage_event;
static Damage damage;
static double baseline = -1;            /* the desktop's processes' CPU use before the turn, % of a core */
static double last_conf;                /* when a top-level window last changed (after the screen turned) */
static int conf_events;
#define MAX_DESKS 4
static Window desks[MAX_DESKS];         /* the desktop windows (plasmashell's), when the turn waits for them */
static int ndesks;
#define MAX_FILES 8
static char file_path[MAX_FILES][160];  /* image files plasmashell had open during the hold (diagnostics) */
static double file_first[MAX_FILES], file_last[MAX_FILES];
static int nfiles;

static const char *const WATCH[] = { "plasmashell", "kwin_x11", "Xorg" };
static int nprocs;
static int proc_pid[MAX_PROCS];
static const char *proc_name[MAX_PROCS];
static long long proc_last[MAX_PROCS];
static double proc_t;

static double now_ms(void)
{
    struct timespec ts;

    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1e3 + ts.tv_nsec / 1e6;
}

static void say(const char *fmt, ...)
{
    va_list ap;

    printf("%5.0f ms  ", now_ms() - t_start);
    va_start(ap, fmt);
    vprintf(fmt, ap);
    va_end(ap);
    putchar('\n');
    fflush(stdout);
}

static int on_xerror(Display *d, XErrorEvent *e)
{
    char text[120];

    XGetErrorText(d, e->error_code, text, sizeof text);
    if (!x_errors++)
        snprintf(x_error, sizeof x_error, "%s (request %d.%d)", text, e->request_code, e->minor_code);
    return 0;
}

static void on_alarm(int sig)
{
    static const char m[] = "anim: gave up after 6 s\n";
    ssize_t r;

    (void)sig;
    r = write(1, m, sizeof m - 1);
    (void)r;
    _exit(4);
}

static const char *rot_name(int r)
{
    switch (r & ROT_MASK) {
    case ROT_90:  return "left";
    case ROT_180: return "inverted";
    case ROT_270: return "right";
    default:      return "normal";
    }
}

static int rot_from_name(const char *s)
{
    if (!strcmp(s, "normal"))
        return ROT_0;
    if (!strcmp(s, "left"))
        return ROT_90;
    if (!strcmp(s, "inverted"))
        return ROT_180;
    if (!strcmp(s, "right"))
        return ROT_270;
    return -1;
}

static XFixed fx(double v)
{
    return (XFixed)lround(v * 65536.0);
}

/* Draws the copy through transform x (screen -> copy) over w x h of dst. Op Src on the screen's 24-bit format:
 * everything outside the copy comes out black. */
static void draw(Picture dst, Aff x, int w, int h)
{
    XTransform xt = { { { fx(x.a), fx(x.b), fx(x.c) },
                        { fx(x.d), fx(x.e), fx(x.f) },
                        { 0, 0, fx(1) } } };

    XRenderSetPictureTransform(dpy, snap_pic, &xt);
    XRenderComposite(dpy, PictOpSrc, snap_pic, None, dst, 0, 0, 0, 0, 0, 0, (unsigned)w, (unsigned)h);
}

static void set_opacity(double op)
{
    unsigned long v = op >= 1 ? 0xffffffffUL : op <= 0 ? 0 : (unsigned long)(op * 4294967295.0);

    XChangeProperty(dpy, win, a_opacity, XA_CARDINAL, 32, PropModeReplace, (unsigned char *)&v, 1);
}

/* Handles the queued events; returns how many times KWin drew to the screen (the root window's damage). Notes when
 * a top-level window changed (once the root's substructure is selected, after the screen turned). */
static int drain(void)
{
    int n = 0;

    while (XPending(dpy)) {
        XEvent ev;

        XNextEvent(dpy, &ev);
        if (have_damage && ev.type == damage_event + XDamageNotify) {
            n++;
        } else if ((ev.type == ConfigureNotify && ev.xconfigure.window != win) ||
                   (ev.type == MapNotify && ev.xmap.window != win) ||
                   (ev.type == UnmapNotify && ev.xunmap.window != win) ||
                   ev.type == CreateNotify || ev.type == DestroyNotify || ev.type == ReparentNotify) {
            conf_events++;
            last_conf = now_ms();
        }
    }
    if (n) {
        XDamageSubtract(dpy, damage, None, None);
        XFlush(dpy);
    }
    return n;
}

static void wait_x(double ms)
{
    struct pollfd p = { ConnectionNumber(dpy), POLLIN, 0 };

    if (ms <= 0 || XPending(dpy))
        return;
    poll(&p, 1, (int)ceil(ms));
}

static void pause_until(double t, int *frames)
{
    double n;

    while ((n = now_ms()) < t) {
        wait_x(t - n);
        *frames += drain();
    }
}

/* Waits until KWin has drawn (a frame, then none for QUIET_MS) or max_ms; 1 if it went quiet. */
static int wait_quiet(double max_ms, int *frames, double *took)
{
    double t0 = now_ms(), last = t0, t;
    int n = 0, k, quiet = 0;

    if (!have_damage) {
        pause_until(t0 + 120, &n);
        *frames = 0;
        *took = now_ms() - t0;
        return 0;
    }
    for (;;) {
        k = drain();
        t = now_ms();
        if (k) {
            n += k;
            last = t;
        }
        if (n && t - last >= QUIET_MS) {
            quiet = 1;
            break;
        }
        if (t - t0 >= max_ms)
            break;
        wait_x(fmin(t0 + max_ms, n ? last + QUIET_MS : t0 + max_ms) - t);
    }
    *frames = n;
    *took = now_ms() - t0;
    return quiet;
}

/* ms until KWin's next frame, or -1 if none came within max_ms. */
static double wait_frame(double max_ms)
{
    double t0 = now_ms(), t;

    if (!have_damage)
        return -1;
    drain();                            /* the screen drawing of this process, before the sync */
    while ((t = now_ms()) - t0 < max_ms) {
        if (drain())
            return now_ms() - t0;
        wait_x(t0 + max_ms - t);
    }
    return drain() ? now_ms() - t0 : -1;
}

static void find_procs(void)
{
    DIR *d = opendir("/proc");
    struct dirent *e;

    nprocs = 0;
    while (d && (e = readdir(d)) && nprocs < MAX_PROCS) {
        char path[300], comm[64];
        FILE *f;
        size_t i;

        if (!isdigit((unsigned char)e->d_name[0]))
            continue;
        snprintf(path, sizeof path, "/proc/%s/comm", e->d_name);
        if (!(f = fopen(path, "r")))
            continue;
        if (!fgets(comm, sizeof comm, f)) {
            fclose(f);
            continue;
        }
        fclose(f);
        comm[strcspn(comm, "\n")] = 0;
        for (i = 0; i < sizeof WATCH / sizeof WATCH[0]; i++) {
            if (!strcmp(comm, WATCH[i])) {
                proc_pid[nprocs] = atoi(e->d_name);
                proc_name[nprocs++] = WATCH[i];
                break;
            }
        }
    }
    if (d)
        closedir(d);
}

/* utime + stime of a process in clock ticks, or -1. */
static long long proc_ticks(int pid)
{
    char path[64], buf[1024], *p;
    unsigned long long ut, st;
    FILE *f;
    size_t n;

    snprintf(path, sizeof path, "/proc/%d/stat", pid);
    if (!(f = fopen(path, "r")))
        return -1;
    n = fread(buf, 1, sizeof buf - 1, f);
    fclose(f);
    buf[n] = 0;
    if (!(p = strrchr(buf, ')')) ||
        sscanf(p + 1, " %*c %*d %*d %*d %*d %*d %*u %*u %*u %*u %*u %llu %llu", &ut, &st) != 2)
        return -1;
    return (long long)(ut + st);
}

/* The watched processes' CPU use since the last call, in % of one core; -1 if none could be read. */
static double sample_busy(void)
{
    double t = now_ms(), hz = (double)sysconf(_SC_CLK_TCK), sum = 0;
    int i, got = 0;

    for (i = 0; i < nprocs; i++) {
        long long v = proc_ticks(proc_pid[i]);

        if (v >= 0 && proc_last[i] >= 0) {
            sum += (double)(v - proc_last[i]);
            got++;
        }
        proc_last[i] = v;
    }
    if (!got || t <= proc_t || hz <= 0) {
        proc_t = t;
        return -1;
    }
    sum = sum * 1000.0 / hz / (t - proc_t) * 100.0;
    proc_t = t;
    return sum;
}

/* The client windows of type _NET_WM_WINDOW_TYPE_DESKTOP in the window manager's list (at most MAX_DESKS) into
 * desks[]; returns how many. */
static int find_desktops(void)
{
    Atom list = XInternAtom(dpy, "_NET_CLIENT_LIST", True), wtype = XInternAtom(dpy, "_NET_WM_WINDOW_TYPE", True);
    Atom wdesk = XInternAtom(dpy, "_NET_WM_WINDOW_TYPE_DESKTOP", True), type;
    unsigned long n = 0, after, i, j;
    unsigned char *data = NULL;
    int fmt;

    ndesks = 0;
    if (list == None || wtype == None || wdesk == None ||
        XGetWindowProperty(dpy, root, list, 0, 4096, False, XA_WINDOW, &type, &fmt, &n, &after, &data) != Success ||
        !data)
        return 0;
    for (i = 0; i < n && ndesks < MAX_DESKS && fmt == 32; i++) {
        Window w = ((Window *)data)[i];
        unsigned char *td = NULL;
        unsigned long tn = 0, ta;
        Atom tt;
        int tf;

        if (XGetWindowProperty(dpy, w, wtype, 0, 16, False, XA_ATOM, &tt, &tf, &tn, &ta, &td) == Success && td) {
            for (j = 0; j < tn && tf == 32; j++)
                if (((Atom *)td)[j] == wdesk) {
                    desks[ndesks++] = w;
                    break;
                }
            XFree(td);
        }
    }
    XFree(data);
    return ndesks;
}

/* Spot (sx, sy) of the screen in window w, whose (0, 0) is the screen's (-ox, -oy): 1 lit, 0 dark, -1 not read.
 * *val (if not NULL): its brightest channel, 0-255. */
static int spot_lit(Window w, int ox, int oy, double sx, double sy, unsigned *val)
{
    unsigned m = 0;
    XImage *im = XGetImage(dpy, w, (int)sx + ox - SPOT_PX / 2, (int)sy + oy - SPOT_PX / 2, SPOT_PX, SPOT_PX,
                           AllPlanes, ZPixmap);
    int x, y;

    if (!im)
        return -1;
    for (y = 0; y < SPOT_PX; y++)
        for (x = 0; x < SPOT_PX; x++) {
            unsigned v = brightest(XGetPixel(im, x, y));

            if (v > m)
                m = v;
        }
    XDestroyImage(im);
    if (val)
        *val = m;
    return m > SPOT_DARK;
}

/* Whether the desktop window covers the new screen and its new part is painted: -1 cannot tell (gone, not shown),
 * 0 not yet, 1 painted. *covers: it covers the new screen; *lit: spots not dark; *sum: the spots' brightness added
 * up (to see when the picture there stops changing). Reads only. */
static int desk_painted(Window w, int *covers, int *lit, unsigned *sum, char row[ROW_SPOTS + 1])
{
    XWindowAttributes wa;
    Window child;
    int ox, oy, i;

    *covers = *lit = 0;
    *sum = 0;
    memset(row, '-', ROW_SPOTS);
    row[ROW_SPOTS] = 0;
    if (!XGetWindowAttributes(dpy, w, &wa) || wa.map_state != IsViewable ||
        !XTranslateCoordinates(dpy, root, w, 0, 0, &ox, &oy, &child))
        return -1;
    if (verbose)                        /* diagnostics: where the desktop's picture ends */
        for (i = 0; i < ROW_SPOTS; i++) {
            double sx, sy;

            row_spot(&g, i, &sx, &sy);
            if (sx + ox >= SPOT_PX && sy + oy >= SPOT_PX && sx + ox + SPOT_PX <= wa.width &&
                sy + oy + SPOT_PX <= wa.height) {
                int v = spot_lit(w, ox, oy, sx, sy, NULL);

                row[i] = v > 0 ? '#' : v == 0 ? '.' : '?';
            }
        }
    /* the screen's (x, y) is the window's (x + ox, y + oy) */
    if (ox < 0 || oy < 0 || wa.width - ox < (int)g.w1 || wa.height - oy < (int)g.h1)
        return 0;
    *covers = 1;
    for (i = 0; i < SPOTS; i++) {
        double sx, sy;
        unsigned v = 0;

        if (!spot_at(&g, i, &sx, &sy))
            return -1;
        if (spot_lit(w, ox, oy, sx, sy, &v) > 0)
            ++*lit;
        *sum += v;
    }
    return painted_enough(*lit);
}

/* Diagnostics: notes the image files plasmashell has open (a wallpaper being decoded), el ms after the turn. Reads
 * /proc/PID/fd only (the same user's process). */
static void scan_files(double el)
{
    char dir[64], link[400], target[400];
    struct dirent *e;
    struct stat st;
    DIR *d;
    int pid = 0, i;

    for (i = 0; i < nprocs; i++)
        if (!strcmp(proc_name[i], "plasmashell"))
            pid = proc_pid[i];
    if (!pid)
        return;
    snprintf(dir, sizeof dir, "/proc/%d/fd", pid);
    if (!(d = opendir(dir)))
        return;
    while ((e = readdir(d))) {
        ssize_t n;
        size_t len;
        int image;

        if (e->d_name[0] == '.')
            continue;
        snprintf(link, sizeof link, "%s/%s", dir, e->d_name);
        n = readlink(link, target, sizeof target - 1);
        if (n <= 0 || target[0] != '/')
            continue;
        target[n] = 0;
        len = (size_t)n;
#define ENDS(sfx) (len > sizeof sfx - 1 && !strcasecmp(target + len - (sizeof sfx - 1), sfx))
        image = strstr(target, "wallpaper") || ENDS(".jpg") || ENDS(".jpeg") || ENDS(".webp") ||
                (ENDS(".png") && !stat(target, &st) && st.st_size >= 512 * 1024);
#undef ENDS
        if (!image)
            continue;
        for (i = 0; i < nfiles && strncmp(file_path[i], target, sizeof file_path[0] - 1); i++)
            ;
        if (i < nfiles) {
            file_last[i] = el;
        } else if (nfiles < MAX_FILES) {
            size_t c = len < sizeof file_path[0] - 1 ? len : sizeof file_path[0] - 1;   /* long paths: cut */

            memcpy(file_path[nfiles], target, c);
            file_path[nfiles][c] = 0;
            file_first[nfiles] = file_last[nfiles] = el;
            nfiles++;
        }
    }
    closedir(d);
}

static void frame_pull(double t)
{
    draw(win_pic, frame_xform(&g, 0, pull_pose(t), 0), (int)g.w0, (int)g.h0);
}

static void frame_spin(double t)
{
    double theta, sigma, opacity;

    spin_pose(&g, t, &theta, &sigma, &opacity);
    draw(win_pic, frame_xform(&g, theta, sigma, 1), (int)g.w1, (int)g.h1);
    set_opacity(opacity);
}

/* Runs one phase: a frame every FRAME_MS (or as fast as the server takes them) until ms have passed. */
static void animate(double ms, void (*fn)(double), int *drawn, int *frames, double *worst)
{
    double t0 = now_ms(), f0, t, took;

    *drawn = *frames = 0;
    *worst = 0;
    for (;;) {
        f0 = now_ms();
        t = (f0 - t0) / ms;
        if (t > 1)
            t = 1;
        fn(t);
        XSync(dpy, False);
        took = now_ms() - f0;
        if (took > *worst)
            *worst = took;
        ++*drawn;
        *frames += drain();
        if (t >= 1)
            break;
        pause_until(t0 + *drawn * FRAME_MS, frames);
    }
}

static void close_window(void)
{
    if (win) {
        XDestroyWindow(dpy, win);
        win = 0;
        XSync(dpy, False);
    }
}

/* Steps 1-2: the copy and the window. Returns 0 (no animation, nothing left behind) if anything failed. */
static int anim_begin(int side_max)
{
    int errs = x_errors, frames, quiet, w0 = (int)g.w0, h0 = (int)g.h0;
    Visual *vis = DefaultVisual(dpy, scr);
    int depth = DefaultDepth(dpy, scr);
    XRenderPictFormat *fmt = XRenderFindVisualFormat(dpy, vis);
    XRenderPictureAttributes pa;
    XSetWindowAttributes wa;
    XGCValues gv;
    GC gc;
    XClassHint hint;
    char res_name[] = "lumia-rotate-anim", res_class[] = "Lumia-rotate-anim";
    Atom skip;
    long one = 1;
    double took;

    if (!fmt) {
        say("no RENDER format for the screen's visual: turning without the animation");
        return 0;
    }
    find_procs();                       /* their CPU use from here to the end of step 2: the level before the turn */
    for (int i = 0; i < nprocs; i++) {
        proc_last[i] = -1;
        if (verbose)
            say("watching %s (pid %d)", proc_name[i], proc_pid[i]);
    }
    sample_busy();
    snap = XCreatePixmap(dpy, root, (unsigned)w0, (unsigned)h0, (unsigned)depth);
    gv.subwindow_mode = IncludeInferiors;
    gc = XCreateGC(dpy, snap, GCSubwindowMode, &gv);
    XCopyArea(dpy, root, snap, gc, 0, 0, (unsigned)w0, (unsigned)h0, 0, 0);
    XFreeGC(dpy, gc);
    snap_pic = XRenderCreatePicture(dpy, snap, fmt, 0, NULL);
    XRenderSetPictureFilter(dpy, snap_pic, FilterBilinear, NULL, 0);
    memset(&pa, 0, sizeof pa);
    pa.subwindow_mode = IncludeInferiors;
    root_pic = XRenderCreatePicture(dpy, root, fmt, CPSubwindowMode, &pa);

    memset(&wa, 0, sizeof wa);
    wa.override_redirect = True;
    wa.background_pixmap = None;        /* starts as what is under it (Composite copies it): no flash on mapping */
    wa.border_pixel = 0;
    win = XCreateWindow(dpy, root, 0, 0, (unsigned)side_max, (unsigned)side_max, 0, depth, InputOutput, vis,
                        CWOverrideRedirect | CWBackPixmap | CWBorderPixel, &wa);
    hint.res_name = res_name;
    hint.res_class = res_class;
    XSetClassHint(dpy, win, &hint);
    XStoreName(dpy, win, "lumia-rotate-anim");
    skip = XInternAtom(dpy, "_KDE_NET_WM_SKIP_CLOSE_ANIMATION", False);
    XChangeProperty(dpy, win, skip, XA_CARDINAL, 32, PropModeReplace, (unsigned char *)&one, 1);
    a_opacity = XInternAtom(dpy, "_NET_WM_WINDOW_OPACITY", False);
    set_opacity(1.0);
    win_pic = XRenderCreatePicture(dpy, win, fmt, 0, NULL);
    if (have_damage)
        damage = XDamageCreate(dpy, root, XDamageReportNonEmpty);
    XMapRaised(dpy, win);
    draw(win_pic, frame_xform(&g, 0, 1, 0), w0, h0);   /* the identity: the screen as it is */
    XSync(dpy, False);
    if (x_errors != errs) {
        say("setting up the animation failed: %s: turning without it", x_error);
        close_window();
        return 0;
    }
    quiet = wait_quiet(MAP_WAIT_MS, &frames, &took);
    baseline = sample_busy();
    say("copied the screen (%dx%d) and covered it; KWin drew %d frame%s in %.0f ms%s; the desktop's processes "
        "used %.0f%% of a core", w0, h0, frames, frames == 1 ? "" : "s", took,
        !have_damage ? " (no DAMAGE extension: not measured)" : quiet ? ", then went quiet" : ", and was not quiet yet",
        baseline);
    return 1;
}

/* Step 4: turns the output under a server grab. When the turn changes the screen's shape: the screen to a square
 * first (side) and to w1 x h1 after. With the animation, the picture is drawn onto the screen around each step
 * (a resize clears the screen until KWin draws again). The old picture is drawn after the resize to the square and
 * synced (the server goes idle and sends it to the panel) before the picture for the new orientation, which is queued
 * with the CRTC change so that the server takes them together; the last drawing is synced before the grab ends.
 * Returns 1 if the server took it. */
static int do_switch(XRRScreenResources *res, RRCrtc crtc, XRRCrtcInfo *ci, int target, int side, double dpi,
                     int anim, double *grab_ms)
{
    int w0 = (int)g.w0, h0 = (int)g.h0, w1 = (int)g.w1, h1 = (int)g.h1, errs = x_errors, ok;
    Aff before = frame_xform(&g, 0, hold_scale, 0), after = frame_xform(&g, 0, hold_scale, 1);
    double t0 = now_ms(), t_sq = -1, t_rot, t_end;
    Status st;

    XGrabServer(dpy);
    if (side) {
        XRRSetScreenSize(dpy, root, side, side, mm_of(side, dpi), mm_of(side, dpi));
        if (anim) {
            draw(root_pic, before, w0, h0);
            XSync(dpy, False);          /* build 4: the panel gets the picture, not the cleared square */
            t_sq = now_ms();
        }
    }
    if (anim)
        draw(root_pic, after, w1, h1);
    st = XRRSetCrtcConfig(dpy, res, crtc, CurrentTime, ci->x, ci->y, ci->mode, (Rotation)target, ci->outputs,
                          ci->noutput);
    ok = st == RRSetConfigSuccess && x_errors == errs;
    t_rot = now_ms();
    if (!ok) {
        if (side)
            XRRSetScreenSize(dpy, root, w0, h0, mm_of(w0, dpi), mm_of(h0, dpi));
    } else {
        if (side)
            XRRSetScreenSize(dpy, root, w1, h1, mm_of(w1, dpi), mm_of(h1, dpi));
        if (anim) {
            draw(root_pic, after, w1, h1);
            draw(win_pic, after, w1, h1);
            XSelectInput(dpy, root, SubstructureNotifyMask);   /* from here on: the desktop's windows changing */
        }
    }
    XSync(dpy, False);                  /* build 4: the picture reaches the new screen before any other client runs */
    t_end = now_ms();
    XUngrabServer(dpy);
    XSync(dpy, False);
    *grab_ms = now_ms() - t0;
    /* build 5, diagnostics: the steps' times on CLOCK_MONOTONIC, which the kernel log's times follow closely */
    if (t_sq >= 0)
        say("switch steps: grab at %.3f s; square and old picture synced +%.0f ms; turned +%.0f ms; new size and "
            "picture synced +%.0f ms", t0 / 1000, t_sq - t0, t_rot - t0, t_end - t0);
    else
        say("switch steps: grab at %.3f s; turned +%.0f ms; picture synced +%.0f ms", t0 / 1000, t_rot - t0,
            t_end - t0);
    if (!ok)
        say("the server refused the turn: %s", st != RRSetConfigSuccess ?
            (st == RRSetConfigInvalidConfigTime ? "invalid config time" : st == RRSetConfigInvalidTime ?
             "invalid time" : "failed") : x_error);
    return ok;
}

/* The CRTC's rotation and the screen's size, read back from the server. */
static int read_state(RRCrtc crtc, int *rot, int *w, int *h)
{
    XRRScreenResources *r = XRRGetScreenResourcesCurrent(dpy, root);
    XRRCrtcInfo *c = r ? XRRGetCrtcInfo(dpy, r, crtc) : NULL;
    Window rr;
    int x, y, ok = 0;
    unsigned int cw, ch, bw, d;

    if (c && XGetGeometry(dpy, root, &rr, &x, &y, &cw, &ch, &bw, &d)) {
        *rot = c->rotation & ROT_MASK;
        *w = (int)cw;
        *h = (int)ch;
        ok = 1;
    }
    if (c)
        XRRFreeCrtcInfo(c);
    if (r)
        XRRFreeScreenResources(r);
    return ok;
}

/* Steps 5-6: hold while the desktop lays itself out again, then turn the copy while fading out. t_turned: when the
 * screen's turn ended. */
static void anim_end(double t_turned)
{
    char busy_list[200] = "", desk_note[360] = "", list[300] = "", files[700] = "", row[ROW_SPOTS + 1] = "";
    double first, el, busy, worst, t_cover = -1, t_paint = -1, t_steady = -1;
    double t_limit = t_start + DEADLINE_S * 1000.0 - 1300;
    int quiet = 0, frames = 0, drawn, shown, len = 0, state = -1, covers = 0, lit = 0, errs = x_errors, i;
    int steady = 0, have_prev = 0, settle_state;
    unsigned sum = 0, prev_sum = 0;
    Window desk = 0, prev_desk = 0;

    last_conf = t_turned;
    conf_events = 0;
    first = wait_frame(FIRST_FRAME_MS);
    if (have_damage)
        say(first >= 0 ? "KWin's first frame %.0f ms after the turn" : "no KWin frame within %.0f ms of the turn",
            first >= 0 ? first : FIRST_FRAME_MS);
    ndesks = nfiles = 0;
    if (g.w0 != g.w1) {                 /* portrait <-> landscape: wait for the desktop's new part */
        find_desktops();
        for (i = 0; i < ndesks; i++) {
            XWindowAttributes wa;
            size_t l = strlen(list);

            if (XGetWindowAttributes(dpy, desks[i], &wa))
                snprintf(list + l, sizeof list - l, "%s 0x%lx %dx%d%+d%+d %s", i ? "," : "", desks[i], wa.width,
                         wa.height, wa.x, wa.y, wa.map_state == IsViewable ? "shown" : "not shown");
            else
                snprintf(list + l, sizeof list - l, "%s 0x%lx (gone)", i ? "," : "", desks[i]);
        }
        if (!ndesks)
            say("no desktop window found: holding by the CPU use");
        else
            say("desktop window%s when the screen turned:%s", ndesks == 1 ? "" : "s", list);
    }
    sample_busy();                      /* starts the first 0.1 s sample */
    for (;;) {
        pause_until(now_ms() + SAMPLE_MS, &frames);
        el = now_ms() - t_turned;
        busy = sample_busy();
        if (len < (int)sizeof busy_list - 8)
            len += snprintf(busy_list + len, sizeof busy_list - (size_t)len, " %.0f", busy);
        if (ndesks)
            scan_files(el);
        if (ndesks) {                   /* follow the desktop window that is furthest on: painted, then covering */
            int best = -2;

            for (i = 0; i < ndesks; i++) {
                int c, l, s;
                unsigned u;
                char r[ROW_SPOTS + 1];

                s = desk_painted(desks[i], &c, &l, &u, r);
                if (s * 100 + c * 10 + l > best * 100 + covers * 10 + lit || best == -2) {
                    best = s;
                    state = s;
                    covers = c;
                    lit = l;
                    sum = u;
                    desk = desks[i];
                    memcpy(row, r, sizeof row);
                }
            }
            if (covers && t_cover < 0)
                t_cover = now_ms() - t_turned;
            if (state == 1 && t_paint < 0)
                t_paint = now_ms() - t_turned;
            /* --still: the new part stopped changing (Plasma fades a wallpaper loaded for the new size in over
             * ~1 s, from black; a cut before that shows the part dark) */
            if (state == 1 && have_prev && desk == prev_desk &&
                (sum > prev_sum ? sum - prev_sum : prev_sum - sum) <= (prev_sum / STEADY_DIV > STEADY_MIN ?
                                                                       prev_sum / STEADY_DIV : STEADY_MIN))
                steady++;
            else
                steady = 0;
            have_prev = state == 1;
            prev_sum = sum;
            prev_desk = desk;
            if (steady >= STEADY_SAMPLES && t_steady < 0)
                t_steady = now_ms() - t_turned;
            if (verbose)
                say("+%.0f ms: %.0f%% of a core; desktop window 0x%lx %s, new part %d of %d spots lit (brightness "
                    "%u, steady %d), row %s", el, busy, desk, state < 0 ? "not readable" : covers ? "covers" :
                    "does not cover", lit, SPOTS, sum, steady, row);
        }
        settle_state = !ndesks ? -1 : still && state == 1 ? steady >= STEADY_SAMPLES : state;
        if (settle_done(el, busy, baseline, now_ms() - last_conf, settle_state, &quiet,
                        still ? HOLD_STILL_MAX_MS : HOLD_SIDE_MAX_MS) || now_ms() >= t_limit)
            break;
    }
    if (ndesks) {
        char cov[80], paint[80], stop[80] = "";

        if (t_cover >= 0)
            snprintf(cov, sizeof cov, "covered the new screen %.0f ms after the turn", t_cover);
        else
            snprintf(cov, sizeof cov, "did NOT cover the new screen in %.0f ms", el);
        if (t_paint >= 0)
            snprintf(paint, sizeof paint, "its new part was painted %.0f ms after the turn", t_paint);
        else
            snprintf(paint, sizeof paint, "its new part was NOT painted in %.0f ms", el);
        if (still && t_steady >= 0)
            snprintf(stop, sizeof stop, ", it stopped changing %.0f ms after the turn", t_steady);
        else if (still)
            snprintf(stop, sizeof stop, ", it did NOT stop changing in %.0f ms", el);
        snprintf(desk_note, sizeof desk_note, "; the desktop window 0x%lx %s, %s%s (%d of %d spots lit, brightness "
                 "%u%s)", desk, cov, paint, stop, lit, SPOTS, sum, x_errors != errs ? "; X errors while reading it" :
                 "");
        for (i = 0; i < nfiles; i++) {
            size_t l = strlen(files);

            if (snprintf(files + l, sizeof files - l, "%s %s (+%.0f..+%.0f ms)", i ? ";" : "", file_path[i],
                         file_first[i], file_last[i]) >= (int)(sizeof files - l))
                break;                  /* full: the rest is cut */
        }
        say(nfiles ? "image files plasmashell had open in the hold (seen every 0.1 s):%s" :
            "plasmashell had no image file open at any 0.1 s sample of the hold%s", files);
    }
    say("held %.0f ms after the turn while the desktop settled: %d window changes, the last %.0f ms after the turn;"
        " %% of a core per 0.1 s:%s (%.0f before the turn; %d of plasmashell/kwin_x11/Xorg found)%s; %d KWin frames",
        now_ms() - t_turned, conf_events, last_conf - t_turned, busy_list, baseline, nprocs, desk_note, frames);
    if (still) {                        /* the cut: transparent for one KWin frame, then gone (no close effect) */
        shown = 0;
        set_opacity(0);
        XSync(dpy, False);
        pause_until(now_ms() + CLOSE_WAIT_MS, &shown);
        close_window();
        say("cut to the new desktop: the held copy removed at once (%d KWin frames)", shown);
        return;
    }
    animate(SPIN_MS, frame_spin, &drawn, &shown, &worst);
    pause_until(now_ms() + CLOSE_WAIT_MS, &shown);
    close_window();
    say("turned the copy and faded it out: %d frames drawn (slowest %.0f ms), %d KWin frames", drawn, worst, shown);
}

int main(int argc, char **argv)
{
    int anim = 1, target = 0, i, ev, er, maj = 0, min = 0, r0, side, minw, minh, maxw, maxh, rot, w, h, code;
    int drawn, shown, w0, h0, w1, h1;
    const char *out_name = NULL;
    XRRScreenResources *res;
    XRROutputInfo *oi = NULL;
    XRRCrtcInfo *ci;
    XRRModeInfo *mi = NULL;
    Window rr;
    int gx, gy;
    unsigned int cw, ch, bw, dep;
    double dpi, grab_ms = 0, worst;
    char square[32];

    for (i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--no-anim"))
            anim = 0;
        else if (!strcmp(argv[i], "--still")) {
            still = 1;
            hold_scale = 1;
        }
        else if (!strcmp(argv[i], "--verbose"))
            verbose = 1;
        else if (!out_name)
            out_name = argv[i];
        else if (!target)
            target = rot_from_name(argv[i]);
        else
            target = -1;
    }
    if (!out_name || target <= 0) {
        fprintf(stderr,
                "usage: lumia-rotate-anim [--no-anim | --still] [--verbose] OUTPUT normal|left|right|inverted\n");
        return 1;
    }
    t_start = now_ms();
    signal(SIGALRM, on_alarm);
    alarm(DEADLINE_S);

    if (!(dpy = XOpenDisplay(NULL))) {
        say("cannot open the display %s", getenv("DISPLAY") ? getenv("DISPLAY") : "(DISPLAY not set)");
        return 1;
    }
    XSetErrorHandler(on_xerror);
    scr = DefaultScreen(dpy);
    root = RootWindow(dpy, scr);
    if (!XRRQueryExtension(dpy, &ev, &er) || !XRRQueryVersion(dpy, &maj, &min) || maj < 1 || (maj == 1 && min < 3)) {
        say("RandR 1.3 is needed (the server has %d.%d)", maj, min);
        return 1;
    }
    if (anim && !XRenderQueryExtension(dpy, &ev, &er)) {
        say("no RENDER extension: turning without the animation");
        anim = 0;
    }
    have_damage = anim && XFixesQueryExtension(dpy, &ev, &er) && XFixesQueryVersion(dpy, &maj, &min) &&
                  XDamageQueryExtension(dpy, &damage_event, &er) && XDamageQueryVersion(dpy, &maj, &min);

    res = XRRGetScreenResourcesCurrent(dpy, root);
    for (i = 0; res && i < res->noutput && !oi; i++) {
        XRROutputInfo *o = XRRGetOutputInfo(dpy, res, res->outputs[i]);

        if (o && !strcmp(o->name, out_name))
            oi = o;
        else if (o)
            XRRFreeOutputInfo(o);
    }
    if (!oi) {
        say("no output %s", out_name);
        return 1;
    }
    if (oi->connection != RR_Connected || !oi->crtc || !(ci = XRRGetCrtcInfo(dpy, res, oi->crtc)) || !ci->mode) {
        say("output %s is not connected or is off", out_name);
        return 1;
    }
    for (i = 0; i < res->nmode; i++)
        if (res->modes[i].id == ci->mode)
            mi = &res->modes[i];
    if (!mi) {
        say("the mode of %s is not listed", out_name);
        return 1;
    }
    if (ci->rotation & ~ROT_MASK) {
        say("%s is reflected (rotation %#x): not handled", out_name, ci->rotation);
        return 1;
    }
    if (!(ci->rotations & target)) {
        say("%s cannot be turned %s (it offers rotations %#x)", out_name, rot_name(target), ci->rotations);
        return 1;
    }
    r0 = ci->rotation & ROT_MASK;
    geo_init(&g, mi->width, mi->height, r0, target);
    w0 = (int)g.w0;
    h0 = (int)g.h0;
    w1 = (int)g.w1;
    h1 = (int)g.h1;
    XGetGeometry(dpy, root, &rr, &gx, &gy, &cw, &ch, &bw, &dep);
    dpi = DisplayHeightMM(dpy, scr) > 0 ? 25.4 * DisplayHeight(dpy, scr) / DisplayHeightMM(dpy, scr) : 96.0;
    if (r0 == target) {
        if ((int)cw == w0 && (int)ch == h0) {
            say("%s is already %s (%ux%u)", out_name, rot_name(target), cw, ch);
            return 0;
        }
        XRRSetScreenSize(dpy, root, w0, h0, mm_of(w0, dpi), mm_of(h0, dpi));
        XSync(dpy, False);
        code = read_state(oi->crtc, &rot, &w, &h) && rot == target && w == w0 && h == h0 ? 0 : 3;
        say("%s is already %s; the screen was %ux%u: set to %dx%d%s", out_name, rot_name(target), cw, ch, w0, h0,
            code ? " (did not read back)" : "");
        return code;
    }
    side = quarter(r0) != quarter(target) ? (int)fmax(mi->width, mi->height) : 0;
    XRRGetScreenSizeRange(dpy, root, &minw, &minh, &maxw, &maxh);
    if (side && (side > maxw || side > maxh)) {
        say("the screen cannot be %dx%d (largest %dx%d): nothing changed", side, side, maxw, maxh);
        return 1;
    }
    snprintf(square, sizeof square, "%dx%d -> ", side, side);
    say("turning %s %s -> %s: screen %ux%u -> %s%dx%d, %s", out_name, rot_name(r0), rot_name(target), cw, ch,
        side ? square : "", w1, h1,
        !anim ? "no animation" : still ? (have_damage ? "held still, then cut" :
        "held still, then cut (no DAMAGE: KWin's frames not counted)") :
        have_damage ? "animated" : "animated (no DAMAGE: KWin's frames not counted)");
    if (verbose)
        say("mode %ux%u, %.1f dpi (%dx%d mm); the copy %s %.2f of its size%s %.0f degrees",
            mi->width, mi->height, dpi, DisplayWidthMM(dpy, scr), DisplayHeightMM(dpy, scr),
            still ? "is held at" : "pulls in to", hold_scale, still ? "; the screen turns" : " and turns",
            g.theta1 * 180 / M_PI);

    if (anim)
        anim = anim_begin((int)fmax(mi->width, mi->height));
    if (anim && !still) {
        animate(PULL_MS, frame_pull, &drawn, &shown, &worst);
        say("pulled the copy in to %.0f%%: %d frames drawn (slowest %.0f ms), %d KWin frames", PULL_SCALE * 100,
            drawn, worst, shown);
    }
    if (!do_switch(res, oi->crtc, ci, target, side, dpi, anim, &grab_ms)) {
        close_window();
        code = read_state(oi->crtc, &rot, &w, &h) && rot == r0 && w == w0 && h == h0 ? 2 : 3;
        say(code == 2 ? "the screen is back as it was (%s, %dx%d)" : "the screen is %s, %dx%d: not as it was",
            rot_name(rot), w, h);
        return code;
    }
    say("screen turned under a %.0f ms server grab", grab_ms);
    if (anim)
        anim_end(now_ms());
    if (!read_state(oi->crtc, &rot, &w, &h)) {
        say("the screen could not be read back");
        return 3;
    }
    if (rot != target || w != w1 || h != h1) {
        say("the screen reads back %s, %dx%d (wanted %s, %dx%d)", rot_name(rot), w, h, rot_name(target), w1, h1);
        return 3;
    }
    say("done: %s, %dx%d", rot_name(rot), w, h);
    return 0;
}

#endif /* ANIM_GEOMETRY_ONLY */
