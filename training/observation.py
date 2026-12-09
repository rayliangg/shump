"""AI 看到的 411 個數字
agent.js 和 cpp/observation.cpp 也要一起改

    player        7   x, y, HP, 炸彈, power, shield, 無敵時間
    bullets     240   48 x (dx, dy, vx, vy, radius)
    enemies      64   8 x (dx, dy, vx, vy, radius, HP, is_boss, present)
    danger grid  81   玩家周圍 9x9
    items         8   2 x (dx, dy, kind, present)
    bosses       10   2 x (present, dx, dy, HP, rage)
    power timer   1   到 1 就掉一級火力
"""
import math

from game.sim import rules as R

ACTIONS = ((0, 0, 0), (-1, 0, 0), (1, 0, 0), (0, -1, 0), (0, 1, 0),
           (-1, -1, 0), (1, -1, 0), (-1, 1, 0), (1, 1, 0), (0, 0, 1))
N_ACTIONS = len(ACTIONS)

N_BULLETS = 48
N_ENEMIES = 8
N_ITEMS = 2
N_BOSSES = 2
GRID = 9
CELL = 28.0
LOOKAHEAD = ((0, 1.0), (6, 0.75), (12, 0.5), (18, 0.25))   # (幾個 frame 後, 權重)

POS_X = 240.0
POS_Y = 360.0
VEL = 6.0

OFF_BULLETS = 7
OFF_ENEMIES = OFF_BULLETS + N_BULLETS * 5
OFF_GRID = OFF_ENEMIES + N_ENEMIES * 8
OFF_ITEMS = OFF_GRID + GRID * GRID
OFF_BOSS = OFF_ITEMS + N_ITEMS * 4
OFF_POWER_TIMER = OFF_BOSS + N_BOSSES * 5
OBS_DIM = OFF_POWER_TIMER + 1


def nearest(things, px, py, k):
    """距離一樣就照原本順序"""
    scored = []
    for i in range(len(things)):
        t = things[i]
        if t.alive:
            dx = t.x - px
            dy = t.y - py
            scored.append((dx * dx + dy * dy, i))
    scored.sort()
    result = []
    for s in scored:
        if len(result) >= k:
            break
        result.append(things[s[1]])
    return result


def observe(world, out):
    o = out
    for i in range(OBS_DIM):
        o[i] = 0.0
    p = world.player
    px = p.x
    py = p.y

    o[0] = px / R.WIDTH * 2 - 1
    o[1] = py / R.HEIGHT * 2 - 1
    o[2] = p.hp / R.PLAYER_MAX_HP
    o[3] = p.bombs / R.PLAYER_MAX_BOMBS
    o[4] = (p.power - 1) / (R.PLAYER_MAX_POWER - 1)
    if p.shield:
        o[5] = 1.0
    else:
        o[5] = 0.0
    o[6] = p.invuln / R.INVULN_FRAMES

    j = OFF_BULLETS
    for b in nearest(world.bullets, px, py, N_BULLETS):
        o[j] = (b.x - px) / POS_X
        o[j + 1] = (b.y - py) / POS_Y
        o[j + 2] = b.vx / VEL
        o[j + 3] = b.vy / VEL
        o[j + 4] = b.r / 10.0
        j += 5

    j = OFF_ENEMIES
    for e in nearest(world.enemies, px, py, N_ENEMIES):
        o[j] = (e.x - px) / POS_X
        o[j + 1] = (e.y - py) / POS_Y
        o[j + 2] = e.vx / VEL
        o[j + 3] = e.vy / VEL
        o[j + 4] = e.radius / 50.0
        o[j + 5] = e.hp / e.max_hp
        if e.is_boss:
            o[j + 6] = 1.0
        else:
            o[j + 6] = 0.0
        o[j + 7] = 1.0
        j += 8

    danger_grid(world, px, py, o)

    j = OFF_ITEMS
    for it in nearest(world.items, px, py, N_ITEMS):
        o[j] = (it.x - px) / POS_X
        o[j + 1] = (it.y - py) / POS_Y
        o[j + 2] = it.kind / 4.0
        o[j + 3] = 1.0
        j += 4

    j = OFF_BOSS
    count = 0
    for e in world.enemies:
        if count >= N_BOSSES:
            break
        if e.is_boss and e.alive:
            o[j] = 1.0
            o[j + 1] = (e.x - px) / POS_X
            o[j + 2] = (e.y - py) / POS_Y
            o[j + 3] = e.hp / e.max_hp
            if e.rage:
                o[j + 4] = 1.0
            else:
                o[j + 4] = 0.0
            j += 5
            count += 1

    if p.power > 1:
        o[OFF_POWER_TIMER] = p.power_timer / R.POWER_DECAY_FRAMES
    return o


def mark(o, gx, gy, weight):
    if gx >= 0 and gx < GRID and gy >= 0 and gy < GRID:
        k = OFF_GRID + gy * GRID + gx
        if weight > o[k]:
            o[k] = weight


def danger_grid(world, px, py, o):
    half = GRID / 2.0
    for b in world.bullets:
        if not b.alive:
            continue
        for t, weight in LOOKAHEAD:
            gx = int(math.floor((b.x + b.vx * t - px) / CELL + half))
            gy = int(math.floor((b.y + b.vy * t - py) / CELL + half))
            mark(o, gx, gy, weight)
    for e in world.enemies:
        if not e.alive:
            continue
        r = e.radius * R.ENEMY_CONTACT_SCALE
        x0 = int(math.floor((e.x - r - px) / CELL + half))
        x1 = int(math.floor((e.x + r - px) / CELL + half))
        y0 = int(math.floor((e.y - r - py) / CELL + half))
        y1 = int(math.floor((e.y + r - py) / CELL + half))
        if x1 < 0 or y1 < 0 or x0 >= GRID or y0 >= GRID:
            continue
        for gy in range(max(y0, 0), min(y1, GRID - 1) + 1):
            for gx in range(max(x0, 0), min(x1, GRID - 1) + 1):
                mark(o, gx, gy, 1.0)
