"""代替 python -m rl_zoo3.train，參數一樣
直接跑 rl_zoo3.train 的話，subproc 的遊戲 process 會找不到 Shmup-v0
"""
import os

import training.environment        # 註冊 Shmup-v0，不能刪


def use_search_space():
    space = os.environ.get("SHMUP_SEARCH_SPACE", "stock")
    if space != "large":
        return
    from rl_zoo3.hyperparams_opt import HYPERPARAMS_SAMPLER
    from training import search_space
    search_space.N_ENVS = int(os.environ.get("SHMUP_N_ENVS", "16"))
    # exp_manager.py 用的是同一個 dict
    HYPERPARAMS_SAMPLER["ppo"] = search_space.sample_large_ppo_params
    print("Search space: large (training/search_space.py), n_envs %d" % search_space.N_ENVS, flush=True)


if __name__ == "__main__":
    # 放這裡，遊戲 process 才不用載入 RL Zoo
    import rl_zoo3.train
    use_search_space()
    rl_zoo3.train.train()
