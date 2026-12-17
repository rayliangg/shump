#include <cmath>

#include "exactmath.h"
#include "rules_gen.h"

int64_t floor_to_int(double x) {
    return (int64_t) std::floor(x);
}

double true_div(double a, double b) {
    return a / b;
}

int64_t min_int(int64_t a, int64_t b) {
    if (b < a) {
        return b;
    }
    return a;
}

int64_t max_int(int64_t a, int64_t b) {
    if (b > a) {
        return b;
    }
    return a;
}

double min_double(double a, double b) {
    if (b < a) {
        return b;
    }
    return a;
}

double max_double(double a, double b) {
    if (b > a) {
        return b;
    }
    return a;
}

static double horner(const double* coeffs, int n, double x2) {
    double acc = 0.0;
    for (int i = 0; i < n; i++) {
        acc = acc * x2 + coeffs[i];
    }
    return acc;
}

// C++ 的負數 % 會得到負的
static int64_t mod4(int64_t k) {
    return ((k % 4) + 4) % 4;
}

double exact_sin(double x) {
    double k = std::floor(x / EXACT_HALF_PI + 0.5);
    double r = x - k * EXACT_HALF_PI;
    double r2 = r * r;
    int64_t q = mod4((int64_t) k);
    if (q == 0) {
        return r * horner(EXACT_SIN, EXACT_SIN_LEN, r2);
    } else if (q == 1) {
        return horner(EXACT_COS, EXACT_COS_LEN, r2);
    } else if (q == 2) {
        return -(r * horner(EXACT_SIN, EXACT_SIN_LEN, r2));
    } else {
        return -horner(EXACT_COS, EXACT_COS_LEN, r2);
    }
}

double exact_cos(double x) {
    double k = std::floor(x / EXACT_HALF_PI + 0.5);
    double r = x - k * EXACT_HALF_PI;
    double r2 = r * r;
    int64_t q = mod4((int64_t) k);
    if (q == 0) {
        return horner(EXACT_COS, EXACT_COS_LEN, r2);
    } else if (q == 1) {
        return -(r * horner(EXACT_SIN, EXACT_SIN_LEN, r2));
    } else if (q == 2) {
        return -horner(EXACT_COS, EXACT_COS_LEN, r2);
    } else {
        return r * horner(EXACT_SIN, EXACT_SIN_LEN, r2);
    }
}

static double atan_unit_small(double u) {
    return u * horner(EXACT_ATAN, EXACT_ATAN_LEN, u * u);
}

static double atan_unit(double t) {
    if (t > EXACT_TAN_PI_8) {
        return EXACT_QUARTER_PI + atan_unit_small((t - 1.0) / (t + 1.0));
    }
    return atan_unit_small(t);
}

double exact_atan2(double y, double x) {
    double ax = std::fabs(x);
    double ay = std::fabs(y);
    if (ax == 0.0 && ay == 0.0) {
        return 0.0;
    }
    double a;
    if (ax >= ay) {
        a = atan_unit(ay / ax);
    } else {
        a = EXACT_HALF_PI - atan_unit(ax / ay);
    }
    if (x < 0) {
        a = EXACT_PI - a;
    }
    if (y < 0) {
        a = -a;
    }
    return a;
}
