"""出怪。抽亂數的順序不能動"""
import math

from game.sim.py import exactmath as fm
from game.sim import rules as R
from game.sim.py.enemies import ENTRY_Y, Enemy

IDLE = 0
WARNING = 1
BOSS_FIGHT = 2


def _apply_stage(w, first):
    density = w.stage_factor(R.STAGE_BULLET_DENSITY)
    for i in range(first, len(w.enemies)):
        e = w.enemies[i]
        e.max_hp = w.stage_hp(e.max_hp)
        e.hp = e.max_hp
        e.fire_timer = int(math.floor(e.fire_timer / density))


class Director:
    def __init__(self):
        self.state = IDLE
        self.wave_timer = 90
        self.warn_timer = 0
        self.late_done = False

    def update(self, w):
        if self.state == IDLE:
            if w.stage_frame >= R.BOSS_TIME:
                self.state = WARNING
                self.warn_timer = R.BOSS_WARNING_FRAMES
                w.emit("warning", R.WIDTH / 2, R.HEIGHT / 2, w.stage)
                return
            self.wave_timer -= 1
            if self.wave_timer <= 0:
                self.spawn_wave(w)
                base = max(R.WAVE_INTERVAL_MIN, R.WAVE_INTERVAL_START
                           / (w.difficulty() * w.stage_factor(R.STAGE_ENEMY_COUNT)))
                self.wave_timer = int(math.floor(base * w.rng.uniform(0.8, 1.2)))
        elif self.state == WARNING:
            self.warn_timer -= 1
            if self.warn_timer <= 0:
                kind = R.BOSS_ORDER[min(w.stage, R.FINAL_STAGE) - 1]
                count = 1
                if kind in R.BOSS_COUNT:
                    count = R.BOSS_COUNT[kind]
                if count == 2:
                    w.enemies.append(self._spawn_boss(w, kind, R.WIDTH / 2 - R.TWIN_OFFSET))
                    w.enemies.append(self._spawn_boss(w, kind, R.WIDTH / 2 + R.TWIN_OFFSET))
                else:
                    w.enemies.append(self._spawn_boss(w, kind, R.WIDTH / 2))
                self.state = BOSS_FIGHT
                self.late_done = False
                self._spawn_adds(w, R.BOSS_ADDS[min(w.stage, R.FINAL_STAGE) - 1], 1)
        elif self.state == BOSS_FIGHT:
            # 用整數比，小數怕三個版本不一樣
            if not self.late_done:
                for e in w.enemies:
                    if e.alive and e.is_boss and e.hp * 100 <= e.max_hp * R.BOSS_LATE_ADD_PERCENT:
                        self.late_done = True
                        self._spawn_adds(w, R.BOSS_LATE_ADDS[min(w.stage, R.FINAL_STAGE) - 1], 2)
                        break

    def _spawn_boss(self, w, kind, x):
        hp = R.BOSS_HP[min(w.stage, R.FINAL_STAGE) - 1]
        e = Enemy(kind, x, -60.0, 0.0, 0.0, hp)
        e.home_x = x
        e.target_y = ENTRY_Y[kind]
        e.fire_timer = 40
        e.alt_timer = 70
        return e

    def _spawn_adds(self, w, kinds, gap):
        """gap=1 平均排開，gap=2 偏左，讓開 boss"""
        first = len(w.enemies)
        n = len(kinds)
        for i in range(n):
            kind = kinds[i]
            x = R.WIDTH * (i + 1) / (n + gap)
            if kind == "weaver":
                e = Enemy(kind, x, -30.0, 0.0, 1.6)
                e.amp = 70.0
                e.fire_timer = 70
            elif kind == "diver":
                e = Enemy(kind, x, -30.0, 0.0, 3.0)
                e.target_y = 150.0
            elif kind == "gunship":
                e = Enemy(kind, x, -40.0, 0.0, 1.5)
                e.target_y = 160.0
                e.fire_timer = 60
                e.alt_timer = 40
            elif kind == "scout":
                e = Enemy(kind, x, -30.0, 0.0, 2.2)
                e.fire_timer = 60
            else:
                e = Enemy(kind, x, -40.0, 0.0, 2.0)
            w.enemies.append(e)
        _apply_stage(w, first)

    def boss_defeated(self):
        self.state = IDLE
        self.wave_timer = 150

    def spawn_wave(self, w):
        allow_gunship = w.stage_frame > R.GUNSHIP_AFTER
        choices = []
        for pair in R.WAVES:
            if pair[0] != "gunship" or allow_gunship:
                choices.append(pair)
        first = len(w.enemies)
        name = w.rng.weighted(choices)
        if name == "scout_line":
            self._scout_line(w)
        elif name == "scout_vee":
            self._scout_vee(w)
        elif name == "weavers":
            self._weavers(w)
        elif name == "divers":
            self._divers(w)
        elif name == "meteors":
            self._meteors(w)
        elif name == "gunship":
            self._gunship(w)
        _apply_stage(w, first)

    def _scout_line(self, w):
        rng = w.rng
        n = 3 + rng.randint(0, 2)
        spacing = R.WIDTH / (n + 1)
        for i in range(n):
            e = Enemy("scout", spacing * (i + 1), -30.0 - 20 * i, 0.0, 2.2)
            e.fire_timer = rng.randint(30, 90)
            w.enemies.append(e)

    def _scout_vee(self, w):
        rng = w.rng
        cx = rng.uniform(140, R.WIDTH - 140)
        for i in range(-2, 3):
            e = Enemy("scout", cx + i * 45, -30.0 - abs(i) * 35, 0.0, 2.4)
            e.fire_timer = rng.randint(30, 90)
            w.enemies.append(e)

    def _weavers(self, w):
        rng = w.rng
        amp = rng.uniform(50, 90)
        for side in (-1, 1):
            e = Enemy("weaver", 0.0, -30.0, 0.0, 1.6)
            e.home_x = R.WIDTH / 2 + side * rng.uniform(70, 150)
            e.amp = amp
            if side < 0:
                e.phase = 0.0
            else:
                e.phase = math.pi
            e.x = e.home_x + amp * fm.sin(e.phase)
            e.fire_timer = rng.randint(40, 100)
            w.enemies.append(e)

    def _divers(self, w):
        rng = w.rng
        count = rng.randint(2, 3)
        for i in range(count):
            e = Enemy("diver", rng.uniform(60, R.WIDTH - 60), -30.0 - 40 * i, 0.0, 3.0)
            e.target_y = rng.uniform(70, 200)
            w.enemies.append(e)

    def _meteors(self, w):
        rng = w.rng
        count = rng.randint(2, 4)
        for i in range(count):
            if rng.chance(0.4):
                kind = "meteor_big"
            else:
                kind = "meteor_medium"
            x = rng.uniform(40, R.WIDTH - 40)
            y = -40 - rng.uniform(0, 80)
            vx = rng.uniform(-1.2, 1.2)
            vy = rng.uniform(1.5, 3.0)
            w.enemies.append(Enemy(kind, x, y, vx, vy))

    def _gunship(self, w):
        rng = w.rng
        e = Enemy("gunship", rng.uniform(100, R.WIDTH - 100), -40.0, 0.0, 1.5)
        e.target_y = rng.uniform(110, 210)
        e.fire_timer = 60
        e.alt_timer = 40
        w.enemies.append(e)
