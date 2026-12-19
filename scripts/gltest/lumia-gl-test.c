// SPDX-License-Identifier: GPL-2.0
/*
 * lumia-gl-test: offscreen OpenGL ES 2.0 test on the GPU's render node (GBM + EGL, no window, no display).
 *
 *   lumia-gl-test info|clear|draw|tex [render node, default /dev/dri/renderD128]
 *
 *   info   EGL and GL driver strings only (context creation, no drawing)
 *   clear  clear a 64x64 RGBA framebuffer object to green, read it back, check every pixel
 *   draw   clear to blue, draw a red triangle over the lower-left half (the first shader run on the GPU),
 *          check both halves, then time 30 more clear + draw + glFinish rounds
 *   tex    textures with four coloured quadrants, 64x64, 2560x1440 (the screen) and 5120x2880 (Plasma's default
 *          wallpaper), uploaded with glTexImage2D as RGBA and, with GL_EXT_texture_format_BGRA8888, as BGRA (Qt's
 *          format), each drawn minified over the 64x64 framebuffer (linear filtering) and checked at the quadrant
 *          centres; then a 2560x1440 texture rendered to through a framebuffer object (as a Qt Quick layer is) and
 *          drawn the same way. Added when the GPU desktop showed Plasma's wallpaper black.
 *
 *   lumia-gl-test load SECONDS INTERVAL_MS [render node]
 *
 *   load   GPU load for frequency scaling tests: a 512x512 framebuffer object, a fragment shader with an ALU
 *          loop, one draw + glFinish per frame; INTERVAL_MS 0 draws back to back (full load), otherwise one
 *          frame per interval (a fixed frame rate, like a desktop). A line per second: frames and the GPU time
 *          per frame (draw to glFinish), which scales with the GPU clock. No pixels are checked.
 *
 *   lumia-gl-test texload SECONDS [render node]
 *
 *   texload texture-read load for the GPU IOMMU tests (msm maps buffers under 2 MiB with 4 KiB pages and the
 *          2 MiB-aligned middle of bigger ones with 2 MiB blocks): a 2048x2048 framebuffer object, cleared and
 *          then covered once per frame by textured quads at one texel per pixel, drawn two ways that read and
 *          write the same number of bytes: "small" = a 4x4 grid of 16 separate 512x512 textures (1 MiB each),
 *          "big" = one 2048x2048 texture (16 MiB). The two alternate every second; a line per second and the
 *          mean time per frame (draw to glFinish) of each at the end. No pixels are checked.
 *
 *   lumia-gl-test wrload SECONDS [render node]
 *
 *   wrload  write load for the same tests: render targets with depth buffers (as a GL window has), cleared and
 *          covered once per frame by a flat-coloured quad with the depth test on, written two ways with the same
 *          number of pixels: "small" = 16 separate 512x512 targets (1 MiB colour + 512 KiB depth each, buffers
 *          under 2 MiB: 4 KiB pages), "big" = one 2048x2048 target (16 MiB colour + 8 MiB depth). Alternating
 *          every second, as texload; the mean time per frame of each at the end. No pixels are checked.
 *
 *   lumia-gl-test copyload SECONDS [render node]
 *
 *   copyload full-screen copies like X's rotation shadow on the landscape desktop (glamor draws the 2560x1440
 *          screen into a 1440x2560 buffer every frame): one textured quad per frame from a 2560x1440 source into
 *          a destination framebuffer object, no clear (as glamor), four ways in turn, one per second: "straight"
 *          into 2560x1440 or "rotated" by 90 degrees into 1440x2560, with "normal" GL textures (the driver picks
 *          the layout) or "linear" GBM buffers (GBM_BO_USE_LINEAR, imported as an EGL image of the gbm_bo as
 *          glamor does, or as a dma-buf). The mean time per frame (draw to glFinish) of each at the end.
 *
 *   lumia-gl-test rsload SECONDS [render node]
 *
 *   rsload  the straight copy of copyload with and without a clear first, at two sizes: one textured quad per frame
 *          from a source texture into a target of the same size, "noclear" (as glamor: with GMEM the driver must
 *          first load the target's old contents into GMEM, bin by bin) or "clear" (glClear first: no load), into
 *          2560x1440 (14.06 MiB buffers, 10240-byte rows) or 2048x2048 (16 MiB, 8192-byte rows; texload's size),
 *          four ways in turn, one per second. Run it with FD_MESA_DEBUG=sysmem as well to draw without GMEM.
 *
 * Every line is written and synced before the GPU call it announces, so a hang or a reset leaves the last
 * call in the log. Exit code: 0 passed, 1 wrong pixels, 2 setup failed or not running on the GPU.
 * Built by build-firstboot.sh against the image's Mesa and glibc (sysroot = the image rootfs).
 */
#include <errno.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <gbm.h>
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <GLES2/gl2ext.h>

#define W 64
#define H 64

static void say(const char *fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	vprintf(fmt, ap);
	va_end(ap);
	putchar('\n');
	fflush(stdout);
	fsync(STDOUT_FILENO);
}

static double now_ms(void)
{
	struct timespec ts;

	clock_gettime(CLOCK_MONOTONIC, &ts);
	return ts.tv_sec * 1e3 + ts.tv_nsec / 1e6;
}

static int has_ext(const char *list, const char *ext)
{
	size_t n = strlen(ext);
	const char *p = list;

	while (p && (p = strstr(p, ext))) {
		if ((p == list || p[-1] == ' ') && (p[n] == ' ' || p[n] == '\0'))
			return 1;
		p += n;
	}
	return 0;
}

static double finish(const char *what)
{
	double t;

	say("  glFinish (%s)...", what);
	t = now_ms();
	glFinish();
	t = now_ms() - t;
	say("  glFinish done in %.1f ms, GL error 0x%04x", t, glGetError());
	return t;
}

static GLuint shader(GLenum type, const char *src)
{
	GLuint s = glCreateShader(type);
	GLint ok = 0;
	char log[512] = "";

	glShaderSource(s, 1, &src, NULL);
	glCompileShader(s);
	glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
	if (!ok) {
		glGetShaderInfoLog(s, sizeof(log), NULL, log);
		say("  shader compile failed: %s", log);
		return 0;
	}
	return s;
}

static void read_back(unsigned char *px)
{
	say("  glReadPixels...");
	glReadPixels(0, 0, W, H, GL_RGBA, GL_UNSIGNED_BYTE, px);
	say("  glReadPixels done, GL error 0x%04x", glGetError());
}

/* x + y <= 60: inside the triangle (red); x + y >= 66: outside (blue); the diagonal band is not checked */
static int check_draw(const unsigned char *px)
{
	static const unsigned char red[4] = { 255, 0, 0, 255 }, blue[4] = { 0, 0, 255, 255 };
	int x, y, nred = 0, nblue = 0, want_red = 0, want_blue = 0, shown = 0;

	for (y = 0; y < H; y++)
		for (x = 0; x < W; x++) {
			const unsigned char *p = px + 4 * (y * W + x), *want;

			if (x + y <= 60) {
				want = red;
				want_red++;
			} else if (x + y >= 66) {
				want = blue;
				want_blue++;
			} else {
				continue;
			}
			if (!memcmp(p, want, 4))
				want == red ? nred++ : nblue++;
			else if (shown++ < 3)
				say("  pixel (%d,%d) is %02x %02x %02x %02x, expected %s", x, y, p[0], p[1], p[2], p[3],
				    want == red ? "red" : "blue");
		}
	say("  red %d of %d, blue %d of %d", nred, want_red, nblue, want_blue);
	return nred == want_red && nblue == want_blue ? 0 : 1;
}

