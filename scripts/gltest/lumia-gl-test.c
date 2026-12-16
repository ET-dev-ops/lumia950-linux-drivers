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

int main(int argc, char **argv)
{
	static const EGLint ctx_attr[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
	static const unsigned char green[4] = { 0, 255, 0, 255 };
	const char *mode = argc > 1 ? argv[1] : "info";
	const int load = argc > 1 && !strcmp(argv[1], "load");
	const char *node = argc > (load ? 4 : 2) ? argv[load ? 4 : 2] : "/dev/dri/renderD128";
	int secs = load && argc > 2 ? atoi(argv[2]) : 10, interval_ms = load && argc > 3 ? atoi(argv[3]) : 0;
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
	    strcmp(mode, "depth") && !load) {
		fprintf(stderr, "usage: %s info|clear|draw|tex|depth [render node]\n"
			"       %s load SECONDS INTERVAL_MS [render node]\n", argv[0], argv[0]);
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
