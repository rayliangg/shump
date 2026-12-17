"""訓練
pygame 版也會 import 到這個檔，不要在這裡 import torch 之類的
"""
import os

TRAINING_DIR = os.path.dirname(os.path.realpath(__file__))
MODELS_DIR = os.path.join(TRAINING_DIR, "models")
RUN_DIR = os.path.join(MODELS_DIR, "ppo")
# 會寫進命令列，所以用相對路徑
DEFAULT_YAML = "training/hyperparams/ppo.yml"
# --smoke 用的
SMOKE_RUN_DIR = "training/models/ppo_smoke"
SMOKE_EPISODES = 30
SMOKE_MILESTONE = 20
TUNE_DIR = "training/models/tune"


def write_text(path, text):
    f = open(path, "w", encoding="utf-8")
    f.write(text)
    f.close()


def read_text(path):
    f = open(path, encoding="utf-8")
    text = f.read()
    f.close()
    return text
