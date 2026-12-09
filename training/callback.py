"""訓練中途存檔、評估、寫 log，參數在 hyperparams/ppo.yml"""
import csv
import datetime
import json
import math
import os
import sys
import time

import numpy as np
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.utils import constant_fn

from game.paths import WEB_DIR

from training.environment import ENV_ID
from training.evaluate import evaluate, format_eval
from training import read_text, write_text
from training.model import load_model
from training.web_export import export_run

STATS_FIELDS = ["step", "episode", "lr", "clip_range", "ent_coef", "approx_kl", "clip_fraction",
                "entropy_loss", "policy_gradient_loss", "value_loss", "explained_variance",
                "return50", "clear50", "clear500", "collect_seconds", "update_seconds"]


def numbers_from_text(text):
    numbers = []
    for part in str(text).split(","):
        if part.strip():
            numbers.append(int(part))
    return numbers


def anneal(start_value, end_ratio, f, geometric):
    if geometric:
        return start_value * end_ratio ** f
    return start_value + (start_value * end_ratio - start_value) * f


def sort_by_episode(records):
    pairs = []
    for i in range(len(records)):
        pairs.append((records[i]["episode"], i))
    pairs.sort()
    result = []
    for pair in pairs:
        result.append(records[pair[1]])
    return result


def to_json_file(path, data):
    """寫到暫存檔再改名，可能有人正在讀"""
    text = json.dumps(data, ensure_ascii=False, indent=2)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    write_text(tmp, text)
    os.replace(tmp, path)


def now_text():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def versions():
    import gym
    import rl_zoo3
    import stable_baselines3
    import torch
    return {"python": sys.version.split()[0], "torch": torch.__version__,
            "stable_baselines3": stable_baselines3.__version__, "gym": gym.__version__,
            "numpy": np.__version__, "rl_zoo3": rl_zoo3.__version__}


