import math

from game.sim import rules as R


class Player:
    def __init__(self):
        self.x = R.WIDTH / 2
        self.y = R.PLAYER_START_Y
        self.hp = R.PLAYER_MAX_HP
        self.bombs = R.PLAYER_START_BOMBS
        self.power = 1
        self.shield = False
        self.invuln = 0
        self.fire_cooldown = 0
        self.move_x = 0              # 只給 sprite 傾斜用
        self.power_timer = 0

    def move(self, dx, dy):
        speed = R.PLAYER_SPEED
        if dx != 0 and dy != 0:
            speed = speed * R.DIAGONAL
        self.x = min(max(self.x + dx * speed, R.PLAYER_HALF_W), R.WIDTH - R.PLAYER_HALF_W)
        self.y = min(max(self.y + dy * speed, R.PLAYER_HALF_H), R.HEIGHT - R.PLAYER_HALF_H)
        self.move_x = dx

    def shots(self):
        x = self.x
        y = self.y - R.PLAYER_HALF_H
        s = R.SHOT_SPEED
        p = self.power
        if p == 1:
            return [Shot(x, y, 0.0, -s)]
        if p == 2:
            return [Shot(x - 8, y, 0.0, -s), Shot(x + 8, y, 0.0, -s)]
        if p == 3:
            return [Shot(x, y, 0.0, -s), Shot(x - 6, y, -1.6, -s), Shot(x + 6, y, 1.6, -s)]
        return [Shot(x - 8, y, 0.0, -s), Shot(x + 8, y, 0.0, -s),
                Shot(x - 10, y, -2.6, -s), Shot(x + 10, y, 2.6, -s),
                Shot(x, y - 6, 0.0, -s)]


class Shot:
    def __init__(self, x, y, vx, vy):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.alive = True

    def update(self):
        self.x += self.vx
        self.y += self.vy
        if self.y < -20 or self.x < -20 or self.x > R.WIDTH + 20:
            self.alive = False


class Bullet:
    def __init__(self, x, y, vx, vy, kind="orb"):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.kind = kind
        self.r = R.BULLET_RADIUS[kind]
        self.grazed = False
        self.alive = True

    def update(self):
        self.x += self.vx
        self.y += self.vy
        m = R.BULLET_MARGIN
        if self.x < -m or self.x > R.WIDTH + m or self.y < -m or self.y > R.HEIGHT + m:
            self.alive = False


class Item:
    def __init__(self, x, y, kind):
        self.x = x
        self.y = y
        self.kind = kind
        self.vy = R.ITEM_POP_SPEED
        self.magnet = False
        self.alive = True
        self.age = 0

    def update(self, player):
        self.age += 1
        dx = player.x - self.x
        dy = player.y - self.y
        d2 = dx * dx + dy * dy
        if not self.magnet:
            if player.y < R.COLLECT_LINE_Y or d2 < R.ITEM_MAGNET_RADIUS * R.ITEM_MAGNET_RADIUS:
                self.magnet = True
        if self.magnet:
            d = math.sqrt(d2)
            if d > 1e-6:
                step = min(R.ITEM_MAGNET_SPEED, d)
                self.x += dx / d * step
                self.y += dy / d * step
        else:
            self.vy = min(self.vy + 0.08, R.ITEM_FALL_SPEED)
            self.y += self.vy
            if self.y > R.HEIGHT + 20:
                self.alive = False
