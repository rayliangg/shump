// 照 py/rng.py 翻的，next_u32 用 uint32_t 所以不用 mask
#include "exactmath.h"
#include "rng.h"

void Rng::seed(uint32_t seed_mod_2_32) {
    uint64_t s = ((uint64_t) seed_mod_2_32 * 2654435761ULL + 0x9E3779B9ULL) & 0xFFFFFFFFULL;
    if (s != 0) {
        state = (uint32_t) s;
    } else {
        state = 0x6D2B79F5u;
    }
}

uint32_t Rng::next_u32() {
    uint32_t x = state;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    state = x;
    return x;
}

double Rng::random() {
    return (double) next_u32() * (1.0 / 4294967296.0);
}

double Rng::uniform(double a, double b) {
    return a + (b - a) * random();
}

int64_t Rng::randint(int64_t a, int64_t b) {
    return a + floor_to_int(random() * (double) (b - a + 1));
}

bool Rng::chance(double p) {
    return random() < p;
}

int Rng::weighted(const int64_t* weights, int n) {
    int64_t total = 0;
    for (int i = 0; i < n; i++) {
        total += weights[i];
    }
    double r = random() * (double) total;
    for (int i = 0; i < n; i++) {
        r -= (double) weights[i];
        if (r < 0) {
            return i;
        }
    }
    return n - 1;
}
