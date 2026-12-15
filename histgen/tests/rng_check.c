/*
 * An independent C version of histgen/rng.py, written from the comment at the
 * top of that file. test_rng.py compiles it, runs it and compares the output.
 *
 *   rng_check raw INITSTATE INITSEQ COUNT    COUNT raw outputs
 *   rng_check stream SEED HEXNAME COUNT      the same, from a named stream
 *   rng_check calls SEED HEXNAME COUNT       COUNT rounds of every call
 *
 * HEXNAME is the name's bytes in hexadecimal, so that no locale or shell can
 * alter them. Each output is one line.
 */
#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TWO32 (UINT64_C(1) << 32)

struct rng {
	uint64_t state;
	uint64_t inc;
};

static uint32_t draw(struct rng *r)
{
	uint64_t old = r->state;
	uint32_t x = (uint32_t)(((old >> 18) ^ old) >> 27);
	unsigned int rot = (unsigned int)(old >> 59);

	r->state = old * UINT64_C(6364136223846793005) + r->inc;
	return (x >> rot) | (x << ((32 - rot) & 31));
}

static struct rng seeded(uint64_t initstate, uint64_t initseq)
{
	struct rng r;

	r.state = 0;
	r.inc = (initseq << 1) | 1;
	draw(&r);
	r.state += initstate;
	draw(&r);
	return r;
}

static uint64_t fnv(uint64_t h, const unsigned char *bytes, size_t len)
{
	size_t i;

	for (i = 0; i < len; i++)
		h = (h ^ bytes[i]) * UINT64_C(1099511628211);
	return h;
}

static uint64_t mix(uint64_t z)
{
	z = (z ^ (z >> 30)) * UINT64_C(0xBF58476D1CE4E5B9);
	z = (z ^ (z >> 27)) * UINT64_C(0x94D049BB133111EB);
	return z ^ (z >> 31);
}

static struct rng stream(uint64_t seed, const unsigned char *name, size_t len)
{
	const uint64_t basis = UINT64_C(14695981039346656037);
	unsigned char low_first[8];
	int i;

	for (i = 0; i < 8; i++)
		low_first[i] = (unsigned char)(seed >> (8 * i));
	return seeded(mix(fnv(fnv(basis, low_first, 8), name, len)),
		mix(fnv(basis, name, len)));
}

static uint64_t below(struct rng *r, uint64_t n)
{
	uint64_t threshold = (TWO32 - n) % n;
	uint64_t value;

	do {
		value = draw(r);
	} while (value < threshold);
	return value % n;
}

static int64_t between(struct rng *r, int64_t a, int64_t b)
{
	return a + (int64_t)below(r, (uint64_t)b - (uint64_t)a + 1);
}

static bool chance(struct rng *r, uint64_t num, uint64_t den)
{
	return below(r, den) < num;
}

/* The index of the chosen weight. */
static int weighted(struct rng *r, const uint64_t *weights, int count)
{
	uint64_t total = 0, left;
	int i;

	for (i = 0; i < count; i++)
		total += weights[i];
	left = below(r, total);
	for (i = 0; left >= weights[i]; i++)
		left -= weights[i];
	return i;
}

static void shuffle(struct rng *r, int *items, int count)
{
	int i;

	for (i = count - 1; i > 0; i--) {
		int j = (int)below(r, (uint64_t)i + 1);
		int swap = items[i];

		items[i] = items[j];
		items[j] = swap;
	}
}

/* test_rng.py has the same calls in the same order. */
static void all_calls(struct rng *r)
{
	static const uint64_t weights[] = { 0, 3, 0, 1, 4000000000u, 0 };
	static const char *words[] = { "barley", "bitumen", "lintel" };
	int items[10];
	int i;

	printf("%" PRIu64 "\n", below(r, 1));
	printf("%" PRIu64 "\n", below(r, 6));
	printf("%" PRIu64 "\n", below(r, (UINT64_C(1) << 31) + 1));
	printf("%" PRIu64 "\n", below(r, TWO32));
	printf("%" PRId64 "\n", between(r, -7, 5));
	printf("%" PRId64 "\n", between(r, INT64_MIN, INT64_MIN + 9));
	printf("%" PRId64 "\n", between(r, INT64_MAX - 9, INT64_MAX));
	printf("%d\n", chance(r, 1, 3));
	printf("%d\n", chance(r, 0, 3));
	printf("%d\n", chance(r, TWO32 - 1, TWO32));
	printf("%s\n", words[below(r, 3)]);
	printf("%d\n", weighted(r, weights, 6));
	printf("%d\n", weighted(r, weights, 4));
	for (i = 0; i < 10; i++)
		items[i] = i;
	shuffle(r, items, 10);
	for (i = 0; i < 10; i++)
		printf("%d%s", items[i], i < 9 ? " " : "\n");
	/* Shows that both sides have used the same number of draws. */
	printf("%" PRIu32 "\n", draw(r));
}

int main(int argc, char **argv)
{
	struct rng r;
	long count, i;

	if (argc != 5) {
		fprintf(stderr, "usage: rng_check raw|stream|calls A B COUNT\n");
		return 2;
	}
	count = strtol(argv[4], NULL, 10);
	if (strcmp(argv[1], "raw") == 0) {
		r = seeded(strtoull(argv[2], NULL, 10),
			strtoull(argv[3], NULL, 10));
	} else {
		unsigned char name[256];
		size_t len = strlen(argv[3]) / 2, at;

		if (len > sizeof(name))
			return 2;
		for (at = 0; at < len; at++) {
			unsigned int byte;

			if (sscanf(argv[3] + 2 * at, "%2x", &byte) != 1)
				return 2;
			name[at] = (unsigned char)byte;
		}
		r = stream(strtoull(argv[2], NULL, 10), name, len);
	}
	for (i = 0; i < count; i++) {
		if (strcmp(argv[1], "calls") == 0)
			all_calls(&r);
		else
			printf("%" PRIu32 "\n", draw(&r));
	}
	return 0;
}