static int do_draw(unsigned char *px)
{
	static const char *vs = "attribute vec2 p;\nvoid main() { gl_Position = vec4(p, 0.0, 1.0); }\n";
	static const char *fs = "precision mediump float;\nuniform vec4 c;\nvoid main() { gl_FragColor = c; }\n";
	static const GLfloat tri[] = { -1, -1, 1, -1, -1, 1 };
	GLuint v, f, prog;
	GLint ok = 0;
	double total = 0;
	int i, ret;

	say("  compiling shaders...");
	v = shader(GL_VERTEX_SHADER, vs);
	f = shader(GL_FRAGMENT_SHADER, fs);
	if (!v || !f)
		return 2;
	prog = glCreateProgram();
	glAttachShader(prog, v);
	glAttachShader(prog, f);
	glBindAttribLocation(prog, 0, "p");
	glLinkProgram(prog);
	glGetProgramiv(prog, GL_LINK_STATUS, &ok);
	if (!ok) {
		say("  program link failed");
		return 2;
	}
	glUseProgram(prog);
	glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, tri);
	glEnableVertexAttribArray(0);
	glUniform4f(glGetUniformLocation(prog, "c"), 1, 0, 0, 1);
	say("  clear to blue, draw a red triangle (first shader run on the GPU)...");
	glClearColor(0, 0, 1, 1);
	glClear(GL_COLOR_BUFFER_BIT);
	glDrawArrays(GL_TRIANGLES, 0, 3);
	finish("first draw");
	read_back(px);
	ret = check_draw(px);
	if (ret)
		return ret;
	say("  30 more rounds of clear + draw + glFinish...");
	for (i = 0; i < 30; i++) {
		double t = now_ms();

		glClear(GL_COLOR_BUFFER_BIT);
		glDrawArrays(GL_TRIANGLES, 0, 3);
		glFinish();
		total += now_ms() - t;
	}
	say("  30 rounds: %.1f ms on average, GL error 0x%04x", total / 30, glGetError());
	read_back(px);
	return check_draw(px);
}

/* tex mode */
static const unsigned char quad_rgba[4][4] = {
	{ 255, 0, 0, 255 },	/* s < 0.5, t < 0.5: red */
	{ 0, 255, 0, 255 },	/* s >= 0.5, t < 0.5: green */
	{ 0, 0, 255, 255 },	/* s < 0.5, t >= 0.5: blue */
	{ 255, 255, 255, 255 },	/* s >= 0.5, t >= 0.5: white */
};
static GLuint tex_prog;

static int tex_setup(void)
{
	static const char *vs = "attribute vec2 p;\nvarying vec2 t;\n"
		"void main() { t = p * 0.5 + 0.5; gl_Position = vec4(p, 0.0, 1.0); }\n";
	static const char *fs = "precision mediump float;\nvarying vec2 t;\nuniform sampler2D s;\n"
		"void main() { gl_FragColor = texture2D(s, t); }\n";
	static const GLfloat strip[] = { -1, -1, 1, -1, -1, 1, 1, 1 };
	GLuint v = shader(GL_VERTEX_SHADER, vs), f = shader(GL_FRAGMENT_SHADER, fs);
	GLint ok = 0;

	if (!v || !f)
		return 2;
	tex_prog = glCreateProgram();
	glAttachShader(tex_prog, v);
	glAttachShader(tex_prog, f);
	glBindAttribLocation(tex_prog, 0, "p");
	glLinkProgram(tex_prog);
	glGetProgramiv(tex_prog, GL_LINK_STATUS, &ok);
	if (!ok) {
		say("  texture program link failed");
		return 2;
	}
	glUseProgram(tex_prog);
	glUniform1i(glGetUniformLocation(tex_prog, "s"), 0);
	glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, strip);
	glEnableVertexAttribArray(0);
	return 0;
}

static void tex_params(void)
{
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
}

/* draw texture tex over the bound 64x64 framebuffer and check the four quadrant centres */
static int tex_check(const char *what, GLuint tex, unsigned char *px)
{
	static const int at[4][2] = { { 16, 16 }, { 48, 16 }, { 16, 48 }, { 48, 48 } };
	int q, c, bad = 0;

	glViewport(0, 0, W, H);
	glClearColor(0, 0, 0, 0);
	glClear(GL_COLOR_BUFFER_BIT);
	glActiveTexture(GL_TEXTURE0);
	glBindTexture(GL_TEXTURE_2D, tex);
	glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
	finish(what);
	glReadPixels(0, 0, W, H, GL_RGBA, GL_UNSIGNED_BYTE, px);
	for (q = 0; q < 4; q++) {
		const unsigned char *p = px + 4 * (at[q][1] * W + at[q][0]);

		for (c = 0; c < 4; c++)
			if (abs(p[c] - quad_rgba[q][c]) > 8)
				break;
		if (c < 4)
			bad++;
		say("  %s: quadrant %d at (%d,%d) is %02x %02x %02x %02x, expected %02x %02x %02x %02x%s", what, q,
		    at[q][0], at[q][1], p[0], p[1], p[2], p[3], quad_rgba[q][0], quad_rgba[q][1], quad_rgba[q][2],
		    quad_rgba[q][3], c < 4 ? " WRONG" : "");
	}
	say("  %s: %s (GL error 0x%04x)", what, bad ? "FAILED" : "passed", glGetError());
	return bad ? 1 : 0;
}

/* upload a w x h four-quadrant texture (bgra: as GL_BGRA_EXT) and check it */
static int tex_upload(int w, int h, int bgra, unsigned char *px)
{
	char what[64];
	unsigned char *img, *row[2];
	size_t pitch = (size_t)w * 4;
	GLuint tex;
	double t;
	int x, y, half, ret;

	snprintf(what, sizeof(what), "%dx%d %s", w, h, bgra ? "BGRA" : "RGBA");
	img = malloc(pitch * h);
	row[0] = malloc(pitch);
	row[1] = malloc(pitch);
	if (!img || !row[0] || !row[1]) {
		say("  %s: out of memory", what);
		free(img), free(row[0]), free(row[1]);
		return 2;
	}
	for (half = 0; half < 2; half++)
		for (x = 0; x < w; x++) {
			const unsigned char *c = quad_rgba[2 * half + (x >= w / 2)];
			unsigned char *d = row[half] + 4 * x;

			d[0] = bgra ? c[2] : c[0];
			d[1] = c[1];
			d[2] = bgra ? c[0] : c[2];
			d[3] = c[3];
		}
	for (y = 0; y < h; y++)
		memcpy(img + pitch * y, row[y >= h / 2], pitch);
	glGenTextures(1, &tex);
	glBindTexture(GL_TEXTURE_2D, tex);
	tex_params();
	say("  %s: glTexImage2D (%zu KiB)...", what, pitch * h >> 10);
	t = now_ms();
	glTexImage2D(GL_TEXTURE_2D, 0, bgra ? GL_BGRA_EXT : GL_RGBA, w, h, 0, bgra ? GL_BGRA_EXT : GL_RGBA,
		     GL_UNSIGNED_BYTE, img);
	say("  %s: glTexImage2D done in %.1f ms, GL error 0x%04x", what, now_ms() - t, glGetError());
	ret = tex_check(what, tex, px);
	glDeleteTextures(1, &tex);
	free(img), free(row[0]), free(row[1]);
	return ret;
}

