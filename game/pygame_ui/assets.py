import math
import os

import pygame

from game.paths import FONTS_DIR, IMAGES_DIR, SOUNDS_DIR


class Assets:
    def __init__(self):
        self.images = {}
        self.variants = {}
        self.fonts = {}
        self.sounds = {}

    def image(self, name):
        if name in self.images:
            return self.images[name]
        surf = pygame.image.load(os.path.join(IMAGES_DIR, name)).convert_alpha()
        self.images[name] = surf
        return surf

    def sprite(self, name, width=None, angle=0, tint=None, mult=None):
        """mult 乘色，tint 加亮"""
        key = (name, width, angle, tint, mult)
        if key in self.variants:
            return self.variants[key]
        surf = self.image(name)
        if width is not None and width != surf.get_width():
            h = max(1, int(round(surf.get_height() * width / float(surf.get_width()))))
            surf = pygame.transform.smoothscale(surf, (int(width), h))
        if mult is not None:
            surf = surf.copy()
            surf.fill((mult[0], mult[1], mult[2], 255), special_flags=pygame.BLEND_RGBA_MULT)
        if tint is not None:
            surf = surf.copy()
            surf.fill((tint[0], tint[1], tint[2], 0), special_flags=pygame.BLEND_RGBA_ADD)
        if angle:
            surf = pygame.transform.rotate(surf, angle)
        self.variants[key] = surf
        return surf

    def glow(self, radius, color):
        key = ("glow", radius, color)
        if key in self.variants:
            return self.variants[key]
        size = int(radius * 4)
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size / 2.0
        center = (int(c), int(c))
        for i in range(8, 0, -1):
            r = radius * (1 + i * 0.12)
            a = int(40 * (1 - i / 9.0))
            pygame.draw.circle(surf, (color[0], color[1], color[2], a), center, int(math.ceil(r)))
        pygame.draw.circle(surf, (color[0], color[1], color[2], 255), center, int(radius))
        pygame.draw.circle(surf, (255, 255, 255, 255), center, max(1, int(radius * 0.55)))
        self.variants[key] = surf
        return surf

    def band(self, width, height, color, alpha):
        key = ("band", width, height, color, alpha)
        if key in self.variants:
            return self.variants[key]
        surf = pygame.Surface((width, height))
        surf.fill(color)
        surf.set_alpha(alpha)
        self.variants[key] = surf
        return surf

    def panel(self, width, height):
        key = ("panel", width, height)
        if key in self.variants:
            return self.variants[key]
        surf = pygame.Surface((width, height)).convert()
        tile = self.image("backgrounds/black.png")
        for y in range(0, height, tile.get_height()):
            for x in range(0, width, tile.get_width()):
                surf.blit(tile, (x, y))
        shade = pygame.Surface((width, height))
        shade.fill((10, 10, 30))
        shade.set_alpha(120)
        surf.blit(shade, (0, 0))
        pygame.draw.rect(surf, (20, 20, 28), (0, 0, 8, height))
        pygame.draw.line(surf, (150, 150, 170), (8, 0), (8, height), 2)
        pygame.draw.rect(surf, (90, 90, 110), (14, 90, width - 26, 270), 1)
        pygame.draw.rect(surf, (90, 90, 110), (14, 380, width - 26, 230), 1)
        self.variants[key] = surf
        return surf

    def font(self, size):
        if size in self.fonts:
            return self.fonts[size]
        f = pygame.font.Font(os.path.join(FONTS_DIR, "kenvector_future.ttf"), size)
        self.fonts[size] = f
        return f

    def sound(self, name, volume=0.5):
        """沒有音效裝置就是 None"""
        if not pygame.mixer.get_init():
            return None
        if name in self.sounds:
            return self.sounds[name]
        snd = pygame.mixer.Sound(os.path.join(SOUNDS_DIR, "sfx", name + ".ogg"))
        snd.set_volume(volume)
        self.sounds[name] = snd
        return snd


# 事件 -> (音效檔, 音量)
EVENT_SOUNDS = {
    "explode": ("explosion", 0.35),
    "hurt": ("hurt", 0.6),
    "shield": ("shield_down", 0.6),
    "bomb": ("bomb", 0.7),
    "pickup": ("pickup", 0.35),
    "warning": ("warning", 0.7),
    "boss_down": ("stage_clear", 0.7),
    "gameover": ("game_over", 0.7),
}
SHOOT_EVERY = 3            # 每次都播太吵


class Audio:
    def __init__(self, assets):
        self.assets = assets
        self.enabled = True
        self.volleys = 0
        try:
            pygame.mixer.init()
        except pygame.error:          # 沒音效裝置也能玩
            self.enabled = False

    def play_music(self):
        if not self.enabled:
            return
        try:
            pygame.mixer.music.load(os.path.join(SOUNDS_DIR, "music", "orbital_colossus.mp3"))
            pygame.mixer.music.set_volume(0.35)
            pygame.mixer.music.play(-1)
        except pygame.error:
            pass

    def toggle(self):
        self.enabled = not self.enabled
        if pygame.mixer.get_init():
            if self.enabled:
                pygame.mixer.music.unpause()
            else:
                pygame.mixer.music.pause()

    def handle(self, events):
        if not self.enabled or not pygame.mixer.get_init():
            return
        played = []                   # 同一個 frame 同音效只播一次
        for event in events:
            name = event[0]
            value = event[3]
            if name == "shoot":
                self.volleys += 1
                if self.volleys % SHOOT_EVERY == 0:
                    self.play("shoot", 0.12)
            elif name == "pickup" and value == 2:
                self.play("shield_up", 0.5)
            elif name in EVENT_SOUNDS and name not in played:
                played.append(name)
                sound_file = EVENT_SOUNDS[name][0]
                volume = EVENT_SOUNDS[name][1]
                self.play(sound_file, volume)

    def play(self, name, volume):
        snd = self.assets.sound(name, volume)
        if snd is not None:
            snd.play()
