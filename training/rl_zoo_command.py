"""train.py 和 tune.py 共用的"""
import datetime
import os
import subprocess
import sys

import yaml

from training import DEFAULT_YAML, read_text
from training.environment import ENV_ID, resolve_sim

CALLBACK_NAME = "training.callback.ShmupCallback"


def read_entry(yaml_path):
    data = yaml.safe_load(read_text(yaml_path))
    if not isinstance(data, dict) or ENV_ID not in data:
        raise SystemExit("%s has no %s section." % (yaml_path, ENV_ID))
    return data[ENV_ID]


def callback_kwargs(entry):
    """沒有複製，改了會動到 entry"""
    for item in entry.get("callback", []):
        if isinstance(item, dict) and CALLBACK_NAME in item:
            return item[CALLBACK_NAME]
    raise SystemExit("The yaml needs a callback entry for %s (see %s)." % (CALLBACK_NAME, DEFAULT_YAML))


def check_policy(entry, yaml_path):
    policy = entry.get("policy")
    if policy != "MlpPolicy":
        raise SystemExit("%s has policy %s; this project only uses MlpPolicy (PPO)." % (yaml_path, policy))


def prepare_opts(opts):
    if opts["yaml"] == "":
        opts["yaml"] = DEFAULT_YAML
    check_policy(read_entry(opts["yaml"]), opts["yaml"])


def zoo_command(yaml_path, log_folder, opts):
    # 先決定好再傳下去，每個遊戲 process 才會用同一種 sim
    sim = resolve_sim(opts["sim"])
    vec_env = opts["vec_env"]
    if vec_env == "auto":
        # C++ 很快，開一堆 process 反而慢
        if sim == "cpp":
            vec_env = "dummy"
        else:
            vec_env = "subproc"
    print("Game sim: %s   vec env: %s" % (sim, vec_env), flush=True)
    cmd = [sys.executable, "-m", "training.rl_zoo", "--algo", "ppo", "--env", ENV_ID,
           "-yaml", yaml_path, "-f", log_folder,
           "--vec-env", vec_env, "--device", opts["device"], "--seed", str(opts["seed"]),
           "--num-threads", str(opts["threads"]),
           "--env-kwargs", "sim:'%s'" % sim]
    if opts["max_steps"] > 0:
        cmd.append("max_steps:%d" % opts["max_steps"])
    return cmd


def run_command(cmd):
    print("Running: " + " ".join(cmd), flush=True)
    return subprocess.call(cmd)


def check_batch_size(entry):
    for key in ["n_envs", "n_steps", "batch_size"]:
        if key not in entry:
            return
    rollout = entry["n_envs"] * entry["n_steps"]
    if entry["batch_size"] > rollout:
        raise SystemExit("batch_size %d is larger than one rollout (n_envs %d x n_steps %d = %d steps). "
                         "Use a smaller batch_size, or more n_envs / n_steps."
                         % (entry["batch_size"], entry["n_envs"], entry["n_steps"], rollout))


def move_old_run(run_dir):
    """舊的改名留著"""
    if not os.path.isdir(run_dir) or len(os.listdir(run_dir)) == 0:
        return
    old = os.path.normpath(run_dir) + "_old_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    try:
        os.rename(run_dir, old)
    except OSError as exc:
        raise SystemExit("Cannot rename the previous run %s (%s). Rename it yourself, then start again."
                         % (run_dir, exc))
    print("Renamed the previous run %s to %s (nothing was deleted)." % (run_dir, old), flush=True)