/* render the four quadrants into a w x h texture through a framebuffer object (scissored clears plus a draw
 * of the 64x64 pattern texture over the whole target), then check it like an uploaded one */
static int tex_render(int w, int h, GLuint pattern, GLuint fbo_small, unsigned char *px)
{
	char what[64];
	GLuint tex, fbo;
	int q, ret;

	snprintf(what, sizeof(what), "rendered %dx%d", w, h);
	glGenTextures(1, &tex);
	glBindTexture(GL_TEXTURE_2D, tex);
	tex_params();
	glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
	glGenFramebuffers(1, &fbo);
	glBindFramebuffer(GL_FRAMEBUFFER, fbo);
	glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0);
	q = glCheckFramebufferStatus(GL_FRAMEBUFFER);
	if (q != GL_FRAMEBUFFER_COMPLETE) {
		say("  %s: framebuffer object incomplete: 0x%04x", what, q);
		ret = 2;
		goto out;
	}
	say("  %s: scissored clears, then the pattern texture drawn over the whole target...", what);
	glViewport(0, 0, w, h);
	glEnable(GL_SCISSOR_TEST);
	for (q = 0; q < 4; q++) {
		glScissor(q & 1 ? w / 2 : 0, q & 2 ? h / 2 : 0, w / 2, h / 2);
		glClearColor(quad_rgba[q][0] / 255.0f, quad_rgba[q][1] / 255.0f, quad_rgba[q][2] / 255.0f, 1);
		glClear(GL_COLOR_BUFFER_BIT);
	}
	glDisable(GL_SCISSOR_TEST);
	glActiveTexture(GL_TEXTURE0);
	glBindTexture(GL_TEXTURE_2D, pattern);
	glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
	finish(what);
	glBindFramebuffer(GL_FRAMEBUFFER, fbo_small);
	ret = tex_check(what, tex, px);
out:
	glBindFramebuffer(GL_FRAMEBUFFER, fbo_small);
	glDeleteFramebuffers(1, &fbo);
	glDeleteTextures(1, &tex);
	return ret;
}

static int do_tex(GLuint fbo_small, unsigned char *px)
{
	static const int size[3][2] = { { 64, 64 }, { 2560, 1440 }, { 5120, 2880 } };
	const char *ext = (const char *)glGetString(GL_EXTENSIONS);
	int bgra = ext && has_ext(ext, "GL_EXT_texture_format_BGRA8888");
	GLint max = 0;
	GLuint pattern;
	int i, r, ret = 0;

	glGetIntegerv(GL_MAX_TEXTURE_SIZE, &max);
	say("  GL_MAX_TEXTURE_SIZE %d, GL_EXT_texture_format_BGRA8888 %s", max, bgra ? "yes" : "no");
	if (tex_setup())
		return 2;
	for (i = 0; i < 3; i++) {
		r = tex_upload(size[i][0], size[i][1], 0, px);
		ret = r > ret ? r : ret;
		if (bgra) {
			r = tex_upload(size[i][0], size[i][1], 1, px);
			ret = r > ret ? r : ret;
		}
	}
	{	/* the 64x64 pattern again, kept for the render test (nearest: exact colours when magnified) */
		unsigned char img[64 * 64 * 4];
		int x, y;

		for (y = 0; y < 64; y++)
			for (x = 0; x < 64; x++)
				memcpy(img + 4 * (64 * y + x), quad_rgba[2 * (y >= 32) + (x >= 32)], 4);
		glGenTextures(1, &pattern);
		glBindTexture(GL_TEXTURE_2D, pattern);
		tex_params();
		glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
		glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
		glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, 64, 64, 0, GL_RGBA, GL_UNSIGNED_BYTE, img);
	}
	r = tex_render(2560, 1440, pattern, fbo_small, px);
	ret = r > ret ? r : ret;
	glDeleteTextures(1, &pattern);
	return ret;
}

/* depth mode: Qt Quick draws opaque items front to back and relies on the depth test to keep what is behind hidden.
 * Clear to blue (depth 1.0), draw a red quad at depth 0.25 (near), then a green quad at depth 0.75 (far) with
 * GL_LESS: a working depth buffer leaves red, a missing one leaves green (the far quad, drawn last). */
static int do_depth(unsigned char *px)
{
	static const char *vs = "attribute vec2 p;\nuniform float z;\nvoid main() { gl_Position = vec4(p, z, 1.0); }\n";
	static const char *fs = "precision mediump float;\nuniform vec4 c;\nvoid main() { gl_FragColor = c; }\n";
	static const GLfloat quad[] = { -1, -1, 1, -1, -1, 1, 1, 1 };
	static const unsigned char red[4] = { 255, 0, 0, 255 }, green[4] = { 0, 255, 0, 255 };
	GLuint v, f, prog, rb;
	GLint ok = 0, bits = 0;
	int i, st, nred = 0, ngreen = 0;

	glGenRenderbuffers(1, &rb);
	glBindRenderbuffer(GL_RENDERBUFFER, rb);
	glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT16, W, H);
	glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER, rb);
	st = glCheckFramebufferStatus(GL_FRAMEBUFFER);
	glGetIntegerv(GL_DEPTH_BITS, &bits);
	say("  depth renderbuffer 16 bit attached: framebuffer status 0x%04x, GL_DEPTH_BITS %d", st, bits);
	if (st != GL_FRAMEBUFFER_COMPLETE)
		return 2;
	v = shader(GL_VERTEX_SHADER, vs);
	f = shader(GL_FRAGMENT_SHADER, fs);
	if (!v || !f)
		return 2;
	prog = glCreateProgram();
	glAttachShader(prog, v);
	glAttachShader(prog, f);
	glBindAttribLocation(prog, 0, "p");
	glLinkProgram(prog);
	glGetProgramiv(prog, GL_LINK_STATUS, &ok);
	if (!ok) {
		say("  program link failed");
		return 2;
	}
	glUseProgram(prog);
	glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, quad);
	glEnableVertexAttribArray(0);
	glEnable(GL_DEPTH_TEST);
	glDepthFunc(GL_LESS);
	glDepthMask(GL_TRUE);
	glClearColor(0, 0, 1, 1);
	glClearDepthf(1.0f);
	glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
	say("  red quad at depth 0.25, then green quad at depth 0.75, GL_LESS...");
	glUniform1f(glGetUniformLocation(prog, "z"), -0.5f);	/* NDC -0.5 = window depth 0.25 */
	glUniform4f(glGetUniformLocation(prog, "c"), 1, 0, 0, 1);
	glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
	glUniform1f(glGetUniformLocation(prog, "z"), 0.5f);	/* window depth 0.75 */
	glUniform4f(glGetUniformLocation(prog, "c"), 0, 1, 0, 1);
	glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
	finish("depth");
	read_back(px);
	for (i = 0; i < W * H; i++) {
		if (!memcmp(px + 4 * i, red, 4))
			nred++;
		else if (!memcmp(px + 4 * i, green, 4))
			ngreen++;
	}
	say("  depth: red (near quad kept) %d, green (far quad drew over it) %d, other %d, of %d", nred, ngreen,
	    W * H - nred - ngreen, W * H);
	say("  depth test: %s", nred == W * H ? "passed" : ngreen == W * H ? "FAILED: no depth buffer in effect"
	    : "FAILED: mixed pixels");
	glDisable(GL_DEPTH_TEST);
	return nred == W * H ? 0 : 1;
}

