"""--space large，從 RL Zoo 的 sample_ppo_params 改的
hyperparams/ppo.yml 是這裡找出來的 trial 28（從 0 開始數）
"""

LARGE_BATCH_SIZES = [1024, 2048, 4096, 8192, 16384, 32768]
# 小的是給 n_envs 很大時用的，不然一個 trial 沒 update 幾次
LARGE_N_STEPS = [128, 256, 512, 1024, 2048]
LARGE_N_EPOCHS = [5, 10, 20]

# rl_zoo.py 會改成 yaml 的 n_envs
N_ENVS = 16
# 也可以加 "small"
NET_ARCHES = ["medium"]


def fit_n_steps(batch_size, n_steps, n_envs):
    """rollout 裝不下 batch_size 就把 n_steps 調大"""
    if batch_size <= n_steps * n_envs:
        return n_steps
    for option in LARGE_N_STEPS:
        if option >= n_steps and batch_size <= option * n_envs:
            return option
    return max(LARGE_N_STEPS)


def fit_batch_size(batch_size, n_steps, n_envs):
    rollout = n_steps * n_envs
    if batch_size > rollout:
        return rollout
    return batch_size


def sample_large_ppo_params(trial):
    """回傳的值會蓋掉 yaml 裡同名的"""
    from torch import nn

    batch_size = trial.suggest_categorical("batch_size", LARGE_BATCH_SIZES)
    n_steps = trial.suggest_categorical("n_steps", LARGE_N_STEPS)
    gamma = trial.suggest_categorical("gamma", [0.9, 0.95, 0.98, 0.99, 0.995, 0.999, 0.9999])
    learning_rate = trial.suggest_loguniform("learning_rate", 1e-5, 1e-3)
    ent_coef = trial.suggest_loguniform("ent_coef", 0.00000001, 0.1)
    clip_range = trial.suggest_categorical("clip_range", [0.1, 0.2, 0.3, 0.4])
    n_epochs = trial.suggest_categorical("n_epochs", LARGE_N_EPOCHS)
    gae_lambda = trial.suggest_categorical("gae_lambda", [0.8, 0.9, 0.92, 0.95, 0.98, 0.99, 1.0])
    max_grad_norm = trial.suggest_categorical("max_grad_norm", [0.3, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 2, 5])
    vf_coef = trial.suggest_uniform("vf_coef", 0, 1)
    net_arch = trial.suggest_categorical("net_arch", NET_ARCHES)
    activation_fn = trial.suggest_categorical("activation_fn", ["tanh", "relu"])

    # Optuna 只記抽到的 n_steps，真正用的另外存
    used_n_steps = fit_n_steps(batch_size, n_steps, N_ENVS)
    if used_n_steps != n_steps:
        print("Trial %d: batch_size %d does not fit in one rollout of n_steps %d x n_envs %d, so this trial uses "
              "n_steps %d." % (trial.number, batch_size, n_steps, N_ENVS, used_n_steps), flush=True)
    n_steps = used_n_steps
    trial.set_user_attr("n_steps_used", n_steps)
    batch_size = fit_batch_size(batch_size, n_steps, N_ENVS)

    if net_arch == "small":
        net_arch = [dict(pi=[64, 64], vf=[64, 64])]
    else:
        net_arch = [dict(pi=[256, 256], vf=[256, 256])]
    if activation_fn == "tanh":
        activation_fn = nn.Tanh
    else:
        activation_fn = nn.ReLU

    return {"n_steps": n_steps,
            "batch_size": batch_size,
            "gamma": gamma,
            "learning_rate": learning_rate,
            "ent_coef": ent_coef,
            "clip_range": clip_range,
            "n_epochs": n_epochs,
            "gae_lambda": gae_lambda,
            "max_grad_norm": max_grad_norm,
            "vf_coef": vf_coef,
            "policy_kwargs": dict(net_arch=net_arch, activation_fn=activation_fn, ortho_init=False)}
