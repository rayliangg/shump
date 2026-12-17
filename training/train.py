"""python -m training train，存檔和評估在 callback.py"""
import os

import yaml

from training import DEFAULT_YAML, SMOKE_EPISODES, SMOKE_MILESTONE, SMOKE_RUN_DIR
from training.environment import ENV_ID
from training.rl_zoo_command import (callback_kwargs, check_batch_size, move_old_run, prepare_opts, read_entry,
                                     run_command, zoo_command)


def make_smoke_yaml(entry, yaml_path):
    """超參數不動，只改 callback 的設定"""
    kwargs = callback_kwargs(entry)
    kwargs["run_dir"] = SMOKE_RUN_DIR
    kwargs["max_episodes"] = SMOKE_EPISODES
    kwargs["save_episodes"] = str(SMOKE_MILESTONE)
    kwargs["milestone_eval"] = 2
    kwargs["latest_every"] = 10
    kwargs["export_to_game"] = False         # 不要蓋掉網頁版的 model
    os.makedirs(SMOKE_RUN_DIR, exist_ok=True)
    path = os.path.join(SMOKE_RUN_DIR, "smoke.yml")
    f = open(path, "w", encoding="utf-8")
    f.write("# Made by python -m training train --smoke from %s (only the callback settings differ).\n"
            % yaml_path)
    yaml.safe_dump({ENV_ID: entry}, f, sort_keys=False)
    f.close()
    return path


# 跟 __main__.py 的預設值一樣，不一樣的才放進建議的指令
TRAIN_DEFAULTS = [("yaml", "--yaml", DEFAULT_YAML), ("sim", "--sim", "auto"), ("vec_env", "--vec-env", "auto"),
                  ("threads", "--threads", 4), ("device", "--device", "cpu"), ("n_envs", "--n-envs", 0),
                  ("seed", "--seed", 1)]


def real_run_command(opts):
    """smoke 測過的設定原樣拿去正式跑，--max-steps 只是測試用，不帶"""
    parts = ["python -m training train"]
    for key, flag, default in TRAIN_DEFAULTS:
        if opts[key] != default:
            parts.append("%s %s" % (flag, opts[key]))
    return " ".join(parts)


def check_smoke_output(run_dir, opts):
    names = ["finished.json", "milestones.json", "part1.monitor.csv", "train_stats.csv",
             os.path.join("checkpoints", "ppo_ep%d.zip" % SMOKE_MILESTONE),
             os.path.join("checkpoints", "latest.zip"),
             os.path.join("web", "manifest.js"),
             "tensorboard"]
    ok = True
    print("", flush=True)
    print("Smoke run check (%s):" % run_dir, flush=True)
    for name in names:
        if os.path.exists(os.path.join(run_dir, name)):
            print("  ok       " + name, flush=True)
        else:
            print("  MISSING  " + name, flush=True)
            ok = False
    if ok:
        print("PASS: the real run should work. Start it with: " + real_run_command(opts), flush=True)
    else:
        print("FAIL: fix the problem above before the real run.", flush=True)
    return ok


def run_train(opts):
    prepare_opts(opts)
    yaml_path = opts["yaml"]
    entry = read_entry(yaml_path)
    kwargs = callback_kwargs(entry)
    run_dir = kwargs.get("run_dir", "training/models/ppo")
    if opts["smoke"]:
        run_dir = SMOKE_RUN_DIR
    yaml_n_envs = entry.get("n_envs")
    if opts["n_envs"] > 0:
        entry["n_envs"] = opts["n_envs"]         # 只給下面檢查用
    check_batch_size(entry)
    move_old_run(run_dir)
    if opts["smoke"]:
        entry["n_envs"] = yaml_n_envs            # 改回來，--n-envs 等一下用 -params 傳
        yaml_path = make_smoke_yaml(entry, yaml_path)
        print("Smoke run: %d episodes, milestone at %d, into %s (the real run and game/web/model are not touched)"
              % (SMOKE_EPISODES, SMOKE_MILESTONE, run_dir), flush=True)
    cmd = zoo_command(yaml_path, os.path.join(run_dir, "zoo"), opts)
    if opts["n_envs"] > 0:
        print("n_envs: %d (from --n-envs, instead of the value in %s)" % (opts["n_envs"], yaml_path),
              flush=True)
        cmd = cmd + ["-params", "n_envs:%d" % opts["n_envs"]]
    # RL Zoo 自己的評估很慢，又用不到
    cmd = cmd + ["--eval-freq", "-1", "--verbose", "0"]
    tb_dir = os.path.join(run_dir, "tensorboard")
    cmd = cmd + ["--tensorboard-log", tb_dir]
    print("TensorBoard curves: tensorboard --logdir %s  (then open http://localhost:6006/)" % tb_dir, flush=True)
    code = run_command(cmd)
    if opts["smoke"]:
        if code != 0:
            print("FAIL: the smoke run stopped with exit code %d." % code, flush=True)
            return code
        if not check_smoke_output(run_dir, opts):
            return 1
    return code