static int do_load(int secs, int interval_ms)
{
	static const char *vs = "attribute vec2 p;\nvarying vec2 v;\n"
		"void main() { v = p; gl_Position = vec4(p, 0.0, 1.0); }\n";
	static const char *fs = "precision highp float;\nvarying vec2 v;\nuniform float t;\n"
		"void main() {\n  vec2 z = v + t;\n  for (int i = 0; i < 32; i++)\n"
		"    z = vec2(sin(z.x * 1.7 + z.y), cos(z.y * 1.3 - z.x));\n"
		"  gl_FragColor = vec4(z * 0.5 + 0.5, 0.0, 1.0);\n}\n";
	static const GLfloat quad[] = { -1, -1, 1, -1, -1, 1, 1, 1 };
	double start, next, sec_start, t0, ft, sum = 0, mx = 0, mn = 1e9, w;
	int frames = 0, total = 0, sec = 1, i;
	GLuint prog, vsh, fsh, tex, fbo;
	GLenum err;
	GLint ok = 0, loc;

	glGenTextures(1, &tex);
	glBindTexture(GL_TEXTURE_2D, tex);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, 512, 512, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
	glGenFramebuffers(1, &fbo);
	glBindFramebuffer(GL_FRAMEBUFFER, fbo);
	glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0);
	i = glCheckFramebufferStatus(GL_FRAMEBUFFER);
	if (i != GL_FRAMEBUFFER_COMPLETE) {
		say("  framebuffer object incomplete: 0x%04x", i);
		return 2;
	}
	vsh = shader(GL_VERTEX_SHADER, vs);
	fsh = shader(GL_FRAGMENT_SHADER, fs);
	if (!vsh || !fsh)
		return 2;
	prog = glCreateProgram();
	glAttachShader(prog, vsh);
	glAttachShader(prog, fsh);
	glBindAttribLocation(prog, 0, "p");
	glLinkProgram(prog);
	glGetProgramiv(prog, GL_LINK_STATUS, &ok);
	if (!ok) {
		say("  program link failed");
		return 2;
	}
	glUseProgram(prog);
	loc = glGetUniformLocation(prog, "t");
	glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, quad);
	glEnableVertexAttribArray(0);
	glViewport(0, 0, 512, 512);
	say("  load: %d s, %s", secs, interval_ms > 0 ? "one frame per interval" : "back to back");
	start = next = sec_start = now_ms();
	while (now_ms() - start < secs * 1000.0) {
		glUniform1f(loc, (float)total * 0.01f);
		t0 = now_ms();
		glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
		glFinish();
		ft = now_ms() - t0;
		sum += ft;
		mx = ft > mx ? ft : mx;
		mn = ft < mn ? ft : mn;
		frames++;
		total++;
		if (now_ms() - sec_start >= 1000.0) {
			say("  load %d s: %d frames, GPU time per frame %.2f ms (min %.2f, max %.2f)", sec++, frames,
			    sum / frames, mn, mx);
			frames = 0;
			sum = mx = 0;
			mn = 1e9;
			sec_start = now_ms();
		}
		if (interval_ms > 0) {
			next += interval_ms;
			w = next - now_ms();
			if (w > 0)
				usleep((useconds_t)(w * 1000));
			else
				next = now_ms();
		}
	}
	err = glGetError();
	say("  load done: %d frames in %d s, GL error 0x%04x", total, secs, err);
	return err == GL_NO_ERROR ? 0 : 1;
}

#define TL_BIG 2048
#define TL_SMALL 512
#define TL_GRID (TL_BIG / TL_SMALL)
#define TL_N (TL_GRID * TL_GRID)

static GLuint tl_texture(int size, const unsigned char *data)
{
	GLuint t;

	glGenTextures(1, &t);
	glBindTexture(GL_TEXTURE_2D, t);
	/* filters first: with a non-mipmap filter Mesa allocates level 0 only */
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, size, size, 0, GL_RGBA, GL_UNSIGNED_BYTE, data);
	return t;
}

/* one frame: clear, then cover the framebuffer once with the small grid (big = 0) or the big texture */
static void tl_frame(int big, const GLuint *small, GLuint tbig, GLfloat quads[][8])
{
	static const GLfloat full[] = { -1, -1, 1, -1, -1, 1, 1, 1 };
	int i;

	glClear(GL_COLOR_BUFFER_BIT);
	if (big) {
		glBindTexture(GL_TEXTURE_2D, tbig);
		glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, full);
		glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
	} else {
		for (i = 0; i < TL_N; i++) {
			glBindTexture(GL_TEXTURE_2D, small[i]);
			glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, quads[i]);
			glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
		}
	}
	glFinish();
}

static int do_texload(int secs)
{
	static const char *vs = "attribute vec2 p;\nattribute vec2 c;\nvarying vec2 v;\n"
		"void main() { v = c; gl_Position = vec4(p, 0.0, 1.0); }\n";
	static const char *fs = "precision mediump float;\nvarying vec2 v;\nuniform sampler2D s;\n"
		"void main() { gl_FragColor = texture2D(s, v); }\n";
	static const GLfloat tc[] = { 0, 0, 1, 0, 0, 1, 1, 1 };
	static const char *name[2] = { "small", "big" };
	GLuint small[TL_N], tbig, target, fbo, prog, vsh, fsh;
	GLfloat quads[TL_N][8];
	double start, sec_start, t0, ft, sum[2] = { 0, 0 }, ssum = 0, mx = 0, mn = 1e9;
	int frames[2] = { 0, 0 }, sframes = 0, sec = 1, big = 0, i;
	unsigned char *pat;
	GLint ok = 0;
	GLenum err;

	pat = malloc((size_t)TL_BIG * TL_BIG * 4);
	if (!pat) {
		say("  texload: out of memory");
		return 2;
	}
	for (i = 0; i < TL_BIG * TL_BIG; i++) {
		pat[4 * i] = i;
		pat[4 * i + 1] = i >> 8;
		pat[4 * i + 2] = i >> 16;
		pat[4 * i + 3] = 255;
	}
	say("  texload: uploading %d textures of %dx%d and one of %dx%d...", TL_N, TL_SMALL, TL_SMALL, TL_BIG, TL_BIG);
	for (i = 0; i < TL_N; i++) {
		const GLfloat x0 = -1.0f + 2.0f * (i % TL_GRID) / TL_GRID, y0 = -1.0f + 2.0f * (i / TL_GRID) / TL_GRID;
		const GLfloat x1 = x0 + 2.0f / TL_GRID, y1 = y0 + 2.0f / TL_GRID;
		const GLfloat q[8] = { x0, y0, x1, y0, x0, y1, x1, y1 };

		memcpy(quads[i], q, sizeof(q));
		small[i] = tl_texture(TL_SMALL, pat);
	}
	tbig = tl_texture(TL_BIG, pat);
	target = tl_texture(TL_BIG, NULL);
	free(pat);
	glGenFramebuffers(1, &fbo);
	glBindFramebuffer(GL_FRAMEBUFFER, fbo);
	glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, target, 0);
	i = glCheckFramebufferStatus(GL_FRAMEBUFFER);
	if (i != GL_FRAMEBUFFER_COMPLETE) {
		say("  framebuffer object incomplete: 0x%04x", i);
		return 2;
	}
	vsh = shader(GL_VERTEX_SHADER, vs);
	fsh = shader(GL_FRAGMENT_SHADER, fs);
	if (!vsh || !fsh)
		return 2;
	prog = glCreateProgram();
	glAttachShader(prog, vsh);
	glAttachShader(prog, fsh);
	glBindAttribLocation(prog, 0, "p");
	glBindAttribLocation(prog, 1, "c");
	glLinkProgram(prog);
	glGetProgramiv(prog, GL_LINK_STATUS, &ok);
	if (!ok) {
		say("  program link failed");
		return 2;
	}
	glUseProgram(prog);
	glUniform1i(glGetUniformLocation(prog, "s"), 0);
	glActiveTexture(GL_TEXTURE0);
	glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 0, tc);
	glEnableVertexAttribArray(0);
	glEnableVertexAttribArray(1);
	glViewport(0, 0, TL_BIG, TL_BIG);
	glClearColor(0, 0, 0, 1);
	say("  texload: first frames (small, big)...");
	tl_frame(0, small, tbig, quads);
	tl_frame(1, small, tbig, quads);
	say("  texload: %d s, small and big alternating every second, back to back", secs);
	start = sec_start = now_ms();
	while (now_ms() - start < secs * 1000.0) {
		t0 = now_ms();
		tl_frame(big, small, tbig, quads);
		ft = now_ms() - t0;
		sum[big] += ft;
		frames[big]++;
		ssum += ft;
		sframes++;
		mx = ft > mx ? ft : mx;
		mn = ft < mn ? ft : mn;
		if (now_ms() - sec_start >= 1000.0) {
			say("  texload %d s (%s): %d frames, time per frame %.2f ms (min %.2f, max %.2f)", sec++, name[big],
			    sframes, ssum / sframes, mn, mx);
			sframes = 0;
			ssum = mx = 0;
			mn = 1e9;
			big = !big;
			sec_start = now_ms();
		}
	}
	err = glGetError();
	say("  texload done: small %d frames, mean %.2f ms; big %d frames, mean %.2f ms; GL error 0x%04x", frames[0],
	    frames[0] ? sum[0] / frames[0] : 0.0, frames[1], frames[1] ? sum[1] / frames[1] : 0.0, err);
	return err == GL_NO_ERROR && frames[0] && frames[1] ? 0 : 1;
}

