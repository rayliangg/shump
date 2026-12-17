#ifndef EXACTMATH_H
#define EXACTMATH_H

#include <stdint.h>

int64_t floor_to_int(double x);

// Python 的 /，int 除 int 也有小數
double true_div(double a, double b);

// 一樣大就拿第一個，跟 Python 一樣
int64_t min_int(int64_t a, int64_t b);
int64_t max_int(int64_t a, int64_t b);
double min_double(double a, double b);
double max_double(double a, double b);

double exact_sin(double x);
double exact_cos(double x);
double exact_atan2(double y, double x);

#endif
