// SPDX-License-Identifier: GPL-2.0-only
/*
 * lumia-membench: CPU and memory numbers for the memory clock tests (lumia-gpuclock-test mode cpubw).
 *   clock CPU               the CPU's clock: loops of 100 dependent adds (1 cycle each on Cortex-A53 and A57)
 *   copy CPU|all SECONDS    memcpy bandwidth, STREAM convention (bytes read + bytes written), 2 x 32 MiB per
 *                           thread; "all": one thread pinned to each online CPU, started together
 *   lat CPU MIB             load-to-use latency: a random cyclic pointer chase over MIB MiB in 64-byte lines
 *   duty CPU PCT SECONDS    a light periodic load: busy PCT % of every 50 ms on CPU, asleep the rest
 * Each prints one line. Exit status 1 on a usage or allocation error.
 */
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#define BUF (32u << 20)

static volatile uintptr_t sink;

static double now(void)
{
	struct timespec t;

	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec + t.tv_nsec / 1e9;
}

static int pin(int cpu)	/* the calling thread */
{
	cpu_set_t s;

	CPU_ZERO(&s);
	CPU_SET(cpu, &s);
	return sched_setaffinity(0, sizeof(s), &s);
}

static void adds(uint64_t loops)
{
	uint64_t x = 0;

	for (uint64_t i = 0; i < loops; i++)
		__asm__ volatile(".rept 100\n\tadd %0, %0, #1\n\t.endr" : "+r"(x));
	sink = x;
}

static int clock_mhz(int cpu)
{
	const uint64_t loops = 5000000;
	double t;

	if (pin(cpu))
		return perror("sched_setaffinity"), 1;
	adds(loops / 10);
	t = now();
	adds(loops);
	t = now() - t;
	printf("CPU %d clock: %.0f MHz\n", cpu, loops * 100.0 / t / 1e6);
	return 0;
}

struct job {
	int cpu;
	double secs, rate;
	pthread_barrier_t *bar;
};

static void *copy_thread(void *p)
{
	struct job *j = p;
	char *a = NULL, *b = NULL;
	double t0, t, bytes = 0;

	if (pin(j->cpu) == 0) {
		a = malloc(BUF);
		b = malloc(BUF);
	}
	if (a && b) {
		memset(a, 1, BUF);
		memset(b, 2, BUF);
	}
	pthread_barrier_wait(j->bar);
	if (!a || !b) {
		j->rate = -1;
		free(a);
		free(b);
		return NULL;
	}
	t0 = now();
	do {
		memcpy(b, a, BUF);
		__asm__ volatile("" : : "r"(b) : "memory");
		bytes += 2.0 * BUF;
		t = now() - t0;
	} while (t < j->secs);
	sink = b[BUF - 1];
	j->rate = bytes / t / 1e6;
	free(a);
	free(b);
	return NULL;
}

static int copy_bw(const char *which, double secs)
{
	int n = 1, first = atoi(which), i, bad = 0;
	double sum = 0, lo = 1e30, hi = 0;
	pthread_barrier_t bar;
	struct job *jobs;
	pthread_t *th;

	if (!strcmp(which, "all")) {
		n = (int)sysconf(_SC_NPROCESSORS_ONLN);
		first = 0;
	}
	jobs = calloc(n, sizeof(*jobs));
	th = calloc(n, sizeof(*th));
	if (!jobs || !th || pthread_barrier_init(&bar, NULL, n))
		return fprintf(stderr, "out of memory\n"), 1;
	for (i = 0; i < n; i++) {
		jobs[i] = (struct job){ .cpu = first + i, .secs = secs, .bar = &bar };
		if (pthread_create(&th[i], NULL, copy_thread, &jobs[i]))
			return fprintf(stderr, "pthread_create failed\n"), 1;
	}
	for (i = 0; i < n; i++) {
		pthread_join(th[i], NULL);
		if (jobs[i].rate < 0) {
			bad = 1;
			continue;
		}
		sum += jobs[i].rate;
		lo = jobs[i].rate < lo ? jobs[i].rate : lo;
		hi = jobs[i].rate > hi ? jobs[i].rate : hi;
	}
	if (bad)
		return fprintf(stderr, "a copy thread failed (pinning or memory)\n"), 1;
	if (n == 1)
		printf("copy on CPU %d: %.0f MB/s\n", first, sum);
	else
		printf("copy on %d CPUs: %.0f MB/s (per CPU %.0f-%.0f)\n", n, sum, lo, hi);
	return 0;
}

static int latency(int cpu, size_t mib)
{
	size_t n = (mib << 20) / 64, i, steps = 10000000;
	uint64_t r = 0x9e3779b97f4a7c15ull;
	size_t *order = malloc(n * sizeof(*order));
	char *buf = aligned_alloc(64, n * 64);
	void **p;
	double t;

	if (!order || !buf)
		return fprintf(stderr, "out of memory\n"), 1;
	if (pin(cpu))
		return perror("sched_setaffinity"), 1;
	for (i = 0; i < n; i++)
		order[i] = i;
	for (i = n - 1; i > 0; i--) {	/* Fisher-Yates with xorshift64 */
		size_t k, tmp;

		r ^= r << 13;
		r ^= r >> 7;
		r ^= r << 17;
		k = r % (i + 1);
		tmp = order[i];
		order[i] = order[k];
		order[k] = tmp;
	}
	for (i = 0; i < n; i++)
		*(void **)(buf + order[i] * 64) = buf + order[(i + 1) % n] * 64;
	p = (void **)(buf + order[0] * 64);
	free(order);
	for (i = 0; i < n; i++)	/* warm the TLBs and caches as far as they go */
		p = *p;
	t = now();
	for (i = 0; i < steps; i++)
		p = *p;
	t = now() - t;
	sink = (uintptr_t)p;
	printf("latency on CPU %d, %zu MiB: %.1f ns\n", cpu, mib, t * 1e9 / steps);
	free(buf);
	return 0;
}

static int duty(int cpu, int pct, double secs)
{
	const double period = 0.05;
	double busy = period * pct / 100, t0 = now(), s;
	struct timespec ts;

	if (pct < 0 || pct > 100)
		return fprintf(stderr, "PCT 0-100\n"), 1;
	if (pin(cpu))
		return perror("sched_setaffinity"), 1;
	while (now() - t0 < secs) {
		s = now();
		while (now() - s < busy)
			;
		ts.tv_sec = 0;
		ts.tv_nsec = (long)((period - busy) * 1e9);
		if (ts.tv_nsec > 0)
			nanosleep(&ts, NULL);
	}
	printf("duty on CPU %d: busy %d%% of every 50 ms for %.0f s\n", cpu, pct, secs);
	return 0;
}

int main(int argc, char **argv)
{
	if (argc == 3 && !strcmp(argv[1], "clock"))
		return clock_mhz(atoi(argv[2]));
	if (argc == 4 && !strcmp(argv[1], "copy"))
		return copy_bw(argv[2], atof(argv[3]));
	if (argc == 4 && !strcmp(argv[1], "lat"))
		return latency(atoi(argv[2]), (size_t)atol(argv[3]));
	if (argc == 5 && !strcmp(argv[1], "duty"))
		return duty(atoi(argv[2]), atoi(argv[3]), atof(argv[4]));
	fprintf(stderr, "usage: %s clock CPU | copy CPU|all SECONDS | lat CPU MIB | duty CPU PCT SECONDS\n", argv[0]);
	return 1;
}
