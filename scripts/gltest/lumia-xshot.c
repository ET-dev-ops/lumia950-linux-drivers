// SPDX-License-Identifier: GPL-2.0
/*
 * lumia-xshot: what the X server holds (diagnostic for the GPU desktop's black wallpaper).
 *
 *   lumia-xshot tree   the root window's size and every viewable top-level window: geometry, depth, WM_CLASS,
 *                      name and _NET_WM_WINDOW_TYPE (also looked up on the first child: KWin reparents clients)
 *   lumia-xshot shot   the root window's contents (XGetImage) at half size, as a binary PPM on stdout
 *
 * Uses $DISPLAY and $XAUTHORITY. Exit code: 0 done, 2 no display or no image.
 * Built by build-firstboot.sh against the image's libX11 (sysroot = the image rootfs).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <X11/Xatom.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>

static int ignore_errors(Display *d, XErrorEvent *e)
{
	(void)d;
	(void)e;
	return 0;
}

static char *prop_string(Display *d, Window w, Atom prop, Atom type)
{
	Atom real;
	int format;
	unsigned long n, after;
	unsigned char *data = NULL;

	if (XGetWindowProperty(d, w, prop, 0, 256, False, type, &real, &format, &n, &after, &data) != Success ||
	    !data || format != 8) {
		if (data)
			XFree(data);
		return NULL;
	}
	return (char *)data;
}

static void describe(Display *d, Window w, char *out, size_t len)
{
	Atom net_name = XInternAtom(d, "_NET_WM_NAME", False), utf8 = XInternAtom(d, "UTF8_STRING", False);
	Atom wtype = XInternAtom(d, "_NET_WM_WINDOW_TYPE", False);
	XClassHint ch = { NULL, NULL };
	char *name = prop_string(d, w, net_name, utf8), *tname = NULL;
	Atom real, *types = NULL;
	int format;
	unsigned long n = 0, after;

	if (!name)
		XFetchName(d, w, &name);
	XGetClassHint(d, w, &ch);
	if (XGetWindowProperty(d, w, wtype, 0, 4, False, XA_ATOM, &real, &format, &n, &after,
			       (unsigned char **)&types) == Success && types && n)
		tname = XGetAtomName(d, types[0]);
	snprintf(out, len, "class %s name \"%s\" type %s", ch.res_class ? ch.res_class : "-", name ? name : "",
		 tname ? tname + (strncmp(tname, "_NET_WM_WINDOW_TYPE_", 20) ? 0 : 20) : "-");
	if (name)
		XFree(name);
	if (ch.res_name)
		XFree(ch.res_name);
	if (ch.res_class)
		XFree(ch.res_class);
	if (tname)
		XFree(tname);
	if (types)
		XFree(types);
}

static int tree(Display *d, Window root)
{
	Window r, p, *kids = NULL;
	unsigned int n, i;
	XWindowAttributes ra;

	XGetWindowAttributes(d, root, &ra);
	printf("root %dx%d depth %d\n", ra.width, ra.height, ra.depth);
	if (!XQueryTree(d, root, &r, &p, &kids, &n))
		return 2;
	for (i = 0; i < n; i++) {	/* bottom to top */
		XWindowAttributes a;
		Window cr, cp, *ck = NULL;
		unsigned int cn = 0;
		char desc[512], cdesc[512] = "";

		if (!XGetWindowAttributes(d, kids[i], &a) || a.map_state != IsViewable)
			continue;
		describe(d, kids[i], desc, sizeof(desc));
		if (XQueryTree(d, kids[i], &cr, &cp, &ck, &cn) && cn) {
			describe(d, ck[0], cdesc, sizeof(cdesc));
			XFree(ck);
		}
		printf("  0x%lx %dx%d%+d%+d depth %d %s%s%s\n", kids[i], a.width, a.height, a.x, a.y, a.depth, desc,
		       cn ? "; child: " : "", cdesc);
	}
	if (kids)
		XFree(kids);
	return 0;
}

static int shot(Display *d, Window root)
{
	XWindowAttributes ra;
	XImage *img;
	int x, y, w, h;

	XGetWindowAttributes(d, root, &ra);
	img = XGetImage(d, root, 0, 0, ra.width, ra.height, AllPlanes, ZPixmap);
	if (!img)
		return 2;
	w = ra.width / 2;
	h = ra.height / 2;
	printf("P6\n%d %d\n255\n", w, h);
	for (y = 0; y < h; y++)
		for (x = 0; x < w; x++) {
			unsigned long px = XGetPixel(img, 2 * x, 2 * y);
			unsigned char rgb[3] = {
				(unsigned char)((px & img->red_mask) >> 16),
				(unsigned char)((px & img->green_mask) >> 8),
				(unsigned char)(px & img->blue_mask),
			};

			fwrite(rgb, 1, 3, stdout);
		}
	XDestroyImage(img);
	return 0;
}

int main(int argc, char **argv)
{
	const char *mode = argc > 1 ? argv[1] : "tree";
	Display *d = XOpenDisplay(NULL);
	int ret;

	if (!d) {
		fprintf(stderr, "lumia-xshot: cannot open display %s\n", getenv("DISPLAY") ? getenv("DISPLAY") : "");
		return 2;
	}
	XSetErrorHandler(ignore_errors);
	ret = strcmp(mode, "shot") ? tree(d, DefaultRootWindow(d)) : shot(d, DefaultRootWindow(d));
	XCloseDisplay(d);
	return ret;
}