# _on_ 開頭的是 SB3 會叫的
class ShmupCallback(BaseCallback):
    def __init__(self, run_dir="training/models/ppo", max_episodes=5000,
                 save_episodes="100,500,2000,5000", milestone_eval=10,
                 lr_end_ratio=1.0, clip_end_ratio=1.0, ent_end_ratio=1.0,
                 anneal_start=5000000, anneal_end=30000000, latest_every=0, export_to_game=True):
        BaseCallback.__init__(self)
        self.run_dir = run_dir
        self.max_episodes = int(max_episodes)
        self.save_episodes = str(save_episodes)
        self.milestone_eval = int(milestone_eval)
        self.web_model_dir = os.path.join(WEB_DIR, "model")
        # False 就不動 game/web/model，--smoke 用
        self.export_to_game = bool(export_to_game)
        self.lr_end_ratio = float(lr_end_ratio)
        self.clip_end_ratio = float(clip_end_ratio)
        self.ent_end_ratio = float(ent_end_ratio)
        self.anneal_start = int(anneal_start)
        self.anneal_end = int(anneal_end)
        # 每幾局存一次 latest.zip，0 = 不存
        self.latest_every = int(latest_every)
        self.next_latest = self.latest_every
        self.started = False
        self.ended = False
        self.reached = False
        self.episodes = 0
        self.recent = []                 # 最近 50 局 (return, 長度, 關卡, 破關)
        self.clears500 = []
        self.milestones = []
        self.train_vals = {}
        self.sim = "python"
        self.start_time = 0.0
        self.start_steps = 0
        self.monitor_file = None
        self.export_error = ""
        self.rollout_start_time = 0.0
        self.rollout_end_time = 0.0
        self.updating = False
        self.pause_seconds = 0.0         # 存檔和評估的秒數，不算進 collect
        self.collect_seconds = 0.0
        self.update_seconds = None

    def _on_training_start(self):
        if self.model.get_vec_normalize_env() is not None:
            raise RuntimeError("ShmupCallback does not support 'normalize' in the yaml: "
                               "the web version and the evaluation use the raw observation.")
        if os.path.exists(os.path.join(self.run_dir, "part1.monitor.csv")):
            raise SystemExit("%s already holds a training run. Use python -m training train "
                             "(it renames the old folder first), or pick another run_dir in the yaml."
                             % self.run_dir)
        self.sim = self.training_env.get_attr("sim")[0]
        self.start_time = time.time()
        self.start_steps = self.num_timesteps
        os.makedirs(self.run_dir, exist_ok=True)
        self.milestones = numbers_from_text(self.save_episodes)
        self.milestones.sort()
        to_json_file(os.path.join(self.run_dir, "config.json"), self.settings())
        to_json_file(os.path.join(self.run_dir, "versions.json"), versions())
        print("Game sim: %s   %d games at once   device: %s   run folder: %s"
              % (self.sim, self.model.n_envs, self.model.device, self.run_dir), flush=True)
        print(json.dumps(versions()), flush=True)

        # 格式跟 SB3 的 Monitor 一樣
        self.monitor_file = open(os.path.join(self.run_dir, "part1.monitor.csv"), "w")
        self.monitor_file.write("#" + json.dumps({"t_start": self.start_time, "env_id": ENV_ID}) + "\n")
        self.monitor_file.write("r,l,t,stage,cleared\n")
        self.monitor_file.flush()
        f = open(os.path.join(self.run_dir, "train_stats.csv"), "w", newline="")
        csv.DictWriter(f, fieldnames=STATS_FIELDS).writeheader()
        f.close()
        self.lr0 = float(self.model.lr_schedule(1.0))
        self.clip0 = float(self.model.clip_range(1.0))
        self.ent0 = float(self.model.ent_coef)
        self.started = True              # 要放最後，_on_training_end 會看

    def settings(self):
        model = self.model
        return {"algo": "ppo", "max_episodes": self.max_episodes, "save_episodes": self.save_episodes,
                "milestone_eval": self.milestone_eval, "latest_every": self.latest_every, "sim": self.sim,
                "n_envs": int(model.n_envs), "n_steps": int(model.n_steps),
                "batch_size": int(model.batch_size), "n_epochs": int(model.n_epochs),
                "gamma": float(model.gamma), "gae_lambda": float(model.gae_lambda),
                "learning_rate": float(model.lr_schedule(1.0)), "clip_range": float(model.clip_range(1.0)),
                "ent_coef": float(model.ent_coef), "vf_coef": float(model.vf_coef),
                "max_grad_norm": float(model.max_grad_norm), "target_kl": model.target_kl,
                "net_arch": str(model.policy.net_arch),
                "activation_fn": model.policy.activation_fn.__name__,
                "ortho_init": bool(model.policy.ortho_init),
                "seed": model.seed,
                # 沒有 GPU 的話 SB3 會自己換成 cpu
                "device": str(model.device),
                "lr_end_ratio": self.lr_end_ratio, "clip_end_ratio": self.clip_end_ratio,
                "ent_end_ratio": self.ent_end_ratio, "anneal_start": self.anneal_start,
                "anneal_end": self.anneal_end}

    def _on_step(self):
        for info in self.locals["infos"]:
            ep = info.get("episode")
            if ep is None:
                continue
            self.episodes += 1
            cleared = bool(info.get("cleared", False))
            stage = info.get("stage", 1)
            self.monitor_file.write("%s,%d,%s,%d,%s\n" % (round(float(ep["r"]), 6), int(ep["l"]),
                                                          round(time.time() - self.start_time, 6),
                                                          stage, cleared))
            self.monitor_file.flush()
            self.recent.append((ep["r"], ep["l"], stage, cleared))
            if len(self.recent) > 50:
                self.recent.pop(0)
            if cleared:
                self.clears500.append(1)
            else:
                self.clears500.append(0)
            if len(self.clears500) > 500:
                self.clears500.pop(0)
            while len(self.milestones) > 0 and self.episodes >= self.milestones[0]:
                self.save_milestone(self.milestones.pop(0))

        # 一步可能好幾局同時結束，所以用 >=
        if self.latest_every > 0 and self.episodes >= self.next_latest:
            self.save_latest()
            self.next_latest = (self.episodes // self.latest_every + 1) * self.latest_every

        if self.max_episodes > 0 and self.episodes >= self.max_episodes:
            self.reached = True
            print("Reached %d episodes, stopping training." % self.max_episodes, flush=True)
            return False                 # SB3 看到 False 就停
        return True

    def _on_rollout_start(self):
        # 兩次 rollout 中間就是 update
        now = time.perf_counter()
        if self.updating:
            self.update_seconds = now - self.rollout_end_time
            self.updating = False
        self.rollout_start_time = now
        self.pause_seconds = 0.0
        # update 剛做完，logger 裡還有它的數字
        self.train_vals = {}
        logged = self.model.logger.name_to_value
        for key in logged:
            if key.startswith("train/"):
                self.train_vals[key[len("train/"):]] = logged[key]

    def _on_rollout_end(self):
        self.collect_seconds = time.perf_counter() - self.rollout_start_time - self.pause_seconds
        self.rollout_work()
        # 放最後，寫檔不算 update 的時間
        self.rollout_end_time = time.perf_counter()
        self.updating = True

    def rollout_work(self):
        # 還沒 update，現在改這次就有效
        lr, clip, ent = self.set_schedule()
        if len(self.recent) == 0:
            return
        returns = []
        lengths = []
        stages = []
        clears = 0
        for x in self.recent:
            returns.append(x[0])
            lengths.append(x[1])
            stages.append(x[2])
            if x[3]:
                clears += 1
        r = np.array(returns)
        length = np.array(lengths)
        stage = np.array(stages)
        elapsed = time.time() - self.start_time
        fps = (self.num_timesteps - self.start_steps) / max(elapsed, 1e-9)
        clear500 = sum(self.clears500) / float(len(self.clears500))
        update_seconds = float("nan")
        if self.update_seconds is not None:
            update_seconds = self.update_seconds
        print("step %10d  ep %5d | return %7.2f  length %6.0f  stage %.2f  clear %2d/%d  "
              "clear500 %4.1f%% | kl %.4f  lr %.1e  batch %d | %5.0f steps/s  "
              "collect %.1fs  update %.1fs | %6.0fs"
              % (self.num_timesteps, self.episodes, r.mean(), length.mean(), stage.mean(),
                 clears, len(self.recent), 100 * clear500,
                 self.train_vals.get("approx_kl", float("nan")),
                 lr, self.model.batch_size, fps, self.collect_seconds, update_seconds, elapsed),
              flush=True)
        self.write_stats(lr, clip, ent, r.mean(), clears / float(len(self.recent)), clear500)

    def set_schedule(self):
        """anneal_start ~ anneal_end 之間慢慢調小，lr 等比，其他線性"""
        model = self.model
        if self.lr_end_ratio == 1.0 and self.clip_end_ratio == 1.0 and self.ent_end_ratio == 1.0:
            progress = model._current_progress_remaining
            return float(model.lr_schedule(progress)), float(model.clip_range(progress)), float(model.ent_coef)
        span = max(1, self.anneal_end - self.anneal_start)
        f = min(1.0, max(0.0, (self.num_timesteps - self.anneal_start) / float(span)))
        lr = anneal(self.lr0, self.lr_end_ratio, f, True)
        clip = anneal(self.clip0, self.clip_end_ratio, f, False)
        ent = anneal(self.ent0, self.ent_end_ratio, f, False)
        model.learning_rate = lr
        # SB3 這兩個要給函式
        model.lr_schedule = constant_fn(lr)
        model.clip_range = constant_fn(clip)
        model.ent_coef = ent
        return lr, clip, ent

    def write_stats(self, lr, clip, ent, ret, clear50, clear500):
        path = os.path.join(self.run_dir, "train_stats.csv")
        row = {"step": int(self.num_timesteps), "episode": self.episodes, "lr": lr, "clip_range": clip,
               "ent_coef": ent, "return50": ret, "clear50": clear50, "clear500": clear500,
               "collect_seconds": round(self.collect_seconds, 4), "update_seconds": ""}
        if self.update_seconds is not None:
            row["update_seconds"] = round(self.update_seconds, 4)
        for key in STATS_FIELDS:
            if key not in row:
                v = self.train_vals.get(key, "")
                if v == "":
                    row[key] = ""
                elif isinstance(v, float) and math.isnan(v):
                    row[key] = ""
                else:
                    row[key] = float(v)
        f = open(path, "a", newline="")
        w = csv.DictWriter(f, fieldnames=STATS_FIELDS)
        w.writerow(row)
        f.close()

    def save_milestone(self, m):
        pause_start = time.perf_counter()
        folder = os.path.join(self.run_dir, "checkpoints")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "ppo_ep%d.zip" % m)
        self.model.save(path)
        # 都用 CPU 評估，GPU 算出來會差一點點
        saved_model = load_model(path, device="cpu")
        stats = evaluate(saved_model, self.milestone_eval, sim=self.sim)
        print("  [episode %d] saved %s | %s" % (m, path, format_eval(stats)), flush=True)
        log = os.path.join(self.run_dir, "milestones.json")
        old_records = []
        if os.path.exists(log):
            old_records = json.loads(read_text(log))
        records = []
        for r in old_records:
            if r["episode"] != m:
                records.append(r)
        records.append({"episode": m, "step": int(self.num_timesteps),
                        "minutes": round((time.time() - self.start_time) / 60, 1),
                        "time": now_text(), "eval": stats, "model": "checkpoints/" + os.path.basename(path)})
        to_json_file(log, sort_by_episode(records))
        self.export_web()
        self.pause_seconds += time.perf_counter() - pause_start

    def save_latest(self):
        """存到一半被 Ctrl+C 也不會壞"""
        pause_start = time.perf_counter()
        folder = os.path.join(self.run_dir, "checkpoints")
        os.makedirs(folder, exist_ok=True)
        temp = os.path.join(folder, "latest_tmp.zip")
        self.model.save(temp)
        os.replace(temp, os.path.join(folder, "latest.zip"))
        to_json_file(os.path.join(folder, "latest.json"),
                     {"episode": self.episodes, "step": int(self.num_timesteps), "time": now_text()})
        self.pause_seconds += time.perf_counter() - pause_start

    def export_web(self):
        try:
            dirs = [os.path.join(self.run_dir, "web")]
            if self.export_to_game:
                dirs.append(self.web_model_dir)
            entries = export_run(self.run_dir, dirs)
        except Exception as exc:                     # 匯出失敗就算了，繼續訓練
            print("  (web export failed: %s)" % exc, flush=True)
            self.export_error = str(exc)
            return []
        self.export_error = ""
        ids = []
        for e in entries:
            ids.append(e["id"])
        return ids

    def _on_training_end(self):
        # 沒開始成功也會跑到這，不擋會寫到別的 run
        if not self.started:
            return
        # SB3 和 RL Zoo 各呼叫一次
        if self.ended:
            return
        self.ended = True
        if self.monitor_file is not None:
            self.monitor_file.close()
        minutes = (time.time() - self.start_time) / 60
        exported = self.export_web()
        if self.reached:
            to_json_file(os.path.join(self.run_dir, "finished.json"),
                         {"episodes": self.episodes, "steps": int(self.num_timesteps),
                          "minutes": round(minutes, 1), "time": now_text(),
                          "exported": exported, "export_error": self.export_error})
        print("Done: %d steps, %d episodes, %.1f minutes." % (self.num_timesteps, self.episodes, minutes))