struct wl_target {
	GLuint fbo, tex, depth;
	int size;
};

static int wl_target(struct wl_target *t, int size)
{
	GLenum st;

	t->size = size;
	t->tex = tl_texture(size, NULL);
	glGenRenderbuffers(1, &t->depth);
	glBindRenderbuffer(GL_RENDERBUFFER, t->depth);
	glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT16, size, size);
	glGenFramebuffers(1, &t->fbo);
	glBindFramebuffer(GL_FRAMEBUFFER, t->fbo);
	glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, t->tex, 0);
	glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER, t->depth);
	st = glCheckFramebufferStatus(GL_FRAMEBUFFER);
	if (st != GL_FRAMEBUFFER_COMPLETE) {
		say("  framebuffer object %dx%d with depth incomplete: 0x%04x", size, size, st);
		return 0;
	}
	return 1;
}

/* one frame: clear and cover each small target (big = 0) or the big target once */
static void wl_frame(int big, const struct wl_target *small, const struct wl_target *tbig, GLint col, int n)
{
	static const GLfloat full[] = { -1, -1, 1, -1, -1, 1, 1, 1 };
	const int count = big ? 1 : TL_N;
	int i;

	for (i = 0; i < count; i++) {
		const struct wl_target *t = big ? tbig : &small[i];

		glBindFramebuffer(GL_FRAMEBUFFER, t->fbo);
		glViewport(0, 0, t->size, t->size);
		glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
		glUniform4f(col, (n & 255) / 255.0f, i / 16.0f, 0.5f, 1.0f);
		glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, full);
		glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
	}
	glFinish();
}

static int do_wrload(int secs)
{
	static const char *vs = "attribute vec2 p;\nvoid main() { gl_Position = vec4(p, 0.0, 1.0); }\n";
	static const char *fs = "precision mediump float;\nuniform vec4 col;\nvoid main() { gl_FragColor = col; }\n";
	static const char *name[2] = { "small", "big" };
	struct wl_target small[TL_N], tbig;
	double start, sec_start, t0, ft, sum[2] = { 0, 0 }, ssum = 0, mx = 0, mn = 1e9;
	int frames[2] = { 0, 0 }, sframes = 0, sec = 1, big = 0, n = 0, i;
	GLuint prog, vsh, fsh;
	GLint ok = 0, col;
	GLenum err;

	say("  wrload: %d targets of %dx%d and one of %dx%d, each with a 16-bit depth buffer...", TL_N, TL_SMALL,
	    TL_SMALL, TL_BIG, TL_BIG);
	for (i = 0; i < TL_N; i++)
		if (!wl_target(&small[i], TL_SMALL))
			return 2;
	if (!wl_target(&tbig, TL_BIG))
		return 2;
	vsh = shader(GL_VERTEX_SHADER, vs);
	fsh = shader(GL_FRAGMENT_SHADER, fs);
	if (!vsh || !fsh)
		return 2;
	prog = glCreateProgram();
	glAttachShader(prog, vsh);
	glAttachShader(prog, fsh);
	glBindAttribLocation(prog, 0, "p");
	glLinkProgram(prog);
	glGetProgramiv(prog, GL_LINK_STATUS, &ok);
	if (!ok) {
		say("  program link failed");
		return 2;
	}
	glUseProgram(prog);
	col = glGetUniformLocation(prog, "col");
	glEnableVertexAttribArray(0);
	glEnable(GL_DEPTH_TEST);
	glDepthFunc(GL_LESS);
	glClearColor(0, 0, 0, 1);
	glClearDepthf(1.0f);
	say("  wrload: first frames (small, big)...");
	wl_frame(0, small, &tbig, col, n++);
	wl_frame(1, small, &tbig, col, n++);
	say("  wrload: %d s, small and big alternating every second, back to back", secs);
	start = sec_start = now_ms();
	while (now_ms() - start < secs * 1000.0) {
		t0 = now_ms();
		wl_frame(big, small, &tbig, col, n++);
		ft = now_ms() - t0;
		sum[big] += ft;
		frames[big]++;
		ssum += ft;
		sframes++;
		mx = ft > mx ? ft : mx;
		mn = ft < mn ? ft : mn;
		if (now_ms() - sec_start >= 1000.0) {
			say("  wrload %d s (%s): %d frames, time per frame %.2f ms (min %.2f, max %.2f)", sec++, name[big],
			    sframes, ssum / sframes, mn, mx);
			sframes = 0;
			ssum = mx = 0;
			mn = 1e9;
			big = !big;
			sec_start = now_ms();
		}
	}
	err = glGetError();
	say("  wrload done: small %d frames, mean %.2f ms; big %d frames, mean %.2f ms; GL error 0x%04x", frames[0],
	    frames[0] ? sum[0] / frames[0] : 0.0, frames[1], frames[1] ? sum[1] / frames[1] : 0.0, err);
	return err == GL_NO_ERROR && frames[0] && frames[1] ? 0 : 1;
}

#define CL_W 2560
#define CL_H 1440

struct cl_buf {
	GLuint tex, fbo;
	struct gbm_bo *bo;
	EGLImageKHR img;
	int w, h;
};

