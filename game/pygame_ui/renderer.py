import math

import pygame

from game.sim import rules as R
from game.sim.py.director import WARNING
from game.pygame_ui.effects import Effects, faded

BACKGROUNDS = ["dark_purple.png", "blue.png", "purple.png", "black.png"]
ENEMY_SPRITES = {
    "scout": "enemies/scout.png", "weaver": "enemies/weaver.png",
    "diver": "enemies/diver.png", "gunship": "enemies/gunship.png",
    "boss_warden": "enemies/boss_warden.png",
    "boss_fang": "enemies/boss_fang.png",
    "boss_dreadnought": "enemies/boss_warden.png",       # 沒圖，WARDEN 染色來用
    "meteor_big": "enemies/meteor_big.png",
    "meteor_medium": "enemies/meteor_medium.png", "meteor_small": "enemies/meteor_small.png",
}
ENEMY_RECOLOR = {"boss_dreadnought": (255, 120, 110)}
ENEMY_WIDTH_SCALE = 2.7        # 乘碰撞半徑 = sprite 寬
ITEM_SPRITES = ["items/power.png", "items/heal.png", "items/shield.png",
                "items/bomb.png", "items/score.png"]
ITEM_COLORS = [(255, 210, 60), (90, 255, 120), (110, 200, 255), (255, 90, 90),
               (255, 240, 150)]
ITEM_LABELS = ["POWER UP", "+1 HP", "SHIELD", "+1 BOMB", "+500"]
BULLET_COLORS = {"orb": (255, 70, 130), "big": (180, 90, 255)}
WHITE = (255, 255, 255)
YELLOW = (255, 230, 90)
PANEL_W = 280
SCREEN_W = R.WIDTH + PANEL_W


def place_rect(rect, anchor, pos):
    if anchor == "center":
        rect.center = pos
    elif anchor == "topleft":
        rect.topleft = pos
    elif anchor == "topright":
        rect.topright = pos
    else:
        rect.midtop = pos


