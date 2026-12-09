"""xorshift32，同一個 seed 三個版本抽到的要一樣"""
import math

_MASK = 0xFFFFFFFF
_SCALE = 1.0 / 4294967296.0


class Rng:
    def __init__(self, seed=1):
        self.state = 0
        self.seed(seed)

    def seed(self, seed):
        s = (int(seed) * 2654435761 + 0x9E3779B9) & _MASK
        if s == 0:                  # state 是 0 會一直抽到 0
            s = 0x6D2B79F5
        self.state = s

    def next_u32(self):
        x = self.state
        x = x ^ ((x << 13) & _MASK)
        x = x ^ (x >> 17)
        x = x ^ ((x << 5) & _MASK)
        self.state = x
        return x

    def random(self):
        return self.next_u32() * _SCALE

    def uniform(self, a, b):
        return a + (b - a) * self.random()

    def randint(self, a, b):
        """包含 b"""
        return a + int(math.floor(self.random() * (b - a + 1)))

    def chance(self, p):
        return self.random() < p

    def weighted(self, pairs):
        total = 0
        for pair in pairs:
            total += pair[1]
        r = self.random() * total
        for pair in pairs:
            r -= pair[1]
            if r < 0:
                return pair[0]
        last = pairs[len(pairs) - 1]
        return last[0]
