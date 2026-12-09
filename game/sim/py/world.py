"""一局遊戲，step() 跑一個 frame
events 每筆是 (name, x, y, value)，音效、特效、reward 都讀這個
"""
import math

from game.sim import rules as R
from game.sim.py.director import Director
from game.sim.py.enemies import SPLITS, Enemy
from game.sim.py.entities import Item, Player
from game.sim.py.rng import Rng

_item_list = []
for _i in range(len(R.ITEM_WEIGHTS)):
    _item_list.append((_i, R.ITEM_WEIGHTS[_i]))
ITEM_CHOICES = tuple(_item_list)


def copy_list(things):
    result = []
    for t in things:
        result.append(t)
    return result


def only_alive(things):
    result = []
    for t in things:
        if t.alive:
            result.append(t)
    return result


class World:
    def __init__(self, seed=0):
        self.rng = Rng(seed)
        self.reset(seed)

    def reset(self, seed):
        self.rng.seed(seed)
        self.player = Player()
        self.enemies = []
        self.bullets = []
        self.shots = []
        self.items = []
        self.director = Director()
        self.events = []
        self.frame = 0
        self.stage = 1
        self.stage_frame = 0
        self.score = 0
        self.cancel_score = 0          # 消彈的分數，不算 reward
        self.graze = 0
        self.done = False
        self.cleared = False

    def difficulty(self):
        progress = min(self.stage_frame / R.BOSS_TIME, 1.0)
        return R.DIFFICULTY_SCALE * (1.0 + R.DIFFICULTY_IN_STAGE * progress)

    def stage_factor(self, table):
        return table[min(self.stage, len(table)) - 1]

    def fire_rate(self):
        return self.difficulty() * self.stage_factor(R.STAGE_BULLET_DENSITY)

    def stage_hp(self, base):
        """小數照機率進位，平均才會對"""
        hp = base * self.stage_factor(R.STAGE_ENEMY_HP)
        whole = int(math.floor(hp))
        # 整數不抽，別的版本也是
        if hp > whole and self.rng.random() < hp - whole:
            whole += 1
        return whole

    def bullet_speed(self):
        return 0.85 + 0.15 * self.difficulty()

    def emit(self, name, x, y, value=None):
        self.events.append((name, x, y, value))

    def step(self, dx=0, dy=0, bomb=False):
        if self.done:
            return 0
        self.events = []
        self.frame += 1
        self.stage_frame += 1
        p = self.player

        p.move(dx, dy)
        if bomb and p.bombs > 0:
            self._bomb(False)
        if p.invuln > 0:
            p.invuln -= 1
        if p.power > 1:
            p.power_timer += 1
            if p.power_timer >= R.POWER_DECAY_FRAMES:
                p.power -= 1
                p.power_timer = 0
                self.emit("power_down", p.x, p.y, p.power)
        else:
            p.power_timer = 0
        p.fire_cooldown -= 1
        if p.fire_cooldown <= 0:
            new_shots = p.shots()
            for s in new_shots:
                self.shots.append(s)
            p.fire_cooldown = R.FIRE_INTERVAL
            self.emit("shoot", p.x, p.y, p.power)

        self.director.update(self)
        for e in copy_list(self.enemies):        # 複製一份，這輪新加的先不跑
            if e.alive:
                e.update(self)
        for s in self.shots:
            s.update()
        for b in self.bullets:
            b.update()
        for it in self.items:
            it.update(p)

        self._shots_vs_enemies()
        lost = self._player_collisions()
        self._pickups()

        self.enemies = only_alive(self.enemies)
        self.bullets = only_alive(self.bullets)
        self.shots = only_alive(self.shots)
        self.items = only_alive(self.items)
        if p.hp <= 0:
            self.done = True
            self.emit("gameover", p.x, p.y, self.score)
        return lost

    def _shots_vs_enemies(self):
        for s in self.shots:
            if not s.alive:
                continue
            # 不要複製，後面的 shot 要打得到剛裂開的隕石
            for e in self.enemies:
                if not e.alive or not e.damageable():
                    continue
                dx = e.x - s.x
                dy = e.y - s.y
                rr = e.radius + R.SHOT_RADIUS
                if dx * dx + dy * dy < rr * rr:
                    s.alive = False
                    self.damage_enemy(e, R.SHOT_DAMAGE)
                    break

    def damage_enemy(self, e, amount):
        e.hp -= amount
        e.flash = 3
        if e.hp > 0:
            self.emit("hit", e.x, e.y, e.kind)
            return
        e.alive = False
        self.score += e.score
        self.emit("explode", e.x, e.y, e.kind)
        rng = self.rng
        if e.is_boss:
            for i in range(R.BOSS_ITEM_DROPS):
                x = e.x + rng.uniform(-60, 60)
                y = e.y + rng.uniform(-30, 30)
                self.items.append(Item(x, y, rng.weighted(ITEM_CHOICES)))
            self._cancel_bullets()
            if self._last_stage_boss(e):
                if self.stage >= R.FINAL_STAGE:
                    self._all_clear(e)
                else:
                    self._next_stage()
                    self.emit("boss_down", e.x, e.y, self.stage)
            return
        if e.drop > 0 and rng.chance(e.drop):
            self.items.append(Item(e.x, e.y, rng.weighted(ITEM_CHOICES)))
        if e.kind in SPLITS:
            child = SPLITS[e.kind]
            for side in (-1, 1):
                hp = self.stage_hp(R.ENEMIES[child]["hp"])
                self.enemies.append(Enemy(child, e.x + side * 10, e.y,
                                          side * 1.2 + e.vx * 0.5, e.vy, hp))

    def boss_phase_change(self, e, phase, timed_out):
        e.phase_index = phase
        e.phase_timer = 0
        e.fire_timer = 40
        e.alt_timer = 70
        self._cancel_bullets()
        if not timed_out:
            self.score += R.PHASE_BONUS
        self.emit("phase", e.x, e.y, (e.kind, phase))

    def _last_stage_boss(self, gone):
        """另一台還活著就 rage"""
        others = []
        for o in self.enemies:
            if o is not gone and o.alive and o.is_boss:
                others.append(o)
        for o in others:
            if not o.rage:
                o.rage = True
                self.emit("rage", o.x, o.y, o.kind)
        return len(others) == 0

    def _all_clear(self, e):
        self.cleared = True
        self.score += R.CLEAR_BONUS + R.CLEAR_BONUS_PER_HP * self.player.hp
        self.done = True
        self.emit("clear", e.x, e.y, True)

    def _next_stage(self):
        self.stage += 1
        self.stage_frame = 0
        self.director.boss_defeated()

    def _player_collisions(self):
        p = self.player
        lost = 0
        for b in self.bullets:
            if not b.alive:
                continue
            dx = b.x - p.x
            dy = b.y - p.y
            d2 = dx * dx + dy * dy
            rr = R.PLAYER_RADIUS + b.r
            if d2 < rr * rr:
                if p.invuln == 0:
                    b.alive = False
                    lost += self._hit_player()
            elif not b.grazed:
                gr = R.PLAYER_GRAZE_RADIUS + b.r
                if d2 < gr * gr:
                    b.grazed = True
                    self.graze += 1
                    self.score += R.GRAZE_SCORE
                    self.emit("graze", b.x, b.y)
        # 這裡也不複製，碎片也要檢查
        for e in self.enemies:
            if not e.alive:
                continue
            dx = e.x - p.x
            dy = e.y - p.y
            rr = R.PLAYER_RADIUS + e.radius * R.ENEMY_CONTACT_SCALE
            if dx * dx + dy * dy < rr * rr and p.invuln == 0:
                if not e.is_boss:
                    self.damage_enemy(e, R.CONTACT_DAMAGE_TO_ENEMY)
                lost += self._hit_player()
        return lost

    def _hit_player(self):
        p = self.player
        if p.shield:
            p.shield = False
            p.invuln = R.SHIELD_INVULN_FRAMES
            self._cancel_bullets(90.0)
            self.emit("shield", p.x, p.y)
            return 0
        if R.AUTO_BOMB and p.bombs > 0:
            self._bomb(True)
            return 0
        p.hp -= 1
        p.power = max(1, p.power - 1)
        p.power_timer = 0
        p.invuln = R.INVULN_FRAMES
        self.emit("hurt", p.x, p.y, p.hp)
        return 1

    def _bomb(self, auto):
        p = self.player
        p.bombs -= 1
        p.invuln = max(p.invuln, R.BOMB_INVULN_FRAMES)
        self.emit("bomb", p.x, p.y, auto)
        self._cancel_bullets()
        for e in copy_list(self.enemies):        # 炸出來的碎片不炸
            if e.alive and e.damageable():
                self.damage_enemy(e, R.BOMB_DAMAGE)

    def _cancel_bullets(self, radius=None):
        p = self.player
        for b in self.bullets:
            if not b.alive:
                continue
            if radius is not None:
                dx = b.x - p.x
                dy = b.y - p.y
                if dx * dx + dy * dy > radius * radius:
                    continue
            b.alive = False
            self.score += R.BULLET_CANCEL_SCORE
            self.cancel_score += R.BULLET_CANCEL_SCORE
            self.emit("cancel", b.x, b.y)

    def _pickups(self):
        p = self.player
        rr = R.ITEM_PICKUP_RADIUS * R.ITEM_PICKUP_RADIUS
        for it in self.items:
            if not it.alive:
                continue
            dx = it.x - p.x
            dy = it.y - p.y
            if dx * dx + dy * dy >= rr:
                continue
            it.alive = False
            k = it.kind
            if k == R.ITEM_POWER:
                p.power_timer = 0
                if p.power < R.PLAYER_MAX_POWER:
                    p.power += 1
                else:
                    self.score += 200
            elif k == R.ITEM_HEAL:
                p.hp = min(p.hp + 1, R.PLAYER_MAX_HP)
            elif k == R.ITEM_SHIELD:
                p.shield = True
            elif k == R.ITEM_BOMB:
                p.bombs = min(p.bombs + 1, R.PLAYER_MAX_BOMBS)
            else:
                self.score += R.ITEM_SCORE_VALUE
            self.emit("pickup", it.x, it.y, k)
