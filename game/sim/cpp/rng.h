#ifndef RNG_H
#define RNG_H

#include <stdint.h>

struct Rng {
    uint32_t state;

    void seed(uint32_t seed_mod_2_32);
    uint32_t next_u32();
    double random();
    double uniform(double a, double b);
    int64_t randint(int64_t a, int64_t b);   // 包含 b
    bool chance(double p);
    int weighted(const int64_t* weights, int n);
};

#endif
