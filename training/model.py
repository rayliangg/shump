import glob
import os

import numpy as np

from training.observation import N_ACTIONS, OBS_DIM, observe


def load_model(path, device="cpu"):
    from stable_baselines3 import PPO
    return PPO.load(path, device=device)


class PPOPolicy:
    def __init__(self, path):
        self.model = load_model(path)
        self.last_obs = [0.0] * OBS_DIM

    def action_probs(self, world):
        import torch
        obs = np.asarray(observe(world, self.last_obs), dtype=np.float32)
        with torch.no_grad():
            batch = torch.as_tensor(obs).unsqueeze(0)
            dist = self.model.policy.get_distribution(batch)
            return dist.distribution.probs[0].numpy()


def saved_spaces(path):
    """(observation 大小, action 數量)"""
    from stable_baselines3.common.save_util import load_from_zip_file
    result = load_from_zip_file(path, device="cpu", load_data=True)
    data = result[0]
    return int(data["observation_space"].shape[0]), int(data["action_space"].n)


def compatible(path):
    spaces = saved_spaces(path)
    return spaces[0] == OBS_DIM and spaces[1] == N_ACTIONS


def incompatible_reason(path):
    spaces = saved_spaces(path)
    if spaces[0] == OBS_DIM and spaces[1] == N_ACTIONS:
        return ""
    return ("%s was trained for an older version of the game (%d inputs, %d actions; "
            "the game now has %d inputs, %d actions). Retrain it with python -m training train."
            % (path, spaces[0], spaces[1], OBS_DIM, N_ACTIONS))


def checkpoint_files(run_dir):
    """照 episode 數字排"""
    pairs = []
    for path in glob.glob(os.path.join(run_dir, "checkpoints", "ppo_ep*.zip")):
        name = os.path.basename(path)
        number = int(name[len("ppo_ep"):-len(".zip")])
        pairs.append((number, path))
    pairs.sort()
    paths = []
    for pair in pairs:
        paths.append(pair[1])
    return paths