static PFNEGLCREATEIMAGEKHRPROC cl_create_image;
static PFNGLEGLIMAGETARGETTEXTURE2DOESPROC cl_target_tex;

static void cl_texparams(void)
{
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
}

/* framebuffer object on b->tex, cleared once so the source has defined contents */
static int cl_fbo(struct cl_buf *b, const char *what)
{
	GLenum st;

	glGenFramebuffers(1, &b->fbo);
	glBindFramebuffer(GL_FRAMEBUFFER, b->fbo);
	glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, b->tex, 0);
	st = glCheckFramebufferStatus(GL_FRAMEBUFFER);
	if (st != GL_FRAMEBUFFER_COMPLETE) {
		say("  %s: framebuffer object %dx%d incomplete: 0x%04x", what, b->w, b->h, st);
		return 0;
	}
	glViewport(0, 0, b->w, b->h);
	glClearColor(0.2f, 0.4f, 0.6f, 1.0f);
	glClear(GL_COLOR_BUFFER_BIT);
	return 1;
}

/* a normal GL texture: the driver picks the layout */
static int cl_gl(struct cl_buf *b, int w, int h, const char *what)
{
	b->w = w;
	b->h = h;
	b->bo = NULL;
	b->img = EGL_NO_IMAGE_KHR;
	glGenTextures(1, &b->tex);
	glBindTexture(GL_TEXTURE_2D, b->tex);
	cl_texparams();
	glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
	say("  %s: %dx%d GL texture", what, w, h);
	return cl_fbo(b, what);
}

/* a linear GBM buffer, imported as glamor imports its pixmaps (an EGL image of the gbm_bo), else as a dma-buf */
static int cl_gbm(struct cl_buf *b, struct gbm_device *gbm, EGLDisplay dpy, int w, int h, const char *what)
{
	b->w = w;
	b->h = h;
	b->bo = gbm_bo_create(gbm, w, h, GBM_FORMAT_XRGB8888, GBM_BO_USE_RENDERING | GBM_BO_USE_LINEAR);
	if (!b->bo) {
		say("  %s: gbm_bo_create %dx%d linear failed: %s", what, w, h, strerror(errno));
		return 0;
	}
	say("  %s: %dx%d linear gbm_bo, stride %u, modifier 0x%llx", what, w, h, gbm_bo_get_stride(b->bo),
	    (unsigned long long)gbm_bo_get_modifier(b->bo));
	b->img = cl_create_image(dpy, EGL_NO_CONTEXT, EGL_NATIVE_PIXMAP_KHR, (EGLClientBuffer)b->bo, NULL);
	if (b->img == EGL_NO_IMAGE_KHR) {
		int fd = gbm_bo_get_fd(b->bo);
		EGLint a[] = { EGL_WIDTH, w, EGL_HEIGHT, h, EGL_LINUX_DRM_FOURCC_EXT, GBM_FORMAT_XRGB8888,
			       EGL_DMA_BUF_PLANE0_FD_EXT, fd,
			       EGL_DMA_BUF_PLANE0_OFFSET_EXT, (EGLint)gbm_bo_get_offset(b->bo, 0),
			       EGL_DMA_BUF_PLANE0_PITCH_EXT, (EGLint)gbm_bo_get_stride(b->bo), EGL_NONE };

		say("  %s: EGL image of the gbm_bo failed (0x%04x), importing its dma-buf", what, eglGetError());
		if (fd >= 0) {
			b->img = cl_create_image(dpy, EGL_NO_CONTEXT, EGL_LINUX_DMA_BUF_EXT, NULL, a);
			close(fd);
		}
		if (b->img == EGL_NO_IMAGE_KHR) {
			say("  %s: dma-buf import failed: 0x%04x", what, eglGetError());
			return 0;
		}
	}
	glGenTextures(1, &b->tex);
	glBindTexture(GL_TEXTURE_2D, b->tex);
	cl_texparams();
	cl_target_tex(GL_TEXTURE_2D, (GLeglImageOES)b->img);
	if (glGetError() != GL_NO_ERROR) {
		say("  %s: glEGLImageTargetTexture2DOES failed", what);
		return 0;
	}
	return cl_fbo(b, what);
}

/* one frame: cover dst once with src, straight or turned by 90 degrees (dst is then CL_H x CL_W), cleared first or not */
static void cl_frame(const struct cl_buf *src, const struct cl_buf *dst, int rotated, int clear)
{
	static const GLfloat pos[] = { -1, -1, 1, -1, -1, 1, 1, 1 };
	static const GLfloat straight[] = { 0, 0, 1, 0, 0, 1, 1, 1 };
	static const GLfloat turned[] = { 0, 1, 0, 0, 1, 1, 1, 0 };	/* dst (x, y) reads src (y, 1 - x) */

	glBindFramebuffer(GL_FRAMEBUFFER, dst->fbo);
	glViewport(0, 0, dst->w, dst->h);
	if (clear)
		glClear(GL_COLOR_BUFFER_BIT);
	glBindTexture(GL_TEXTURE_2D, src->tex);
	glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, pos);
	glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 0, rotated ? turned : straight);
	glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
	glFinish();
}

