"""敵人和 boss 怎麼動、怎麼射"""
import math

from game.sim.py import exactmath as fm
from game.sim import rules as R
from game.sim.py.entities import Bullet

# build.py 會讀 HALF_PI、TAU、ENTRY_Y、SPLITS，不要改名
HALF_PI = math.pi / 2
TAU = 2 * math.pi


def aim_angle(x, y, target):
    return fm.atan2(target.y - y, target.x - x)


def single(out, x, y, angle, speed, kind="orb"):
    out.append(Bullet(x, y, fm.cos(angle) * speed, fm.sin(angle) * speed, kind))


def fan(out, x, y, angle, speed, count, spread, kind="orb"):
    """spread 是弧度"""
    start = angle - spread / 2
    step = spread / (count - 1)
    for i in range(count):
        single(out, x, y, start + step * i, speed, kind)


def ring(out, x, y, count, speed, offset=0.0, kind="orb"):
    step = TAU / count
    for i in range(count):
        single(out, x, y, offset + step * i, speed, kind)


class Enemy:
    def __init__(self, kind, x, y, vx=0.0, vy=0.0, hp=None):
        spec = R.ENEMIES[kind]
        self.kind = kind
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        if hp is None:
            hp = spec["hp"]
        self.hp = hp
        self.max_hp = hp
        self.radius = spec["radius"]
        self.score = spec["score"]
        self.drop = spec["drop"]
        self.age = 0
        self.alive = True
        self.state = 0
        self.timer = 0
        self.fire_timer = 60
        self.alt_timer = 60
        self.home_x = x
        self.amp = 0.0
        self.phase = 0.0
        self.target_y = 0.0
        self.flash = 0
        self.is_boss = False
        if "boss" in spec:
            self.is_boss = spec["boss"]
        self.phase_index = 0
        self.phase_timer = 0
        self.rage = False           # 另一台 TWIN FANG 死了

    def damageable(self):
        """進畫面一點才打得到"""
        return self.y > 10

    def update(self, world):
        self.age += 1
        if self.flash > 0:
            self.flash -= 1
        k = self.kind
        if k == "scout":
            _scout(self, world)
        elif k == "weaver":
            _weaver(self, world)
        elif k == "diver":
            _diver(self, world)
        elif k == "gunship":
            _gunship(self, world)
        elif k == "meteor_big" or k == "meteor_medium" or k == "meteor_small":
            _meteor(self)
        elif k == "boss_warden":
            _warden(self, world)
        elif k == "boss_fang":
            _fang(self, world)
        elif k == "boss_dreadnought":
            _dreadnought(self, world)


def interval(base, difficulty):
    return max(4, int(math.floor(base / difficulty)))


def boss_fire_rate(w):
    return R.BOSS_FIRE_RATE[min(w.stage, len(R.BOSS_FIRE_RATE)) - 1]


def _offscreen(e):
    margin = 60.0
    if e.y > R.HEIGHT + margin or e.y < -margin - 40:
        return True
    if e.x < -margin or e.x > R.WIDTH + margin:
        return True
    return False


def _scout(e, w):
    e.x += e.vx
    e.y += e.vy
    if e.y > 0:
        e.fire_timer -= 1
        if e.fire_timer <= 0:
            a = aim_angle(e.x, e.y, w.player)
            single(w.bullets, e.x, e.y, a, 3.0 * w.bullet_speed())
            e.fire_timer = interval(90, w.fire_rate())
    if e.y > R.HEIGHT + 40:
        e.alive = False


def _weaver(e, w):
    new_x = e.home_x + e.amp * fm.sin(e.age * 0.03 + e.phase)
    e.vx = new_x - e.x
    e.x = new_x
    e.y += e.vy
    if e.y > 0:
        e.fire_timer -= 1
        if e.fire_timer <= 0:
            fan(w.bullets, e.x, e.y, HALF_PI, 2.6 * w.bullet_speed(), 3, 0.5)
            e.fire_timer = interval(110, w.fire_rate())
    if e.y > R.HEIGHT + 40:
        e.alive = False


