"""python -m training tune，用 Optuna 找超參數，最好的寫到 best.yml"""
import decimal
import os
import subprocess

import yaml

from training.environment import ENV_ID
from training.rl_zoo_command import move_old_run, prepare_opts, read_entry, run_command, zoo_command

STUDY_NAME = "ppo"
NET_ARCH_TEXT = {"small": "[dict(pi=[64, 64], vf=[64, 64])]", "medium": "[dict(pi=[256, 256], vf=[256, 256])]"}
ACTIVATION_TEXT = {"tanh": "nn.Tanh", "relu": "nn.ReLU"}


def plain_number(value):
    """PyYAML 會把 1e-05 當成文字"""
    if isinstance(value, int):
        return str(value)
    return format(decimal.Decimal(repr(value)), "f")


def write_tune_yaml(entry, path):
    """拿掉 callback，不然會蓋掉網頁版的 model"""
    tune_entry = {}
    for key in entry:
        if key != "callback":
            tune_entry[key] = entry[key]
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump({ENV_ID: tune_entry}, f, sort_keys=False)


def best_values(trial, space, n_envs):
    """n_steps、batch_size 要跟 trial 實際跑的一樣"""
    from training.search_space import fit_batch_size
    params = trial.params
    n_steps = params["n_steps"]
    batch_size = params["batch_size"]
    if space == "large":
        n_steps = trial.user_attrs.get("n_steps_used", n_steps)
        batch_size = fit_batch_size(batch_size, n_steps, n_envs)
    elif batch_size > n_steps:
        batch_size = n_steps                 # RL Zoo 也是這樣改
    values = {"n_steps": n_steps, "batch_size": batch_size}
    for key in ["n_epochs", "gamma", "gae_lambda", "learning_rate", "clip_range", "ent_coef", "vf_coef",
                "max_grad_norm"]:
        values[key] = params[key]
    values["policy_kwargs"] = "dict(net_arch=%s, activation_fn=%s, ortho_init=False)" % (
        NET_ARCH_TEXT[params["net_arch"]], ACTIVATION_TEXT[params["activation_fn"]])
    return values


def write_best(tune_dir, yaml_path, space):
    import optuna
    storage = "sqlite:///" + os.path.join(tune_dir, "study.db")
    study = optuna.load_study(study_name=STUDY_NAME, storage=storage)
    done = []
    for t in study.trials:
        if t.state == optuna.trial.TrialState.COMPLETE:
            done.append(t)
    if len(done) == 0:
        print("No trial finished, so there is no best.yml.", flush=True)
        return None
    trial = study.best_trial
    entry = read_entry(yaml_path)
    values = best_values(trial, space, entry["n_envs"])
    lines = ["# Written by python -m training tune: the values of trial %d (reward %.3f, search space %s)"
             % (trial.number, trial.value, space),
             "# put into %s. Train with: python -m training train --yaml %s"
             % (yaml_path, os.path.join(tune_dir, "best.yml")),
             ENV_ID + ":"]
    for key in entry:
        if key == "callback":
            continue
        value = values.get(key, entry[key])
        if key == "policy_kwargs":
            lines.append('  policy_kwargs: "%s"' % value)
        elif isinstance(value, str):
            lines.append("  %s: '%s'" % (key, value))
        else:
            lines.append("  %s: %s" % (key, plain_number(value)))
    if "callback" in entry:
        text = yaml.safe_dump({"callback": entry["callback"]}, sort_keys=False)
        for line in text.splitlines():
            lines.append("  " + line)
    path = os.path.join(tune_dir, "best.yml")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("Best: trial %d, reward %.3f. Wrote %s" % (trial.number, trial.value, path), flush=True)
    return path


def split_trials(trials, workers):
    workers = max(1, min(workers, trials))
    counts = []
    for i in range(workers):
        n = trials // workers
        if i < trials % workers:
            n += 1
        counts.append(n)
    return counts


def run_commands(cmds):
    procs = []
    try:
        for cmd in cmds:
            print("Running: " + " ".join(cmd), flush=True)
            procs.append(subprocess.Popen(cmd))
        code = 0
        for p in procs:
            c = p.wait()
            if c != 0 and code == 0:
                code = c
        return code
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()


def run_tune(opts):
    prepare_opts(opts)
    yaml_path = opts["yaml"]
    entry = read_entry(yaml_path)
    tune_dir = opts["tune_dir"]
    move_old_run(tune_dir)
    os.makedirs(tune_dir)
    tune_yaml = os.path.join(tune_dir, "ppo_tune.yml")
    write_tune_yaml(entry, tune_yaml)
    storage = "sqlite:///" + os.path.join(tune_dir, "study.db")
    # 先建好，worker 同時建會撞到
    import optuna
    optuna.create_study(study_name=STUDY_NAME, storage=storage, direction="maximize", load_if_exists=True)
    cmds = []
    for i, n_trials in enumerate(split_trials(opts["trials"], opts["workers"])):
        worker_opts = {}
        for key in opts:
            worker_opts[key] = opts[key]
        # seed 一樣會抽到同一組超參數
        worker_opts["seed"] = opts["seed"] + i
        log_folder = tune_dir
        if opts["workers"] > 1:
            log_folder = os.path.join(tune_dir, "worker%d" % (i + 1))
        cmd = zoo_command(tune_yaml, log_folder, worker_opts)
        cmd = cmd + ["-optimize", "--n-trials", str(n_trials), "--n-timesteps", str(opts["steps"]),
                     "--sampler", "tpe", "--pruner", "median", "--n-jobs", "1",
                     "--eval-episodes", str(opts["eval_episodes"]),
                     "--storage", storage, "--study-name", STUDY_NAME, "--verbose", "0"]
        cmds.append(cmd)
    # rl_zoo.py 會讀
    os.environ["SHMUP_SEARCH_SPACE"] = opts["space"]
    os.environ["SHMUP_N_ENVS"] = str(entry["n_envs"])
    if len(cmds) == 1:
        code = run_command(cmds[0])
    else:
        print("Running %d trials at once (%d workers sharing %s)." % (len(cmds), len(cmds), storage), flush=True)
        code = run_commands(cmds)
    best_path = write_best(tune_dir, yaml_path, opts["space"])
    train_next = opts["train_after"] and code == 0 and best_path is not None
    if not train_next:
        if opts["train_after"]:
            print("Not training: the search did not finish with a best.yml.", flush=True)
        if code == 0 and best_path is None:
            return 1
        return code
    from training.train import run_train
    train_opts = {}
    for key in opts:
        train_opts[key] = opts[key]
    train_opts["yaml"] = best_path
    train_opts["smoke"] = False
    train_opts["n_envs"] = 0
    print("", flush=True)
    print("Training with %s" % best_path, flush=True)
    return run_train(train_opts)