static int do_copyload(int secs, struct gbm_device *gbm, EGLDisplay dpy)
{
	static const char *vs = "attribute vec2 p;\nattribute vec2 c;\nvarying vec2 v;\n"
		"void main() { v = c; gl_Position = vec4(p, 0.0, 1.0); }\n";
	static const char *fs = "precision mediump float;\nvarying vec2 v;\nuniform sampler2D t;\n"
		"void main() { gl_FragColor = texture2D(t, v); }\n";
	static const char *name[4] = { "straight-normal", "rotated-normal", "straight-linear", "rotated-linear" };
	struct cl_buf gsrc, gdst, grot, lsrc, ldst, lrot;
	const struct cl_buf *src[4] = { &gsrc, &gsrc, &lsrc, &lsrc }, *dst[4] = { &gdst, &grot, &ldst, &lrot };
	double start, sec_start, t0, ft, sum[4] = { 0, 0, 0, 0 }, ssum = 0, mx = 0, mn = 1e9;
	int frames[4] = { 0, 0, 0, 0 }, sframes = 0, sec = 1, v = 0, i;
	const char *glext = (const char *)glGetString(GL_EXTENSIONS);
	struct gbm_bo *probe;
	GLuint prog, vsh, fsh;
	GLint ok = 0;
	GLenum err;

	cl_create_image = (PFNEGLCREATEIMAGEKHRPROC)eglGetProcAddress("eglCreateImageKHR");
	cl_target_tex = (PFNGLEGLIMAGETARGETTEXTURE2DOESPROC)eglGetProcAddress("glEGLImageTargetTexture2DOES");
	if (!cl_create_image || !cl_target_tex || !glext || !has_ext(glext, "GL_OES_EGL_image")) {
		say("  copyload: no eglCreateImageKHR / GL_OES_EGL_image");
		return 2;
	}
	probe = gbm_bo_create(gbm, 64, 64, GBM_FORMAT_XRGB8888, GBM_BO_USE_RENDERING);
	if (probe) {
		say("  copyload: a GBM buffer without GBM_BO_USE_LINEAR gets modifier 0x%llx (0 = linear)",
		    (unsigned long long)gbm_bo_get_modifier(probe));
		gbm_bo_destroy(probe);
	}
	say("  copyload: buffers (6 of about 14 MiB)...");
	if (!cl_gl(&gsrc, CL_W, CL_H, "normal source") || !cl_gl(&gdst, CL_W, CL_H, "normal straight target") ||
	    !cl_gl(&grot, CL_H, CL_W, "normal rotated target") ||
	    !cl_gbm(&lsrc, gbm, dpy, CL_W, CL_H, "linear source") ||
	    !cl_gbm(&ldst, gbm, dpy, CL_W, CL_H, "linear straight target") ||
	    !cl_gbm(&lrot, gbm, dpy, CL_H, CL_W, "linear rotated target"))
		return 2;
	vsh = shader(GL_VERTEX_SHADER, vs);
	fsh = shader(GL_FRAGMENT_SHADER, fs);
	if (!vsh || !fsh)
		return 2;
	prog = glCreateProgram();
	glAttachShader(prog, vsh);
	glAttachShader(prog, fsh);
	glBindAttribLocation(prog, 0, "p");
	glBindAttribLocation(prog, 1, "c");
	glLinkProgram(prog);
	glGetProgramiv(prog, GL_LINK_STATUS, &ok);
	if (!ok) {
		say("  program link failed");
		return 2;
	}
	glUseProgram(prog);
	glUniform1i(glGetUniformLocation(prog, "t"), 0);
	glEnableVertexAttribArray(0);
	glEnableVertexAttribArray(1);
	glFinish();
	say("  copyload: first frames (each way once)...");
	for (i = 0; i < 4; i++)
		cl_frame(src[i], dst[i], i & 1, 0);
	say("  copyload: %d s, the four ways in turn, one per second, back to back", secs);
	start = sec_start = now_ms();
	while (now_ms() - start < secs * 1000.0) {
		t0 = now_ms();
		cl_frame(src[v], dst[v], v & 1, 0);
		ft = now_ms() - t0;
		sum[v] += ft;
		frames[v]++;
		ssum += ft;
		sframes++;
		mx = ft > mx ? ft : mx;
		mn = ft < mn ? ft : mn;
		if (now_ms() - sec_start >= 1000.0) {
			say("  copyload %d s (%s): %d frames, time per frame %.2f ms (min %.2f, max %.2f)", sec++, name[v],
			    sframes, ssum / sframes, mn, mx);
			sframes = 0;
			ssum = mx = 0;
			mn = 1e9;
			v = (v + 1) & 3;
			sec_start = now_ms();
		}
	}
	err = glGetError();
	say("  copyload done: %s %d frames, mean %.2f ms; %s %d frames, mean %.2f ms; %s %d frames, mean %.2f ms; "
	    "%s %d frames, mean %.2f ms; GL error 0x%04x",
	    name[0], frames[0], frames[0] ? sum[0] / frames[0] : 0.0, name[1], frames[1], frames[1] ? sum[1] / frames[1] : 0.0,
	    name[2], frames[2], frames[2] ? sum[2] / frames[2] : 0.0, name[3], frames[3], frames[3] ? sum[3] / frames[3] : 0.0,
	    err);
	return err == GL_NO_ERROR && frames[0] && frames[1] && frames[2] && frames[3] ? 0 : 1;
}

static int do_rsload(int secs)
{
	static const char *vs = "attribute vec2 p;\nattribute vec2 c;\nvarying vec2 v;\n"
		"void main() { v = c; gl_Position = vec4(p, 0.0, 1.0); }\n";
	static const char *fs = "precision mediump float;\nvarying vec2 v;\nuniform sampler2D t;\n"
		"void main() { gl_FragColor = texture2D(t, v); }\n";
	static const char *name[4] = { "2560-noclear", "2560-clear", "2048-noclear", "2048-clear" };
	struct cl_buf s25, d25, s20, d20;
	const struct cl_buf *src[4] = { &s25, &s25, &s20, &s20 }, *dst[4] = { &d25, &d25, &d20, &d20 };
	double start, sec_start, t0, ft, sum[4] = { 0, 0, 0, 0 }, ssum = 0, mx = 0, mn = 1e9;
	int frames[4] = { 0, 0, 0, 0 }, sframes = 0, sec = 1, v = 0, i;
	GLuint prog, vsh, fsh;
	GLint ok = 0;
	GLenum err;

	say("  rsload: buffers (2 of 14.06 MiB, 2 of 16 MiB)...");
	if (!cl_gl(&s25, CL_W, CL_H, "2560x1440 source") || !cl_gl(&d25, CL_W, CL_H, "2560x1440 target") ||
	    !cl_gl(&s20, TL_BIG, TL_BIG, "2048x2048 source") || !cl_gl(&d20, TL_BIG, TL_BIG, "2048x2048 target"))
		return 2;
	vsh = shader(GL_VERTEX_SHADER, vs);
	fsh = shader(GL_FRAGMENT_SHADER, fs);
	if (!vsh || !fsh)
		return 2;
	prog = glCreateProgram();
	glAttachShader(prog, vsh);
	glAttachShader(prog, fsh);
	glBindAttribLocation(prog, 0, "p");
	glBindAttribLocation(prog, 1, "c");
	glLinkProgram(prog);
	glGetProgramiv(prog, GL_LINK_STATUS, &ok);
	if (!ok) {
		say("  program link failed");
		return 2;
	}
	glUseProgram(prog);
	glUniform1i(glGetUniformLocation(prog, "t"), 0);
	glEnableVertexAttribArray(0);
	glEnableVertexAttribArray(1);
	glClearColor(0.1f, 0.2f, 0.3f, 1.0f);
	glFinish();
	say("  rsload: first frames (each way once)...");
	for (i = 0; i < 4; i++)
		cl_frame(src[i], dst[i], 0, i & 1);
	say("  rsload: %d s, the four ways in turn, one per second, back to back", secs);
	start = sec_start = now_ms();
	while (now_ms() - start < secs * 1000.0) {
		t0 = now_ms();
		cl_frame(src[v], dst[v], 0, v & 1);
		ft = now_ms() - t0;
		sum[v] += ft;
		frames[v]++;
		ssum += ft;
		sframes++;
		mx = ft > mx ? ft : mx;
		mn = ft < mn ? ft : mn;
		if (now_ms() - sec_start >= 1000.0) {
			say("  rsload %d s (%s): %d frames, time per frame %.2f ms (min %.2f, max %.2f)", sec++, name[v],
			    sframes, ssum / sframes, mn, mx);
			sframes = 0;
			ssum = mx = 0;
			mn = 1e9;
			v = (v + 1) & 3;
			sec_start = now_ms();
		}
	}
	err = glGetError();
	say("  rsload done: %s %d frames, mean %.2f ms; %s %d frames, mean %.2f ms; %s %d frames, mean %.2f ms; "
	    "%s %d frames, mean %.2f ms; GL error 0x%04x",
	    name[0], frames[0], frames[0] ? sum[0] / frames[0] : 0.0, name[1], frames[1], frames[1] ? sum[1] / frames[1] : 0.0,
	    name[2], frames[2], frames[2] ? sum[2] / frames[2] : 0.0, name[3], frames[3], frames[3] ? sum[3] / frames[3] : 0.0,
	    err);
	return err == GL_NO_ERROR && frames[0] && frames[1] && frames[2] && frames[3] ? 0 : 1;
}

