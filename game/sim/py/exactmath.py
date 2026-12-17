"""自己算 sin、cos、atan2，只用 + - * / 和 floor
math.sin 跟 JS 的 Math.sin 可能差最後一個 bit，玩久了整局就不一樣
"""
import math

PI = 3.141592653589793
HALF_PI = 1.5707963267948966
QUARTER_PI = 0.7853981633974483
TAN_PI_8 = 0.41421356237309503


def _sign(n):
    if n % 2 == 1:
        return -1.0
    return 1.0


# 高次項在前，build.py 會讀這三個 tuple，不要改名
_sin_list = []
for n in range(7, -1, -1):
    _sin_list.append(_sign(n) / math.factorial(2 * n + 1))
_SIN = tuple(_sin_list)

_cos_list = []
for n in range(8, -1, -1):
    _cos_list.append(_sign(n) / math.factorial(2 * n))
_COS = tuple(_cos_list)

_atan_list = []
for n in range(20, -1, -1):
    _atan_list.append(_sign(n) / (2 * n + 1))
_ATAN = tuple(_atan_list)


def _horner(coeffs, x2):
    acc = 0.0
    for c in coeffs:
        acc = acc * x2 + c
    return acc


def sin(x):
    # 縮到 |r| <= pi/4 再算
    k = math.floor(x / HALF_PI + 0.5)
    r = x - k * HALF_PI
    r2 = r * r
    q = k % 4
    if q == 0:
        return r * _horner(_SIN, r2)
    elif q == 1:
        return _horner(_COS, r2)
    elif q == 2:
        return -(r * _horner(_SIN, r2))
    else:
        return -_horner(_COS, r2)


def cos(x):
    k = math.floor(x / HALF_PI + 0.5)
    r = x - k * HALF_PI
    r2 = r * r
    q = k % 4
    if q == 0:
        return _horner(_COS, r2)
    elif q == 1:
        return -(r * _horner(_SIN, r2))
    elif q == 2:
        return -_horner(_COS, r2)
    else:
        return r * _horner(_SIN, r2)


def _atan_unit(t):
    """0 <= t <= 1"""
    if t > TAN_PI_8:
        return QUARTER_PI + _atan_unit_small((t - 1.0) / (t + 1.0))
    return _atan_unit_small(t)


def _atan_unit_small(u):
    """|u| <= tan(pi/8)"""
    return u * _horner(_ATAN, u * u)


def atan2(y, x):
    ax = abs(x)
    ay = abs(y)
    if ax == 0.0 and ay == 0.0:
        return 0.0
    if ax >= ay:
        a = _atan_unit(ay / ax)
    else:
        a = HALF_PI - _atan_unit(ax / ay)
    if x < 0:
        a = PI - a
    if y < 0:
        a = -a
    return a
