import os

GAME_DIR = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(GAME_DIR)
ASSETS_DIR = os.path.join(GAME_DIR, "assets")
IMAGES_DIR = os.path.join(ASSETS_DIR, "images")
SOUNDS_DIR = os.path.join(ASSETS_DIR, "sounds")
FONTS_DIR = os.path.join(ASSETS_DIR, "fonts")
WEB_DIR = os.path.join(GAME_DIR, "web")
HIGHSCORE_FILE = os.path.join(GAME_DIR, ".highscore")
DEFAULT_MODEL = os.path.join(ROOT, "training", "models", "ppo", "checkpoints", "ppo_ep5000.zip")