int main(int argc, char **argv)
{
	static const EGLint ctx_attr[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
	static const unsigned char green[4] = { 0, 255, 0, 255 };
	const char *mode = argc > 1 ? argv[1] : "info";
	const int load = argc > 1 && !strcmp(argv[1], "load"), texload = argc > 1 && !strcmp(argv[1], "texload");
	const int wrload = argc > 1 && !strcmp(argv[1], "wrload"), copyload = argc > 1 && !strcmp(argv[1], "copyload");
	const int rsload = argc > 1 && !strcmp(argv[1], "rsload");
	const int nodearg = load ? 4 : (texload || wrload || copyload || rsload) ? 3 : 2;
	const char *node = argc > nodearg ? argv[nodearg] : "/dev/dri/renderD128";
	int secs = (load || texload || wrload || copyload || rsload) && argc > 2 ? atoi(argv[2]) : 10, interval_ms = load && argc > 3 ? atoi(argv[3]) : 0;
	const char *dbg = getenv("FD_MESA_DEBUG");
	PFNEGLGETPLATFORMDISPLAYEXTPROC get_display;
	struct gbm_device *gbm;
	EGLDisplay dpy;
	EGLContext ctx;
	EGLint major, minor;
	const char *ext, *renderer;
	unsigned char *px = NULL;
	GLuint tex, fbo;
	int fd, i, n, ret = 0;

	if (strcmp(mode, "info") && strcmp(mode, "clear") && strcmp(mode, "draw") && strcmp(mode, "tex") &&
	    strcmp(mode, "depth") && !load && !texload && !wrload && !copyload && !rsload) {
		fprintf(stderr, "usage: %s info|clear|draw|tex|depth [render node]\n"
			"       %s load SECONDS INTERVAL_MS [render node]\n"
			"       %s texload|wrload|copyload|rsload SECONDS [render node]\n", argv[0], argv[0], argv[0]);
		return 2;
	}
	if ((texload || wrload || copyload || rsload) && (secs < 2 || secs > 120)) {
		fprintf(stderr, "%s: SECONDS 2..120\n", mode);
		return 2;
	}
	if (load && (secs < 1 || secs > 120 || interval_ms < 0 || interval_ms > 1000)) {
		fprintf(stderr, "load: SECONDS 1..120, INTERVAL_MS 0..1000\n");
		return 2;
	}
	say("lumia-gl-test %s on %s (FD_MESA_DEBUG=%s)", mode, node, dbg ? dbg : "");
	fd = open(node, O_RDWR | O_CLOEXEC);
	if (fd < 0) {
		say("open %s: %s", node, strerror(errno));
		return 2;
	}
	gbm = gbm_create_device(fd);
	if (!gbm) {
		say("gbm_create_device failed");
		return 2;
	}
	say("GBM backend: %s", gbm_device_get_backend_name(gbm));
	ext = eglQueryString(EGL_NO_DISPLAY, EGL_EXTENSIONS);
	get_display = (PFNEGLGETPLATFORMDISPLAYEXTPROC)eglGetProcAddress("eglGetPlatformDisplayEXT");
	if (!ext || !get_display || (!has_ext(ext, "EGL_MESA_platform_gbm") && !has_ext(ext, "EGL_KHR_platform_gbm"))) {
		say("no EGL GBM platform (client extensions: %s)", ext ? ext : "none");
		return 2;
	}
	say("eglInitialize (loads the Mesa driver)...");
	dpy = get_display(EGL_PLATFORM_GBM_KHR, gbm, NULL);
	if (dpy == EGL_NO_DISPLAY || !eglInitialize(dpy, &major, &minor)) {
		say("EGL initialisation failed: 0x%04x", eglGetError());
		return 2;
	}
	say("EGL %d.%d, vendor %s, version %s", major, minor, eglQueryString(dpy, EGL_VENDOR),
	    eglQueryString(dpy, EGL_VERSION));
	ext = eglQueryString(dpy, EGL_EXTENSIONS);
	if (!ext || !has_ext(ext, "EGL_KHR_surfaceless_context") || !has_ext(ext, "EGL_KHR_no_config_context")) {
		say("missing EGL_KHR_surfaceless_context or EGL_KHR_no_config_context");
		return 2;
	}
	eglBindAPI(EGL_OPENGL_ES_API);
	ctx = eglCreateContext(dpy, EGL_NO_CONFIG_KHR, EGL_NO_CONTEXT, ctx_attr);
	if (ctx == EGL_NO_CONTEXT || !eglMakeCurrent(dpy, EGL_NO_SURFACE, EGL_NO_SURFACE, ctx)) {
		say("GLES 2 context failed: 0x%04x", eglGetError());
		return 2;
	}
	renderer = (const char *)glGetString(GL_RENDERER);
	say("GL_VENDOR %s", glGetString(GL_VENDOR));
	say("GL_RENDERER %s", renderer ? renderer : "(none)");
	say("GL_VERSION %s", glGetString(GL_VERSION));
	say("GL_SHADING_LANGUAGE_VERSION %s", glGetString(GL_SHADING_LANGUAGE_VERSION));
	if (!renderer || (!strstr(renderer, "FD") && !strstr(renderer, "Adreno"))) {
		say("not running on the GPU (software renderer?)");
		ret = 2;
		goto done;
	}
	if (!strcmp(mode, "info"))
		goto done;
	if (load) {
		ret = do_load(secs, interval_ms);
		goto done;
	}
	if (texload) {
		ret = do_texload(secs);
		goto done;
	}
	if (wrload) {
		ret = do_wrload(secs);
		goto done;
	}
	if (copyload) {
		ret = do_copyload(secs, gbm, dpy);
		goto done;
	}
	if (rsload) {
		ret = do_rsload(secs);
		goto done;
	}

	px = calloc(W * H, 4);
	glGenTextures(1, &tex);
	glBindTexture(GL_TEXTURE_2D, tex);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, W, H, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
	glGenFramebuffers(1, &fbo);
	glBindFramebuffer(GL_FRAMEBUFFER, fbo);
	glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0);
	i = glCheckFramebufferStatus(GL_FRAMEBUFFER);
	if (!px || i != GL_FRAMEBUFFER_COMPLETE) {
		say("framebuffer object incomplete: 0x%04x", i);
		ret = 2;
		goto done;
	}
	glViewport(0, 0, W, H);
	if (!strcmp(mode, "clear")) {
		say("  clear to green...");
		glClearColor(0, 1, 0, 1);
		glClear(GL_COLOR_BUFFER_BIT);
		finish("clear");
		read_back(px);
		for (i = n = 0; i < W * H; i++)
			if (!memcmp(px + 4 * i, green, 4))
				n++;
			else if (n + 3 > i)
				say("  pixel (%d,%d) is %02x %02x %02x %02x, expected green", i % W, i / W,
				    px[4 * i], px[4 * i + 1], px[4 * i + 2], px[4 * i + 3]);
		say("  green %d of %d", n, W * H);
		ret = n == W * H ? 0 : 1;
	} else if (!strcmp(mode, "tex")) {
		ret = do_tex(fbo, px);
	} else if (!strcmp(mode, "depth")) {
		ret = do_depth(px);
	} else {
		ret = do_draw(px);
	}
done:
	eglMakeCurrent(dpy, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
	eglDestroyContext(dpy, ctx);
	eglTerminate(dpy);
	gbm_device_destroy(gbm);
	close(fd);
	free(px);
	say("RESULT %s: %s", mode, ret == 0 ? "PASSED" : ret == 1 ? "FAILED (wrong pixels)" : "FAILED (setup)");
	return ret;
}
