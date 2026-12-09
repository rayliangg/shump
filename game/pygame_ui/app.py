import os
import sys

import numpy as np
import pygame

from game.paths import HIGHSCORE_FILE
from game.sim import World
from game.sim import rules as R
from game.pygame_ui.assets import Assets, Audio
from game.pygame_ui.renderer import SCREEN_W, Renderer, YELLOW

CONTROLS = [
    "ARROWS / WASD  move",
    "X  bomb",
    "TAB  autopilot on/off",
    "V  agent view (autopilot only)    M  mute",
    "P  pause    ESC  quit",
]
CREDITS = [
    "Art & sound: Kenney (CC0)",
    "Font: KenVector Future by Kenney (CC BY-SA 3.0)",
    "Music: Orbital Colossus by Matthew Pablo (CC BY 3.0)",
]
TITLE = "title"
PLAYING = "playing"
PAUSED = "paused"
GAME_OVER = "game_over"


def load_policy(path):
    if not os.path.exists(path):
        print("Model not found: %s. Run python -m training train first." % path, file=sys.stderr)
        return None
    from training.model import PPOPolicy, incompatible_reason   # 用到再 import
    try:
        reason = incompatible_reason(path)
    except ImportError:                                # 沒裝 SB3
        print("The autopilot needs Stable Baselines3: run source setup.sh in the project folder", file=sys.stderr)
        return None
    if reason:
        print("Cannot use the autopilot: " + reason, file=sys.stderr)
        return None
    return PPOPolicy(path)


def load_highscore():
    try:
        f = open(HIGHSCORE_FILE)
        text = f.read()
        f.close()
        return int(text.strip())
    except (OSError, ValueError):
        return 0


def save_highscore(score):
    try:
        f = open(HIGHSCORE_FILE, "w")
        f.write(str(score))
        f.close()
    except OSError:
        pass


