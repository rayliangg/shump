"""特效。亂數用自己的，不要用到 world.rng"""
import math
import random

import pygame

from game.sim import rules as R

STAR_LAYERS = [(60, 1.2, 1, 120), (35, 2.6, 2, 200)]
MAX_PARTICLES = 600
SPARK_DRAG = 0.9      # 每 frame 乘一次

# 粒子 [x, y, vx, vy, 剩餘壽命, 總壽命, 大小, 顏色]
# 圓環 [x, y, 半徑, 變大速度, 剩餘壽命, 總壽命, 顏色, 線寬]
# 文字 [圖片, x, y, 剩餘壽命]
# 星星 [x, y, 速度, 大小, 亮度]


def faded(surf, alpha):
    if alpha >= 255:
        return surf
    out = surf.copy()
    out.fill((255, 255, 255, max(0, int(alpha))), special_flags=pygame.BLEND_RGBA_MULT)
    return out


class Starfield:
    def __init__(self, rng):
        self.stars = []
        for layer in STAR_LAYERS:
            count = layer[0]
            speed = layer[1]
            size = layer[2]
            alpha = layer[3]
            for i in range(count):
                x = rng.uniform(0, R.WIDTH)
                y = rng.uniform(0, R.HEIGHT)
                star_speed = speed * rng.uniform(0.8, 1.2)
                self.stars.append([x, y, star_speed, size, alpha])
        self.rng = rng
        self.scroll = 0.0

    def update(self, boost=1.0):
        self.scroll = (self.scroll + 0.6 * boost) % 256
        for s in self.stars:
            s[1] += s[2] * boost
            if s[1] > R.HEIGHT:
                s[0] = self.rng.uniform(0, R.WIDTH)
                s[1] = -2

    def draw(self, surf, tile):
        h = tile.get_height()
        y = int(self.scroll) - h
        while y < R.HEIGHT:
            x = 0
            while x < R.WIDTH:
                surf.blit(tile, (x, y))
                x += tile.get_width()
            y += h
        for s in self.stars:
            x = s[0]
            y = s[1]
            size = s[3]
            alpha = s[4]
            c = (alpha, alpha, min(255, alpha + 40))
            if size == 1:
                surf.set_at((int(x), int(y)), c)
            else:
                pygame.draw.rect(surf, c, (int(x), int(y), size, size + 1))


class Effects:
    def __init__(self):
        self.rng = random.Random()
        self.particles = []
        self.rings = []
        self.popups = []
        self.shake = 0.0
        self.flash = 0
        self.starfield = Starfield(self.rng)

    def clear(self):
        self.particles = []
        self.rings = []
        self.popups = []
        self.shake = 0.0
        self.flash = 0

    def sparks(self, x, y, color, count=8, speed=4.0, life=18, size=3):
        r = self.rng
        for i in range(count):
            if len(self.particles) >= MAX_PARTICLES:
                return
            a = r.uniform(0, 2 * math.pi)
            s = r.uniform(0.3, 1.0) * speed
            n = r.randint(int(life * 0.6), life)
            self.particles.append([x, y, math.cos(a) * s, math.sin(a) * s, n, n,
                                   size, color])

    def ring(self, x, y, color, speed=4.0, life=18, width=3):
        self.rings.append([x, y, 4.0, speed, life, life, color, width])

    def explosion(self, x, y, big=False):
        if big:
            scale = 2.2
        else:
            scale = 1.0
        self.ring(x, y, (255, 220, 160), 5.0 * scale, int(18 * scale), 3)
        self.sparks(x, y, (255, 200, 80), int(16 * scale), 5.0 * scale, int(28 * scale), 3)
        self.sparks(x, y, (255, 90, 40), int(10 * scale), 3.0 * scale, int(36 * scale), 4)
        self.sparks(x, y, (255, 255, 255), int(6 * scale), 7.0 * scale, 12, 2)
        if big:
            self.shake = max(self.shake, 9.0)
            self.flash = 10
        else:
            self.shake = max(self.shake, 2.5)

    def popup(self, surface, x, y):
        self.popups.append([surface, x, y, 50])

    def update(self):
        alive = []
        for p in self.particles:
            p[4] -= 1
            if p[4] > 0:
                p[2] *= SPARK_DRAG
                p[3] *= SPARK_DRAG
                p[0] += p[2]
                p[1] += p[3]
                alive.append(p)
        self.particles = alive
        rings = []
        for g in self.rings:
            g[4] -= 1
            if g[4] > 0:
                g[2] += g[3]
                rings.append(g)
        self.rings = rings
        popups = []
        for t in self.popups:
            t[2] -= 0.8
            t[3] -= 1
            if t[3] > 0:
                popups.append(t)
        self.popups = popups
        self.shake *= 0.85
        if self.shake < 0.3:
            self.shake = 0.0
        if self.flash:
            self.flash -= 1

    def draw(self, surf):
        for p in self.particles:
            x = p[0]
            y = p[1]
            life = p[4]
            max_life = p[5]
            size = p[6]
            color = p[7]
            k = life / float(max_life)
            s = max(1, int(size * (0.4 + 0.6 * k)))
            c = (int(color[0] * k + 40 * (1 - k)), int(color[1] * k), int(color[2] * k))
            pygame.draw.rect(surf, c, (int(x - s / 2), int(y - s / 2), s, s))
        for g in self.rings:
            x = g[0]
            y = g[1]
            radius = g[2]
            life = g[4]
            max_life = g[5]
            color = g[6]
            width = g[7]
            k = life / float(max_life)
            c = (int(color[0] * k), int(color[1] * k), int(color[2] * k))
            pygame.draw.circle(surf, c, (int(x), int(y)), int(radius), max(1, int(width * k)))
        for t in self.popups:
            img = faded(t[0], min(255, t[3] * 8))
            surf.blit(img, img.get_rect(center=(int(t[1]), int(t[2]))))

    def offset(self):
        if not self.shake:
            return (0, 0)
        s = self.shake
        dx = int(self.rng.uniform(-s, s))
        dy = int(self.rng.uniform(-s, s))
        return (dx, dy)
