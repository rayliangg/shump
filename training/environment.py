"""gym 環境，一個 step 是 2 個 frame"""
import os
import sys

import gym
import numpy as np
from gym.utils import seeding

from game.sim import World
from game.sim import rules as R

from game.sim import cpp as csim
from training.observation import ACTIONS, N_ACTIONS, OBS_DIM, observe

FRAME_SKIP = 2
ENV_ID = "Shmup-v0"
MAX_STEPS = 24000               # 約 13.3 分鐘


def find_boss_kinds():
    kinds = []
    for kind in R.ENEMIES:
        if R.ENEMIES[kind].get("boss"):
            kinds.append(kind)
    return kinds


BOSS_KINDS = find_boss_kinds()

REWARD_ALIVE = 0.01
REWARD_HP_LOST = -1.0
REWARD_BOMB_SPENT = -0.5        # 自動炸彈也算
REWARD_SHIELD_LOST = -0.3
REWARD_PICKUP = 0.05
REWARD_PER_SCORE = 0.0002       # 100 分 = +0.02
# 每打中一下，一關的 boss 打完大約 +0.6 ~ +1.2
REWARD_BOSS_HIT = 0.003
REWARD_BOSS_KILL = 1.0
REWARD_DEATH = -1.0
REWARD_CLEAR = 5.0

SIM_BACKENDS = ("auto", "python", "cpp")

noted_reasons = []


def resolve_sim(sim="auto"):
    if sim not in SIM_BACKENDS:
        raise ValueError("sim must be one of %s, not %r" % (", ".join(SIM_BACKENDS), sim))
    if sim == "python":
        return "python"
    ok, reason = csim.available()
    if ok:
        return "cpp"
    if sim == "cpp":
        raise RuntimeError("C++ sim requested but cannot be used: " + reason)
    if os.path.exists(csim.LIB_PATH) and reason not in noted_reasons:
        noted_reasons.append(reason)
        print("[csim] Using the Python sim: " + reason, file=sys.stderr, flush=True)
    return "python"


def action_number(action):
    a = int(action)
    if a < 0:
        a = a + N_ACTIONS
    if a < 0 or a >= N_ACTIONS:
        raise IndexError("action out of range: %r" % action)
    return a


# SB3 規定要繼承 gym.Env
class ShmupEnv(gym.Env):
    metadata = {"render.modes": []}

    def __init__(self, max_steps=MAX_STEPS, sim="auto"):
        self.observation_space = gym.spaces.Box(-np.inf, np.inf, shape=(OBS_DIM,), dtype=np.float32)
        self.action_space = gym.spaces.Discrete(N_ACTIONS)
        self.max_steps = max_steps
        self.sim = resolve_sim(sim)
        if self.sim == "cpp":
            self.csim = csim.Sim()
            self.csim.reset(0)
        else:
            self.world = World(0)
            self.obs_buffer = [0.0] * OBS_DIM
        self.t = 0
        self.np_random, unused_seed = seeding.np_random(None)

    def seed(self, seed=None):
        """SB3 會給第 i 個 env seed + i"""
        self.np_random, seed = seeding.np_random(seed)
        return [seed]

    def make_obs(self):
        return np.asarray(observe(self.world, self.obs_buffer), dtype=np.float32)

    def reset(self):
        game_seed = int(self.np_random.randint(0, 2 ** 31 - 1))
        return self.reset_to(game_seed)

    def reset_to(self, game_seed):
        """用指定的 seed 開一局，評估會直接叫這個"""
        self.t = 0
        if self.sim == "cpp":
            self.csim.reset(game_seed)
            return self.csim.obs.copy()
        self.world.reset(game_seed)
        return self.make_obs()

    def step(self, action):
        if self.sim == "cpp":
            return self.step_cpp(action)
        w = self.world
        move = ACTIONS[int(action)]
        dx = move[0]
        dy = move[1]
        bomb = move[2] == 1
        # 消彈的分數不算，不然 AI 會一直放炸彈刷分
        score0 = w.score - w.cancel_score
        reward = REWARD_ALIVE
        hp_lost = 0
        for frame in range(FRAME_SKIP):
            # 只按第一個 frame，按兩個會用掉兩顆
            press_bomb = bomb and frame == 0
            hp_lost += w.step(dx, dy, press_bomb)
            for event in w.events:
                name = event[0]
                value = event[3]
                if name == "bomb":
                    reward += REWARD_BOMB_SPENT
                elif name == "shield":
                    reward += REWARD_SHIELD_LOST
                elif name == "pickup":
                    reward += REWARD_PICKUP
                elif name == "hit" and value in BOSS_KINDS:
                    reward += REWARD_BOSS_HIT
                elif name == "explode" and value in BOSS_KINDS:
                    reward += REWARD_BOSS_KILL
            if w.done:
                break
        self.t += 1
        # 照這個順序加，換了會跟 C++ 差幾個 bit
        reward += REWARD_HP_LOST * hp_lost + REWARD_PER_SCORE * (w.score - w.cancel_score - score0)
        if w.done:
            if w.player.hp <= 0:
                reward += REWARD_DEATH
            elif w.cleared:
                reward += REWARD_CLEAR
        truncated = not w.done and self.t >= self.max_steps
        # is_success 是給 SB3 的 EvalCallback 看的
        info = {"hp_lost": hp_lost, "score": w.score, "stage": w.stage, "t": self.t,
                "cleared": w.cleared, "is_success": bool(w.cleared)}
        if truncated:
            info["TimeLimit.truncated"] = True
        return self.make_obs(), float(reward), bool(w.done or truncated), info

    def step_cpp(self, action):
        """要跟 step() 一致，frame 和 reward 在 C++ 裡算"""
        c = self.csim
        game_done = c.step(action_number(action))
        self.t += 1
        values = c.info.tolist()
        truncated = not game_done and self.t >= self.max_steps
        info = {"hp_lost": values[0], "score": values[1], "stage": values[2], "t": self.t,
                "cleared": bool(values[3]), "is_success": bool(values[3])}
        if truncated:
            info["TimeLimit.truncated"] = True
        return c.obs.copy(), float(c.reward[0]), bool(game_done or truncated), info


# 不設 max_episode_steps，時間上限 ShmupEnv 自己算
# 註冊兩次 gym 會報錯
if ENV_ID not in gym.envs.registry.env_specs:
    gym.register(id=ENV_ID, entry_point="training.environment:ShmupEnv")