class App:
    def __init__(self, autopilot, model_path, seed, speed):
        pygame.init()
        pygame.display.set_caption("Vertical Shmup")
        self.screen = pygame.display.set_mode((SCREEN_W, R.HEIGHT))
        self.clock = pygame.time.Clock()
        self.assets = Assets()
        self.audio = Audio(self.assets)
        self.renderer = Renderer(self.screen, self.assets)
        if seed is None:
            self.world = World(0)
        else:
            self.world = World(seed)
        self.seed = seed                    # None = 每局不同
        self.model_path = model_path
        self.policy = None
        if autopilot:
            self.policy = load_policy(self.model_path)
        self.autopilot = self.policy is not None
        self.speed = max(1, int(speed))
        if self.autopilot:
            self.scene = PLAYING
        else:
            self.scene = TITLE
        self.highscore = load_highscore()
        self.action = 0
        self.overlay = None
        self.over_timer = 0
        self.games = 0
        self.bomb_pressed = False

    def run(self):
        self.audio.play_music()
        if self.scene == PLAYING:
            self.new_game()
        running = True
        while running:
            self.clock.tick(R.FPS)
            running = self.handle_input()
            if self.scene == PLAYING:
                steps = 1
                if self.autopilot:
                    steps = self.speed                 # 只有 AI 玩才加速
                for i in range(steps):
                    self.update()
                    if self.scene != PLAYING:
                        break
            self.draw()
            pygame.display.flip()
        pygame.quit()

    def new_game(self):
        self.games += 1
        if self.seed is not None:
            seed = self.seed
        else:
            seed = pygame.time.get_ticks() + self.games
        self.world.reset(seed)
        self.renderer.reset()
        self.scene = PLAYING

    def toggle_autopilot(self):
        if self.policy is None:
            self.policy = load_policy(self.model_path)
        self.autopilot = self.policy is not None and not self.autopilot
        if not self.autopilot:
            self.renderer.show_agent_view = False

    def handle_input(self):
        """回傳 False 就結束遊戲"""
        bomb = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type != pygame.KEYDOWN:
                continue
            key = event.key
            start_key = key == pygame.K_RETURN or key == pygame.K_SPACE
            if key == pygame.K_ESCAPE:
                return False
            if key == pygame.K_m:
                self.audio.toggle()
            elif key == pygame.K_v:
                if self.autopilot:
                    self.renderer.show_agent_view = not self.renderer.show_agent_view
            elif key == pygame.K_TAB:
                self.toggle_autopilot()
            elif self.scene == TITLE and start_key:
                self.new_game()
            elif self.scene == TITLE and key == pygame.K_a:
                self.toggle_autopilot()
                if self.autopilot:
                    self.new_game()
            elif self.scene == GAME_OVER and start_key:
                self.new_game()
            elif (self.scene == PLAYING or self.scene == PAUSED) and key == pygame.K_p:
                if self.scene == PLAYING:
                    self.scene = PAUSED
                else:
                    self.scene = PLAYING
            elif self.scene == PLAYING and key == pygame.K_x:
                bomb = True
        self.bomb_pressed = bomb
        return True

    def update(self):
        w = self.world
        if self.autopilot:
            from training.environment import FRAME_SKIP
            from training.observation import ACTIONS
            first_frame = w.frame % FRAME_SKIP == 0
            if first_frame:
                probs = self.policy.action_probs(w)
                p64 = probs.astype(np.float64)
                p64 = p64 / p64.sum()                          # float32 加起來常常不是 1
                self.action = int(np.random.choice(len(p64), p=p64))
                if self.renderer.show_agent_view:
                    self.overlay = (self.policy.last_obs, probs, self.action)
            dx = ACTIONS[self.action][0]
            dy = ACTIONS[self.action][1]
            bomb = ACTIONS[self.action][2] == 1 and first_frame
        else:
            keys = pygame.key.get_pressed()
            dx = 0
            if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                dx = dx + 1
            if keys[pygame.K_LEFT] or keys[pygame.K_a]:
                dx = dx - 1
            dy = 0
            if keys[pygame.K_DOWN] or keys[pygame.K_s]:
                dy = dy + 1
            if keys[pygame.K_UP] or keys[pygame.K_w]:
                dy = dy - 1
            bomb = self.bomb_pressed
            self.bomb_pressed = False
        w.step(dx, dy, bomb)
        self.audio.handle(w.events)
        self.renderer.handle_events(w.events)
        if w.done:
            self.scene = GAME_OVER
            self.over_timer = 0
            if w.score > self.highscore:
                self.highscore = w.score
                save_highscore(self.highscore)

    def hud(self):
        action = None
        if self.autopilot:
            action = self.action
        return {"hiscore": self.highscore, "autopilot": self.autopilot, "action": action}

    def draw(self):
        r = self.renderer
        if self.scene == TITLE:
            r.fx.starfield.update()
            r.fx.starfield.draw(self.screen, self.assets.image("backgrounds/dark_purple.png"))
            r.text("VERTICAL", 44, (R.WIDTH // 2, 150), YELLOW, "center")
            r.text("SHMUP", 44, (R.WIDTH // 2, 200), YELLOW, "center")
            r.text("ENTER  play", 18, (R.WIDTH // 2, 300), (255, 255, 255), "center")
            r.text("A  watch the PPO autopilot", 18, (R.WIDTH // 2, 332), (255, 255, 255), "center")
            for i in range(len(CONTROLS)):
                r.text(CONTROLS[i], 12, (R.WIDTH // 2, 420 + i * 22), (180, 200, 255), "center")
            for i in range(len(CREDITS)):
                r.text(CREDITS[i], 10, (R.WIDTH // 2, R.HEIGHT - 70 + i * 18), (150, 150, 170), "center")
            r.draw_panel(self.world, self.hud())
            return
        r.draw(self.world, self.overlay, self.hud())
        if self.autopilot and self.speed > 1:
            r.text("x%d" % self.speed, 12, (R.WIDTH - 8, R.HEIGHT - 24), (255, 255, 255), "topright")
        if self.scene == PAUSED:
            r.text("PAUSED", 34, (R.WIDTH // 2, R.HEIGHT // 2), (255, 255, 255), "center")
        elif self.scene == GAME_OVER:
            self.over_timer += 1
            w = self.world
            if w.cleared:
                title = "ALL CLEAR!"
                title_color = YELLOW
            else:
                title = "GAME OVER"
                title_color = (255, 90, 90)
            r.text(title, 38, (R.WIDTH // 2, R.HEIGHT // 2 - 40), title_color, "center")
            r.text("SCORE %d" % w.score, 18, (R.WIDTH // 2, R.HEIGHT // 2 + 10),
                   (255, 255, 255), "center")
            r.text("HI %d" % self.highscore, 14, (R.WIDTH // 2, R.HEIGHT // 2 + 40),
                   (255, 240, 150), "center")
            r.text("ENTER  retry", 14, (R.WIDTH // 2, R.HEIGHT // 2 + 80), (255, 255, 255), "center")
            if self.autopilot and self.over_timer > 2 * R.FPS:
                self.new_game()                        # autopilot 等 2 秒重開