class Renderer:
    def __init__(self, screen, assets):
        self.screen = screen
        self.assets = assets
        self.world_surf = pygame.Surface((R.WIDTH, R.HEIGHT)).convert()
        self.fx = Effects()
        self.bank = 0.0
        self.tick = 0
        self.banner = None              # (文字, 剩幾個 frame, 顏色)
        self.subtitle = None            # (phase 名稱, 剩幾個 frame)
        self.bomb_light = 0
        self.show_agent_view = False
        self.text_cache = {}

    def text_surface(self, text, size, color=WHITE):
        key = (text, size, color)
        if key in self.text_cache:
            return self.text_cache[key]
        if len(self.text_cache) > 400:
            self.text_cache = {}
        surf = self.assets.font(size).render(text, True, color)
        self.text_cache[key] = surf
        return surf

    def text(self, text, size, pos, color=WHITE, anchor="midtop"):
        shadow = self.text_surface(text, size, (0, 0, 0))
        surf = self.text_surface(text, size, color)
        rect = surf.get_rect()
        place_rect(rect, anchor, pos)
        self.screen.blit(shadow, rect.move(2, 2))
        self.screen.blit(surf, rect)

    def reset(self):
        self.fx.clear()
        self.bomb_light = 0
        self.subtitle = None
        self.banner = ("STAGE 1", 120, YELLOW)

    def handle_events(self, events):
        fx = self.fx
        for event in events:
            name = event[0]
            x = event[1]
            y = event[2]
            value = event[3]
            if name == "explode":
                is_boss = R.ENEMIES[value].get("boss", False)
                fx.explosion(x, y, is_boss)
                if value == "gunship" or value == "meteor_big":
                    fx.shake = max(fx.shake, 5.0)
            elif name == "hit":
                fx.sparks(x, y, (255, 255, 200), 3, 3.0, 10, 2)
            elif name == "hurt":
                fx.shake = max(fx.shake, 12.0)
                fx.sparks(x, y, (255, 80, 80), 20, 6.0, 30, 3)
                fx.ring(x, y, (255, 80, 80), 6.0, 20, 4)
            elif name == "shield":
                fx.ring(x, y, (120, 200, 255), 8.0, 22, 5)
            elif name == "bomb":
                fx.ring(x, y, (255, 255, 255), 14.0, 40, 8)
                fx.ring(x, y, (255, 120, 120), 10.0, 45, 4)
                fx.flash = 8
                fx.shake = max(fx.shake, 8.0)
                if value:
                    self.banner = ("AUTO BOMB", 50, (255, 120, 120))
                else:
                    self.banner = ("BOMB", 50, (255, 120, 120))
                    self.bomb_light = 30            # 自動炸彈不亮
            elif name == "cancel":
                fx.sparks(x, y, (255, 240, 150), 2, 1.5, 20, 2)
            elif name == "graze":
                fx.sparks(x, y, (200, 220, 255), 2, 2.0, 8, 2)
            elif name == "pickup":
                fx.sparks(x, y, ITEM_COLORS[value], 10, 3.0, 20, 2)
                fx.popup(self.text_surface(ITEM_LABELS[value], 12, ITEM_COLORS[value]), x, y - 16)
            elif name == "warning":
                self.banner = ("WARNING", R.BOSS_WARNING_FRAMES, (255, 60, 60))
            elif name == "boss":
                self.banner = (R.BOSS_NAMES[value], 100, (255, 120, 120))
            elif name == "phase":
                kind = value[0]
                phase = value[1]
                phase_name = R.PHASE_NAMES[kind][phase].upper()
                self.subtitle = ("PHASE %d  %s" % (phase + 1, phase_name), 150)
            elif name == "boss_down":
                self.banner = ("STAGE %d" % value, 150, YELLOW)
                self.subtitle = None
            elif name == "clear":
                self.banner = ("ALL CLEAR", 600, YELLOW)
                self.subtitle = None
            elif name == "rage":
                self.banner = ("RAGE MODE", 90, (255, 80, 80))

    def draw(self, world, overlay, hud):
        self.tick += 1
        surf = self.world_surf
        bg = self.assets.image("backgrounds/" + BACKGROUNDS[(world.stage - 1) % len(BACKGROUNDS)])
        if world.director.state == WARNING:
            boost = 3.0
        else:
            boost = 1.0
        self.fx.starfield.update(boost)
        self.fx.starfield.draw(surf, bg)

        self.draw_items(surf, world)
        self.draw_shots(surf, world)
        self.draw_enemies(surf, world)
        self.draw_player(surf, world.player)
        self.draw_bullets(surf, world)
        self.fx.update()
        self.fx.draw(surf)

        shake = self.fx.offset()
        dx = shake[0]
        dy = shake[1]
        play = pygame.Rect(0, 0, R.WIDTH, R.HEIGHT)
        self.screen.set_clip(play)                   # 不然震動會畫到旁邊的面板
        if dx or dy:
            self.screen.fill((0, 0, 0), play)
        self.screen.blit(surf, (dx, dy))
        if self.fx.flash:
            veil = pygame.Surface((R.WIDTH, R.HEIGHT))
            veil.fill(WHITE)
            veil.set_alpha(int(18 * self.fx.flash))
            self.screen.blit(veil, (0, 0))
        if self.show_agent_view and overlay is not None:
            self.draw_agent_view(world, overlay)
        self.draw_playfield_hud(world)
        self.screen.set_clip(None)
        self.draw_panel(world, hud)

    def draw_player(self, surf, p):
        self.bank += (p.move_x * -14 - self.bank) * 0.25
        angle = int(round(self.bank / 2.0)) * 2
        blink = False
        if p.invuln and (p.invuln // 4) % 2:
            blink = True
        flicker = 10 + (self.tick % 4) * 3
        cx = int(p.x)
        cy = int(p.y + R.PLAYER_HALF_H - 4)
        pygame.draw.polygon(surf, (255, 150, 40), [(cx - 6, cy), (cx + 6, cy), (cx, cy + flicker)])
        pygame.draw.polygon(surf, (255, 240, 160), [(cx - 3, cy), (cx + 3, cy), (cx, cy + flicker // 2)])
        if not blink:
            ship = self.assets.sprite("player/ship.png", int(R.PLAYER_HALF_W * 2), angle)
            surf.blit(ship, ship.get_rect(center=(int(p.x), int(p.y))))
        if p.shield:
            w = 74 + int(4 * math.sin(self.tick * 0.2))
            shield = faded(self.assets.sprite("effects/shield.png", w), 170)
            surf.blit(shield, shield.get_rect(center=(int(p.x), int(p.y) - 4)))
        pygame.draw.circle(surf, (255, 60, 60), (int(p.x), int(p.y)), int(R.PLAYER_RADIUS) + 2)
        pygame.draw.circle(surf, WHITE, (int(p.x), int(p.y)), int(R.PLAYER_RADIUS))

    def draw_enemies(self, surf, world):
        for e in world.enemies:
            width = int(e.radius * ENEMY_WIDTH_SCALE)
            angle = 0
            if e.kind.startswith("meteor"):
                angle = int((e.age * 3 + e.home_x) % 360) // 6 * 6
            tint = None
            if e.flash:
                tint = (110, 110, 110)
            recolor = None
            if e.kind in ENEMY_RECOLOR:
                recolor = ENEMY_RECOLOR[e.kind]
            img = self.assets.sprite(ENEMY_SPRITES[e.kind], width, angle, tint, recolor)
            x = e.x
            y = e.y
            if e.kind == "diver" and e.state == 1:
                x += self.fx.rng.uniform(-2, 2)        # diver 衝刺前會抖
            surf.blit(img, img.get_rect(center=(int(x), int(y))))

    def draw_bullets(self, surf, world):
        for b in world.bullets:
            if b.kind == "laser":
                angle = int(round(-math.degrees(math.atan2(b.vy, b.vx)) - 90) / 10) * 10
                img = self.assets.sprite("projectiles/enemy_laser.png", 9, angle % 360)
            else:
                img = self.assets.glow(int(b.r), BULLET_COLORS[b.kind])
            surf.blit(img, img.get_rect(center=(int(b.x), int(b.y))))

    def draw_shots(self, surf, world):
        if world.player.power >= R.PLAYER_MAX_POWER:
            name = "projectiles/player_laser_max.png"
        else:
            name = "projectiles/player_laser.png"
        for s in world.shots:
            angle = int(round(-math.degrees(math.atan2(s.vx, -s.vy)) / 5.0)) * 5
            img = self.assets.sprite(name, 8, angle)
            surf.blit(img, img.get_rect(center=(int(s.x), int(s.y))))

    def draw_items(self, surf, world):
        for it in world.items:
            bob = 3 * math.sin((it.age + it.x) * 0.12)
            pygame.draw.circle(surf, ITEM_COLORS[it.kind], (int(it.x), int(it.y + bob)),
                               int(R.ITEM_RADIUS + 3 + 2 * math.sin(self.tick * 0.2)), 1)
            img = self.assets.sprite(ITEM_SPRITES[it.kind], 24)
            surf.blit(img, img.get_rect(center=(int(it.x), int(it.y + bob))))

    def draw_agent_view(self, world, overlay):
        """overlay = (observation, action 機率, 選到的 action)"""
        from training.observation import ACTIONS, CELL, GRID, OFF_GRID
        obs = overlay[0]
        probs = overlay[1]
        action = overlay[2]
        p = world.player
        layer = pygame.Surface((R.WIDTH, R.HEIGHT), pygame.SRCALPHA)
        x0 = p.x - CELL * GRID / 2.0
        y0 = p.y - CELL * GRID / 2.0
        for gy in range(GRID):
            for gx in range(GRID):
                v = obs[OFF_GRID + gy * GRID + gx]
                rect = (int(x0 + gx * CELL), int(y0 + gy * CELL), int(CELL) - 1, int(CELL) - 1)
                if v > 0:
                    pygame.draw.rect(layer, (255, 40, 40, int(40 + 120 * v)), rect)
                else:
                    pygame.draw.rect(layer, (80, 200, 255, 40), rect, 1)
        self.screen.blit(layer, (0, 0))
        dx = ACTIONS[action][0]
        dy = ACTIONS[action][1]
        end = (int(p.x + dx * 40), int(p.y + dy * 40))
        pygame.draw.line(self.screen, (80, 255, 120), (int(p.x), int(p.y)), end, 3)
        self.text("%d%%" % round(100 * max(probs)), 12, (int(p.x), int(p.y) + 40), (80, 255, 120))

    def draw_playfield_hud(self, world):
        scr = self.screen
        bosses = []
        for e in world.enemies:
            if e.is_boss and e.alive and e.state > 0:
                bosses.append(e)
        shown = min(len(bosses), 2)
        for i in range(shown):
            boss = bosses[i]
            self.draw_boss_bar(boss, 22 + i * 20)
            mx = int(min(max(boss.x, 14), R.WIDTH - 14))
            pygame.draw.polygon(scr, (255, 70, 90), [(mx - 7, R.HEIGHT), (mx + 7, R.HEIGHT),
                                                    (mx, R.HEIGHT - 9)])
            self.text("ENEMY", 9, (mx, R.HEIGHT - 22), (255, 120, 130), "midtop")
        if self.subtitle:
            text = self.subtitle[0]
            left = self.subtitle[1]
            y = 26 + 20 * shown
            self.text(text, 13, (R.WIDTH - 10, y), (255, 200, 120), "topright")
            if left > 1:
                self.subtitle = (text, left - 1)
            else:
                self.subtitle = None
        if self.banner:
            text = self.banner[0]
            left = self.banner[1]
            color = self.banner[2]
            warning = text == "WARNING"
            y = R.HEIGHT // 3
            if not warning or (left // 12) % 2 == 0:
                if warning:
                    band_color = (120, 0, 0)
                else:
                    band_color = (0, 0, 0)
                band = self.assets.band(R.WIDTH, 64, band_color, 150)
                scr.blit(band, (0, y - 32))
                pygame.draw.line(scr, color, (0, y - 32), (R.WIDTH, y - 32), 2)
                pygame.draw.line(scr, color, (0, y + 31), (R.WIDTH, y + 31), 2)
                self.text(text, 30, (R.WIDTH // 2, y), color, "center")
            if left > 1:
                self.banner = (text, left - 1, color)
            else:
                self.banner = None

    def draw_boss_bar(self, boss, y):
        scr = self.screen
        x = 10
        w = R.WIDTH - 60
        self.text(R.BOSS_NAMES[boss.kind], 10, (x, y - 13), (255, 150, 150), "topleft")
        if boss.rage:
            self.text("RAGE", 10, (x + w, y - 13), (255, 80, 80), "topright")
        pygame.draw.rect(scr, (60, 20, 30), (x, y, w, 6))
        pygame.draw.rect(scr, (255, 70, 90), (x, y, int(w * max(boss.hp, 0) / boss.max_hp), 6))
        pygame.draw.rect(scr, WHITE, (x, y, w, 6), 1)
        for t in R.PHASE_THRESHOLDS:
            pygame.draw.line(scr, WHITE, (x + int(w * t), y - 2), (x + int(w * t), y + 7))
        if boss.phase_index < 2:                           # 最後一個 phase 沒時限
            left = max(0, R.BOSS_PHASE_TIME - boss.phase_timer) // R.FPS
            self.text("%02d" % left, 14, (R.WIDTH - 8, y - 6), (255, 230, 150), "topright")

    def panel_row(self, y, label, value=None, color=WHITE):
        lx = R.WIDTH + 22
        rx = R.WIDTH + PANEL_W - 22
        self.text(label, 13, (lx, y), (170, 190, 255), "topleft")
        if value is not None:
            self.text(value, 15, (rx, y - 1), color, "topright")

    def draw_panel(self, world, hud):
        scr = self.screen
        x0 = R.WIDTH
        lx = x0 + 22
        scr.blit(self.assets.panel(PANEL_W, R.HEIGHT), (x0, 0))
        self.text("VERTICAL", 22, (x0 + PANEL_W // 2, 24), YELLOW)
        self.text("SHMUP", 22, (x0 + PANEL_W // 2, 50), YELLOW)

        p = world.player
        hiscore = hud["hiscore"]
        self.panel_row(110, "HI-SCORE", "%09d" % max(hiscore, world.score), (255, 240, 150))
        self.panel_row(140, "SCORE", "%09d" % world.score)
        self.panel_row(190, "PLAYER")
        life = self.assets.sprite("ui/life.png", 20)
        no_life = faded(life, 60)
        for i in range(R.PLAYER_MAX_HP):
            if i < p.hp:
                scr.blit(life, (lx + 92 + i * 24, 190))
            else:
                scr.blit(no_life, (lx + 92 + i * 24, 190))
        self.panel_row(220, "BOMB")
        bomb = self.assets.sprite("items/bomb.png", 18)
        no_bomb = faded(bomb, 60)
        for i in range(R.PLAYER_MAX_BOMBS):
            if i < p.bombs:
                scr.blit(bomb, (lx + 92 + i * 24, 219))
            else:
                scr.blit(no_bomb, (lx + 92 + i * 24, 219))
        if p.power >= R.PLAYER_MAX_POWER:
            self.panel_row(250, "POWER", "MAX", (255, 210, 60))
        else:
            self.panel_row(250, "POWER")
        for i in range(R.PLAYER_MAX_POWER):
            if i < p.power:
                color = (255, 210, 60)
            else:
                color = (60, 60, 80)
            pygame.draw.rect(scr, color, (lx + 92 + i * 22, 255, 18, 8))
        self.panel_row(280, "GRAZE", str(world.graze))
        self.panel_row(310, "STAGE", str(world.stage))
        if p.shield:
            self.text("SHIELD ON", 12, (lx, 340), (120, 200, 255), "topleft")

        if hud["autopilot"]:
            action = hud["action"]
            self.text("AUTOPILOT", 15, (x0 + PANEL_W // 2, 400), (80, 255, 120))
            self.draw_joystick(x0 + PANEL_W // 2, 470, action)
            self.draw_bomb_light(x0 + PANEL_W // 2, 522)
        self.text("PPO AUTOPILOT DEMO", 10, (x0 + PANEL_W // 2, R.HEIGHT - 30),
                  (110, 110, 140), "midtop")

    def draw_bomb_light(self, cx, y):
        rect = (cx - 43, y, 86, 24)
        if self.bomb_light > 0:
            self.bomb_light -= 1
            pygame.draw.rect(self.screen, (220, 60, 60), rect)
            pygame.draw.rect(self.screen, (255, 180, 180), rect, 2)
            color = WHITE
        else:
            pygame.draw.rect(self.screen, (40, 40, 50), rect)
            pygame.draw.rect(self.screen, (80, 80, 95), rect, 2)
            color = (120, 120, 140)
        self.text("BOMB", 12, (cx, y + 12), color, "center")

    def draw_joystick(self, cx, cy, action):
        scr = self.screen
        lit_x = None
        lit_y = None
        if action is not None:
            from training.observation import ACTIONS
            lit_x = ACTIONS[action][0]
            lit_y = ACTIONS[action][1]
        for gy in [-1, 0, 1]:
            for gx in [-1, 0, 1]:
                rect = (cx + gx * 30 - 13, cy + gy * 30 - 13, 26, 26)
                on = lit_x == gx and lit_y == gy
                if on:
                    pygame.draw.rect(scr, (60, 220, 85), rect)
                    pygame.draw.rect(scr, (180, 255, 190), rect, 2)
                else:
                    pygame.draw.rect(scr, (40, 40, 50), rect)
                    pygame.draw.rect(scr, (80, 80, 95), rect, 2)