def _diver(e, w):
    if e.state == 0:
        e.y += e.vy
        if e.y >= e.target_y:
            e.state = 1
            e.timer = 35
            e.vy = 0.0
    elif e.state == 1:                    # 瞄準
        e.timer -= 1
        if e.timer <= 0:
            a = aim_angle(e.x, e.y, w.player)
            speed = 7.5 * w.bullet_speed()
            e.vx = fm.cos(a) * speed
            e.vy = fm.sin(a) * speed
            e.state = 2
    else:                                 # 衝
        e.x += e.vx
        e.y += e.vy
        if _offscreen(e):
            e.alive = False


def _gunship(e, w):
    if e.state == 0:
        e.y += e.vy
        if e.y >= e.target_y:
            e.state = 1
            e.timer = 300
            e.vy = 0.0
    elif e.state == 1:
        e.vx = fm.sin(e.age * 0.02) * 0.8
        e.x += e.vx
        e.fire_timer -= 1
        if e.fire_timer <= 0:
            ring(w.bullets, e.x, e.y, 10, 2.2 * w.bullet_speed(), e.age * 0.05)
            e.fire_timer = interval(80, w.fire_rate())
        e.alt_timer -= 1
        if e.alt_timer <= 0:
            a = aim_angle(e.x, e.y, w.player)
            single(w.bullets, e.x, e.y, a, 5.5 * w.bullet_speed(), "laser")
            e.alt_timer = interval(55, w.fire_rate())
        e.timer -= 1
        if e.timer <= 0:
            e.state = 2
            e.vx = 0.0
            e.vy = -1.2
    else:
        e.y += e.vy
        if e.y < -60:
            e.alive = False


def _meteor(e):
    e.x += e.vx
    e.y += e.vy
    if _offscreen(e):
        e.alive = False


ENTRY_Y = {"boss_warden": 130.0, "boss_fang": 120.0, "boss_dreadnought": 130.0}


def _sway(e, center, amp, speed):
    """vx 也要更新，observation 會用到"""
    e.phase += speed
    new_x = center + amp * fm.sin(e.phase)
    e.vx = new_x - e.x
    e.x = new_x


def _boss_phases(e, w):
    """還在進場就回傳 False"""
    if e.state == 0:
        e.y += 1.5
        if e.y >= e.target_y:
            e.state = 1
            w.emit("boss", e.x, e.y, e.kind)
            w.emit("phase", e.x, e.y, (e.kind, 0))
        return False
    e.phase_timer += 1
    frac = e.hp / e.max_hp
    if frac > R.PHASE_THRESHOLDS[0]:
        phase = 0
    elif frac > R.PHASE_THRESHOLDS[1]:
        phase = 1
    else:
        phase = 2
    if phase != e.phase_index:
        w.boss_phase_change(e, phase, False)
    elif e.phase_index < 2 and e.phase_timer >= R.BOSS_PHASE_TIME:
        e.hp = int(math.floor(e.max_hp * R.PHASE_THRESHOLDS[e.phase_index]))
        w.boss_phase_change(e, e.phase_index + 1, True)
    e.fire_timer -= 1
    e.alt_timer -= 1
    return True


def _warden(e, w):
    if not _boss_phases(e, w):
        return
    _sway(e, R.WIDTH / 2, 140, 0.012)
    bs = w.bullet_speed()
    d = boss_fire_rate(w)
    if e.phase_index == 0:
        if e.fire_timer <= 0:
            a = aim_angle(e.x, e.y, w.player)
            fan(w.bullets, e.x, e.y + 30, a, 3.4 * bs, 5, 0.6)
            e.fire_timer = interval(50, d)
        if e.alt_timer <= 0:
            ring(w.bullets, e.x, e.y, 20, 1.9 * bs, e.amp, "big")
            e.amp += 0.3
            e.alt_timer = interval(130, d)
    elif e.phase_index == 1:
        if e.fire_timer <= 0:
            single(w.bullets, e.x, e.y, e.amp, 2.5 * bs)
            single(w.bullets, e.x, e.y, e.amp + math.pi, 2.5 * bs)
            e.amp += 0.22
            e.fire_timer = 5
        if e.alt_timer <= 0:
            a = aim_angle(e.x, e.y, w.player)
            fan(w.bullets, e.x, e.y + 30, a, 6.0 * bs, 3, 0.25, "laser")
            e.alt_timer = interval(90, d)
    else:
        if e.fire_timer <= 0:
            ring(w.bullets, e.x, e.y, 24, 2.4 * bs, e.amp)
            e.amp += 0.13
            e.fire_timer = interval(30, d)
        if e.alt_timer <= 0:
            a = aim_angle(e.x, e.y, w.player)
            single(w.bullets, e.x, e.y + 30, a, 4.2 * bs)
            e.alt_timer = 10


