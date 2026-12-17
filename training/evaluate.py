import numpy as np
import torch

from training.environment import MAX_STEPS, ShmupEnv

EVAL_SEED = 100000             # 第 i 局用 EVAL_SEED + i
SAMPLE_SEED = 1
SECONDS_PER_STEP = 1.0 / 30    # 一次決策 2 frame


def evaluate(model, episodes=10, sim="auto"):
    infos = play_together(model, episodes, EVAL_SEED, MAX_STEPS, sim)
    lengths = []
    scores = []
    stages = []
    clears = 0
    for info in infos:
        lengths.append(info["t"])
        scores.append(info["score"])
        stages.append(info["stage"])
        if info["cleared"]:
            clears += 1
    return {"survival": float(np.mean(lengths)),
            "seconds": float(np.mean(lengths)) * SECONDS_PER_STEP,
            "score": float(np.mean(scores)), "stage": float(np.mean(stages)),
            "clears": clears, "episodes": episodes}


def play_together(model, episodes, seed, max_steps, sim):
    """所有局一起跑，network 一次算一個 batch"""
    policy = model.policy
    generator = torch.Generator().manual_seed(SAMPLE_SEED)
    envs = []
    obs = []
    for i in range(episodes):
        env = ShmupEnv(max_steps, sim=sim)
        envs.append(env)
        obs.append(env.reset_to(seed + i))
    infos = [None] * episodes
    playing = list(range(episodes))
    while len(playing) > 0:
        batch = np.array([obs[i] for i in playing])
        with torch.no_grad():
            # 拿回 CPU 再抽樣
            dist = policy.get_distribution(torch.as_tensor(batch, device=policy.device))
            probs = dist.distribution.probs.cpu()
            acts = torch.multinomial(probs, 1, generator=generator)[:, 0].numpy()
        still_playing = []
        for k, i in enumerate(playing):
            o, reward, done, info = envs[i].step(int(acts[k]))
            obs[i] = o
            if done:
                infos[i] = info
            else:
                still_playing.append(i)
        playing = still_playing
    return infos


def format_eval(s):
    return ("survived %.0f steps (%.1f s)  score %.0f  avg stage %.2f  ALL CLEAR %d/%d"
            % (s["survival"], s["seconds"], s["score"], s["stage"], s["clears"], s["episodes"]))