def _fang(e, w):
    if not _boss_phases(e, w):
        return
    bs = w.bullet_speed() * R.FANG_BULLET_SCALE
    d = boss_fire_rate(w)
    if e.rage:
        d = d * R.RAGE_SPEEDUP
    if e.home_x < R.WIDTH / 2:
        side = -1.0
    else:
        side = 1.0
    if e.phase_index < 2:
        _sway(e, e.home_x, 80, 0.02)
    else:
        # 要夾住，不然玩家貼牆時 boss 會跟出畫面
        target = min(max(w.player.x + side * 60, R.FANG_RUSH_MARGIN), R.WIDTH - R.FANG_RUSH_MARGIN)
        e.vx = min(max(target - e.x, -3.0), 3.0)
        e.x += e.vx
    if e.phase_index == 0:
        if e.fire_timer <= 0:
            for gun in (-1, 1):
                gx = e.x + gun * 50
                gy = e.y + 20
                a = aim_angle(gx, gy, w.player)
                fan(w.bullets, gx, gy, a, 5.5 * bs, 3, 0.2, "laser")
            e.fire_timer = interval(30, d)
        if e.alt_timer <= 0:
            ring(w.bullets, e.x, e.y, 12, 2.0 * bs, e.amp)
            e.amp += 0.25
            e.alt_timer = interval(60, d)
    elif e.phase_index == 1:
        if e.fire_timer <= 0:
            for k in range(4):
                single(w.bullets, e.x, e.y, e.amp + k * HALF_PI, 2.6 * bs)
                single(w.bullets, e.x, e.y, -e.amp + k * HALF_PI + 0.4, 2.2 * bs)
            e.amp += 0.17
            e.fire_timer = interval(24, d)
    else:
        if e.fire_timer <= 0:
            ring(w.bullets, e.x, e.y, 18, 2.0 * bs, e.amp, "big")
            e.amp += 0.17
            e.fire_timer = interval(45, d)
        if e.alt_timer <= 0:
            a = aim_angle(e.x, e.y, w.player)
            single(w.bullets, e.x, e.y + 30, a, 4.4 * bs)
            e.alt_timer = R.FANG_RUSH_SHOT_INTERVAL


def _dreadnought(e, w):
    if not _boss_phases(e, w):
        return
    bs = w.bullet_speed()
    d = boss_fire_rate(w)
    if e.phase_index < 2:
        _sway(e, R.WIDTH / 2, 120, 0.015)
    else:
        _sway(e, R.WIDTH / 2, 160, 0.025)
    if e.phase_index == 0:
        if e.fire_timer <= 0:
            if e.amp != 0.0:                         # 借 amp 當開關，每輪錯開一點
                e.amp = 0.0
            else:
                e.amp = 1.0
            fan(w.bullets, e.x, e.y + 30, HALF_PI + e.amp * 0.12, 2.4 * bs, 11, 2.4)
            e.fire_timer = interval(40, d)
        if e.alt_timer <= 0:
            a = aim_angle(e.x, e.y, w.player)
            fan(w.bullets, e.x, e.y + 30, a, 5.5 * bs, 3, 0.3, "laser")
            e.alt_timer = interval(70, d)
    elif e.phase_index == 1:
        if e.fire_timer <= 0:
            ring(w.bullets, e.x, e.y, 16, 2.3 * bs, e.amp)
            ring(w.bullets, e.x, e.y, 16, 1.9 * bs, -e.amp)
            e.amp += 0.22
            e.fire_timer = interval(36, d)
    else:
        if e.fire_timer <= 0:
            ring(w.bullets, e.x, e.y, 16, 2.0 * bs, e.amp, "big")
            e.amp += 0.2
            e.fire_timer = interval(40, d)
        if e.alt_timer <= 0:
            a = aim_angle(e.x, e.y, w.player)
            fan(w.bullets, e.x, e.y + 30, a, 4.0 * bs, 5, 0.5)
            e.alt_timer = interval(28, d)


SPLITS = {"meteor_big": "meteor_medium", "meteor_medium": "meteor_small"}
