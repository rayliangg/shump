"""check-sim：三個版本玩同樣的遊戲，每個 bit 都要一樣（網頁版 AI 的機率可以差一點點）
digest 在別台電腦跑也要一樣
"""
import hashlib
import json
import os
import random
import shutil
import struct
import subprocess
import tempfile

import numpy as np

from game.sim import cpp as csim
from game.sim import rules as R
from game.sim.cpp.build import rules_hash
from game.sim.py import enemies as py_enemies
from game.sim.py import exactmath
from game.sim.py.director import BOSS_FIGHT
from game.paths import DEFAULT_MODEL, GAME_DIR, ROOT, WEB_DIR
from training import observation as feat
from training.environment import FRAME_SKIP, MAX_STEPS, ShmupEnv

CHECK_HP = 99                   # 每步補滿，後面的關卡才測得到
RANDOM_MAX_STEPS = 2000         # 故意設短，測時間上限
POLICY_STEPS = 1500
POLICY_EVERY = 10
LOGIT_TOL = 1e-4                # Python 算 float32，JS 算 float64
PROB_TOL = 5e-5                 # 訓練過的 model 誤差會到 1e-5 左右
MATH_COUNT = 20000
CHECK_JS = os.path.join(GAME_DIR, "sim", "check_js.js")
RUN_DIR = os.path.dirname(os.path.dirname(DEFAULT_MODEL))
PPO_YAML = os.path.join(ROOT, "training", "hyperparams", "ppo.yml")
ENEMY_KINDS = list(R.ENEMIES)   # 順序跟 C++ 的 KIND_* 一樣
BOSS_KINDS = []
for _kind in R.ENEMIES:
    if R.ENEMIES[_kind].get("boss"):
        BOSS_KINDS.append(_kind)
BOMB_ACTIONS = []
for _i in range(feat.N_ACTIONS):
    if feat.ACTIONS[_i][2] == 1:
        BOMB_ACTIONS.append(_i)

# 有 0 的就印 WARNING
COVERAGE = (
    ("stage5", "reached stage 5"),
    ("boss_kills", "boss kills"),
    ("rage", "rage (two-boss stage)"),
    ("boss_adds", "boss fights with adds"),
    ("late_adds", "late adds"),
    ("all_clear", "all clear"),
    ("game_over", "game over"),
    ("time_limit", "time limit cuts"),
    ("manual_bombs", "manual bombs"),
    ("empty_bombs", "bomb with 0 bombs"),
    ("auto_bombs", "auto bombs"),
    ("pickups", "pickups"),
)


def float64_bytes(values):
    return struct.pack("<%dd" % len(values), *values)


def step_bytes(obs, reward, done, info):
    data = obs.astype("<f4").tobytes()
    data += struct.pack("<d", reward)
    data += struct.pack("<qqqqqqq", int(done), int(info["hp_lost"]), int(info["score"]),
                        int(info["stage"]), int(info["t"]), int(info["cleared"]),
                        int("TimeLimit.truncated" in info))
    return data


def js_part_bytes(obs, w):
    data = obs.astype("<f4").tobytes()
    data += float64_bytes([int(w.done), w.stage, w.score, w.player.hp, int(w.cleared), w.frame, w.graze])
    return data


def state_vector(w):
    # 順序跟 api.cpp 的 sim_debug_state、check_js.js 的 stateVector 一樣
    p = w.player
    d = w.director
    v = [w.rng.state, w.stage, w.stage_frame, w.score, w.cancel_score, w.done, w.cleared,
         d.state, d.wave_timer, d.warn_timer, d.late_done,
         p.x, p.y, p.hp, p.bombs, p.power, p.shield, p.invuln, p.fire_cooldown, p.power_timer,
         len(w.enemies), len(w.bullets), len(w.shots), len(w.items)]
    for e in w.enemies:
        v.extend((ENEMY_KINDS.index(e.kind), e.x, e.y, e.vx, e.vy, e.hp, e.max_hp, e.radius, e.score,
                  e.drop, e.age, e.alive, e.state, e.timer, e.fire_timer, e.alt_timer, e.home_x, e.amp,
                  e.phase, e.target_y, e.is_boss, e.phase_index, e.phase_timer, e.rage))
    for b in w.bullets:
        v.extend((b.x, b.y, b.vx, b.vy, b.r, b.grazed, b.alive))
    for s in w.shots:
        v.extend((s.x, s.y, s.vx, s.vy, s.alive))
    for it in w.items:
        v.extend((it.x, it.y, it.vy, it.kind, it.magnet, it.alive))
    return float64_bytes(v)


def value_bytes(value):
    if value is None:
        return b"n"
    if value is True:                    # True 也是 int，先擋
        return b"t"
    if value is False:
        return b"f"
    if isinstance(value, (int, float)):
        return b"d" + struct.pack("<d", value)
    if isinstance(value, str):
        text = value.encode("utf-8")
        return b"s" + struct.pack("<I", len(text)) + text
    if isinstance(value, (tuple, list)):
        data = b"l" + struct.pack("<I", len(value))
        for x in value:
            data += value_bytes(x)
        return data
    raise ValueError("check.py does not know this event value: %r" % (value,))


def event_bytes(events):
    data = b""
    for ev in events:
        data += ev[0].encode("utf-8") + b"\0" + struct.pack("<dd", ev[1], ev[2]) + value_bytes(ev[3])
    return data


def short_hash(data):
    return hashlib.sha256(data).hexdigest()[:16]


def make_runs(steps, seeds):
    runs = []
    for seed in seeds:
        runs.append({"name": "hunter", "seed": seed, "steps": steps, "actor": "hunter",
                     "check_hp": CHECK_HP, "max_steps": MAX_STEPS, "policy_every": POLICY_EVERY})
        runs.append({"name": "random", "seed": seed, "steps": max(steps // 4, 1), "actor": "random",
                     "check_hp": CHECK_HP, "max_steps": RANDOM_MAX_STEPS, "policy_every": POLICY_EVERY})
        runs.append({"name": "mortal", "seed": seed, "steps": max(steps // 4, 1), "actor": "random",
                     "check_hp": None, "max_steps": MAX_STEPS, "policy_every": POLICY_EVERY})
    return runs


def action_for(dx, dy):
    for i in range(feat.N_ACTIONS):
        if feat.ACTIONS[i] == (dx, dy, 0):
            return i
    raise ValueError("no action moves (%d, %d)" % (dx, dy))


def hunter_action(w, rnd):
    # 隨便寫的玩法：撿道具，不然就站 boss 下面，偶爾亂按
    if rnd.random() < 0.15:
        return rnd.randrange(feat.N_ACTIONS)
    # Fang Rush 會追人，這時也亂按
    for e in w.enemies:
        if e.alive and e.kind == "boss_fang" and e.phase_index == 2:
            return rnd.randrange(feat.N_ACTIONS)
    p = w.player
    tx = None
    lowest = None
    for e in w.enemies:
        if e.alive and e.is_boss and 20 < e.x < R.WIDTH - 20:
            if lowest is None or e.hp < lowest:
                lowest = e.hp
                tx = e.x
    if tx is None:
        best = None
        for e in w.enemies:
            if e.alive and (best is None or abs(e.x - p.x) < best):
                best = abs(e.x - p.x)
                tx = e.x
    ty = R.HEIGHT * 0.7
    for it in w.items:
        if it.alive and it.y > 200:
            tx = it.x
            ty = it.y
            break
    if tx is None:
        tx = R.WIDTH / 2
    dx = 0
    if tx < p.x - 4:
        dx = -1
    elif tx > p.x + 4:
        dx = 1
    dy = 0
    if p.y < ty - 20:
        dy = 1
    elif p.y > ty + 20:
        dy = -1
    return action_for(dx, dy)


def new_coverage():
    counts = {"top_stage": 0, "games": 0}
    for item in COVERAGE:
        counts[item[0]] = 0
    return counts


def count_events(events, cov):
    for ev in events:
        name = ev[0]
        if name == "explode" and ev[3] in BOSS_KINDS:
            cov["boss_kills"] += 1
        elif name == "rage":
            cov["rage"] += 1
        elif name == "clear":
            cov["all_clear"] += 1
        elif name == "gameover":
            cov["game_over"] += 1
        elif name == "bomb":
            if ev[3]:
                cov["auto_bombs"] += 1
            else:
                cov["manual_bombs"] += 1
        elif name == "pickup":
            cov["pickups"] += 1


def run_python(run, cov):
    # *_each 是每一步的短 hash，用來找從哪一步開始不一樣
    env = ShmupEnv(max_steps=run["max_steps"], sim="python")
    w = env.world
    log = []
    original_emit = w.emit

    def record(name, x, y, value=None):
        # 原本的 emit 還是要叫，算 reward 會用到 world.events
        log.append((name, x, y, value))
        original_emit(name, x, y, value)

    w.emit = record
    rnd = random.Random(run["seed"] * 100 + len(run["name"]))
    cpp_total = hashlib.sha256()
    js_total = hashlib.sha256()
    cpp_each = []
    js_each = []
    actions = []
    policy_obs = []
    obs = env.reset_to(run["seed"])
    state = state_vector(w)
    cpp_total.update(obs.astype("<f4").tobytes() + state)
    js_total.update(obs.astype("<f4").tobytes() + state)
    cov["games"] += 1
    for step in range(run["steps"]):
        if run["policy_every"] > 0 and step % run["policy_every"] == 0:
            policy_obs.append(obs)
        if run["check_hp"] is not None:
            w.player.hp = run["check_hp"]
        if run["actor"] == "hunter":
            action = hunter_action(w, rnd)
        elif run["actor"] == "policy":
            action = int(np.argmax(policy_logits(run["policy"], [obs])[0]))
        else:
            action = rnd.randrange(feat.N_ACTIONS)
        actions.append(action)
        if action in BOMB_ACTIONS and w.player.bombs == 0:
            cov["empty_bombs"] += 1
        late_before = w.director.late_done
        fight_before = w.director.state
        del log[:]
        obs, reward, done, info = env.step(action)
        count_events(log, cov)
        stage_index = min(w.stage, R.FINAL_STAGE) - 1
        if w.director.late_done and not late_before and len(R.BOSS_LATE_ADDS[stage_index]) > 0:
            cov["late_adds"] += 1
        if w.director.state != fight_before and w.director.state == BOSS_FIGHT and len(R.BOSS_ADDS[stage_index]) > 0:
            cov["boss_adds"] += 1
        if "TimeLimit.truncated" in info:
            cov["time_limit"] += 1
        if info["stage"] > cov["top_stage"]:
            cov["top_stage"] = info["stage"]
        if info["stage"] >= 5:
            cov["stage5"] = 1
        state = state_vector(w)
        first = step_bytes(obs, reward, done, info)
        cpp_total.update(first + state)
        cpp_each.append((short_hash(first), short_hash(state)))
        part = js_part_bytes(obs, w)
        events = event_bytes(log)
        js_total.update(part + state + events)
        js_each.append(short_hash(part) + short_hash(state) + short_hash(events))
        if done:
            obs = env.reset_to(run["seed"] + 1 + step)
            state = state_vector(w)
            cpp_total.update(obs.astype("<f4").tobytes() + state)
            js_total.update(obs.astype("<f4").tobytes() + state)
            cov["games"] += 1
    return {"actions": actions, "cpp_each": cpp_each, "cpp_digest": cpp_total.hexdigest(),
            "js_each": js_each, "js_digest": js_total.hexdigest(), "policy_obs": policy_obs}


def run_cpp(run, actions):
    env = ShmupEnv(max_steps=run["max_steps"], sim="cpp")
    total = hashlib.sha256()
    each = []
    obs = env.reset_to(run["seed"])
    total.update(obs.astype("<f4").tobytes() + env.csim.debug_state().astype("<f8").tobytes())
    for step in range(len(actions)):
        if run["check_hp"] is not None:
            env.csim.debug_set_hp(run["check_hp"])
        obs, reward, done, info = env.step(actions[step])
        state = env.csim.debug_state().astype("<f8").tobytes()
        first = step_bytes(obs, reward, done, info)
        total.update(first + state)
        each.append((short_hash(first), short_hash(state)))
        if done:
            obs = env.reset_to(run["seed"] + 1 + step)
            total.update(obs.astype("<f4").tobytes() + env.csim.debug_state().astype("<f8").tobytes())
    return each, total.hexdigest()


def policy_logits(policy, obs_list):
    import torch
    with torch.no_grad():
        batch = torch.as_tensor(np.asarray(obs_list, dtype=np.float32))
        features = policy.extract_features(batch)
        latent = policy.mlp_extractor.forward_actor(features)
        return policy.action_net(latent).numpy().astype(np.float64)


def softmax(z):
    e = np.exp(z - np.max(z, axis=1, keepdims=True))
    return e / np.sum(e, axis=1, keepdims=True)


def read_policy_kwargs():
    # yml 裡是一段 Python 文字，跟 RL Zoo 一樣用 eval
    import torch.nn as nn
    if os.path.exists(PPO_YAML):
        with open(PPO_YAML, encoding="utf-8") as f:
            for line in f:
                text = line.strip()
                if text.startswith("policy_kwargs:"):
                    value = text[len("policy_kwargs:"):].strip().strip("'\"")
                    return eval(value, {"dict": dict, "nn": nn})
    return dict(net_arch=[dict(pi=[256, 256], vf=[256, 256])], activation_fn=nn.ReLU, ortho_init=False)


def random_policy(seed):
    from stable_baselines3 import PPO
    model = PPO("MlpPolicy", ShmupEnv(sim="python"), policy_kwargs=read_policy_kwargs(), seed=seed,
                device="cpu", verbose=0)
    return model.policy


def describe_layers(policy):
    from training.web_export import policy_layers
    layers = policy_layers(policy)
    sizes = [str(layers[0]["in"])]
    for layer in layers:
        sizes.append(str(layer["out"]))
    return "%s, %s" % (" -> ".join(sizes), layers[0]["act"])


def find_policies(temp_dir, seed, notes):
    # 沒有能用的 model 就拿隨機初始化的來比
    from training.model import checkpoint_files, incompatible_reason, load_model
    from training.web_export import write_model
    found = []
    old = []
    for zip_path in checkpoint_files(RUN_DIR):
        name = os.path.basename(zip_path)
        model_id = name[len("ppo_"):-len(".zip")]
        if incompatible_reason(zip_path) != "":
            old.append(model_id)
            continue
        found.append({"id": model_id, "policy": load_model(zip_path).policy,
                      "file": os.path.join(WEB_DIR, "model", "ppo_%s.js" % model_id)})
    if len(old) > 0:
        notes.append("not compared: %s (trained for an older version of the game; retrain to check them)"
                     % ", ".join(old))
    if len(found) > 0:
        return found
    policy = random_policy(seed)
    path = os.path.join(temp_dir, "ppo_check_random.js")
    write_model(policy, "check_random", {"source": "check-sim random init"}, path)
    notes.append("no trained model fits the game, so a randomly initialised PPO policy "
                 "(%s, as in ppo.yml) was exported with web_export and compared instead" % describe_layers(policy))
    return [{"id": "check_random", "policy": policy, "file": path}]


def compare_policy(entry, obs_list, js_logits, same_obs, policy_run_obs):
    # same_obs 是 False 的不比，那是 sim 的問題
    keep = []
    for i in range(len(same_obs)):
        if same_obs[i]:
            keep.append(i)
    skipped = len(obs_list) - len(keep)
    if len(keep) == 0:
        return "policy %s: (skipped) no observation was the same in python and js" % entry["id"], True
    py = policy_logits(entry["policy"], [obs_list[i] for i in keep])
    js = np.asarray([js_logits[i] for i in keep], dtype=np.float64)
    if js.shape != py.shape:
        return ("policy %s: DIFFERENT: the web policy gave %s logits, python gave %s"
                % (entry["id"], js.shape, py.shape)), True
    logit_diff = np.abs(py - js)
    scale = np.maximum(1.0, np.abs(py))
    bad_logits = int(np.sum(np.any(logit_diff > LOGIT_TOL * scale, axis=1)))
    prob_diff = np.abs(softmax(py) - softmax(js))
    bad_probs = int(np.sum(np.any(prob_diff > PROB_TOL, axis=1)))
    py_best = np.argmax(py, axis=1)
    js_best = np.argmax(js, axis=1)
    mismatches = 0
    near_ties = 0
    for i in range(len(py_best)):
        if py_best[i] != js_best[i]:
            gap = py[i][py_best[i]] - py[i][js_best[i]]
            if gap <= LOGIT_TOL * max(1.0, abs(py[i][py_best[i]])):
                near_ties += 1                   # 差太少，選哪個都算對
            else:
                mismatches += 1
    line = ("policy %s: %d observations (%d from games the policies played themselves), "
            "argmax mismatches %d (near ties %d), max |logit diff| %.2e, max |prob diff| %.2e"
            % (entry["id"], len(keep), policy_run_obs, mismatches, near_ties,
               float(np.max(logit_diff)), float(np.max(prob_diff))))
    if skipped > 0:
        line += "; %d observations left out because the JS sim gave a different observation" % skipped
    differs = mismatches > 0 or bad_logits > 0 or bad_probs > 0
    return line, differs


def math_inputs():
    rnd = random.Random(12345)
    a = [0.0, -0.0, 1e-300, -1e-300]
    b = [0.0, 0.0, -0.0, -1.0]
    for k in range(-40, 41):
        for tiny in (0.0, 1e-12, -1e-12):
            a.append(k * exactmath.HALF_PI + tiny)
            b.append(float(k))
    while len(a) < MATH_COUNT:
        r = rnd.random()
        if r < 0.4:
            a.append(rnd.uniform(-10.0, 10.0))
            b.append(rnd.uniform(-10.0, 10.0))
        elif r < 0.8:
            a.append(rnd.uniform(-1000.0, 1000.0))
            b.append(rnd.uniform(-1000.0, 1000.0))
        else:
            x = rnd.uniform(-500.0, 500.0)
            a.append(x)
            b.append(x * rnd.choice((1.0, -1.0, 0.0)))
    return a, b


def python_math_digests(a, b):
    sin = []
    cos = []
    atan2 = []
    for i in range(len(a)):
        sin.append(exactmath.sin(a[i]))
        cos.append(exactmath.cos(a[i]))
        atan2.append(exactmath.atan2(a[i], b[i]))
    return {"sin": hashlib.sha256(float64_bytes(sin)).hexdigest(),
            "cos": hashlib.sha256(float64_bytes(cos)).hexdigest(),
            "atan2": hashlib.sha256(float64_bytes(atan2)).hexdigest()}


def cpp_math_digests(a, b):
    result = {}
    names = ["sin", "cos", "atan2"]
    for which in range(3):
        out = csim.debug_math(which, a, b)
        result[names[which]] = hashlib.sha256(out.astype("<f8").tobytes()).hexdigest()
    return result


def python_constants():
    data = {"ACTIONS": feat.ACTIONS, "OBS_DIM": feat.OBS_DIM, "N_BULLETS": feat.N_BULLETS,
            "N_ENEMIES": feat.N_ENEMIES, "N_ITEMS": feat.N_ITEMS, "N_BOSSES": feat.N_BOSSES,
            "GRID": feat.GRID, "CELL": feat.CELL, "LOOKAHEAD": feat.LOOKAHEAD, "POS_X": feat.POS_X,
            "POS_Y": feat.POS_Y, "VEL": feat.VEL, "OFF_BULLETS": feat.OFF_BULLETS,
            "OFF_ENEMIES": feat.OFF_ENEMIES, "OFF_GRID": feat.OFF_GRID, "OFF_ITEMS": feat.OFF_ITEMS,
            "OFF_BOSS": feat.OFF_BOSS, "OFF_POWER_TIMER": feat.OFF_POWER_TIMER,
            "PI": exactmath.PI, "HALF_PI": exactmath.HALF_PI, "QUARTER_PI": exactmath.QUARTER_PI,
            "TAN_PI_8": exactmath.TAN_PI_8, "TAU": py_enemies.TAU,
            "SIN_COEFFS": exactmath._SIN, "COS_COEFFS": exactmath._COS, "ATAN_COEFFS": exactmath._ATAN,
            "ENTRY_Y": py_enemies.ENTRY_Y, "SPLITS": py_enemies.SPLITS}
    return json.loads(json.dumps(data))       # tuple 變 list 才能跟 JS 比


def first_difference(a, b):
    # -1 = 全部一樣
    n = min(len(a), len(b))
    for i in range(n):
        if a[i] != b[i]:
            return i
    if len(a) != len(b):
        return n
    return -1


def explain_difference(runs, py_each_name, other_each, part_names):
    for i in range(len(runs)):
        py_each = runs[i]["py"][py_each_name]
        first = first_difference(py_each, other_each[i])
        if first < 0:
            continue
        parts = []
        if first < len(py_each) and first < len(other_each[i]):
            a = py_each[first]
            b = other_each[i][first]
            if isinstance(a, tuple):
                a = "".join(a)
            if isinstance(b, (tuple, list)):
                b = "".join(b)
            for k in range(len(part_names)):
                if a[k * 16:(k + 1) * 16] != b[k * 16:(k + 1) * 16]:
                    parts.append(part_names[k])
        print("DIFFERENT: run %s (seed %d), first step that differs is step %d (counting from 0): %s"
              % (runs[i]["name"], runs[i]["seed"], first, ", ".join(parts)), flush=True)
        return
    print("DIFFERENT: every step matches, but the state right after a reset differs", flush=True)


def combined(digests):
    total = hashlib.sha256()
    for d in digests:
        total.update(d.encode("ascii"))
    return total.hexdigest()


def run_node(config):
    node = shutil.which("node")
    if node is None:
        return None, "node is not installed (get Node.js from https://nodejs.org)"
    # action list 很長，用檔案傳
    handle, config_path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(handle, "w") as f:
            json.dump(config, f)
        done = subprocess.run([node, CHECK_JS, config_path], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True)
    finally:
        os.remove(config_path)
    if done.returncode != 0:
        return None, "node failed: " + done.stderr.strip()
    return json.loads(done.stdout), None


def run_check(steps=20000, seed=1, seeds=2, strict=False):
    status = 0
    warnings = []
    seed_list = []
    for i in range(seeds):
        seed_list.append(seed + i)
    print("rules hash:    %s" % rules_hash(), flush=True)

    temp_dir = tempfile.mkdtemp(prefix="shmup_check_")
    try:
        notes = []
        policies = find_policies(temp_dir, seed, notes)
        runs = make_runs(steps, seed_list)
        for entry in policies:
            runs.append({"name": "policy " + entry["id"], "seed": seed, "steps": POLICY_STEPS,
                         "actor": "policy", "policy": entry["policy"], "check_hp": None,
                         "max_steps": MAX_STEPS, "policy_every": 1})

        cov = new_coverage()
        for run in runs:
            run["py"] = run_python(run, cov)
        print("runs: %d seeds (%s), %d steps in all"
              % (len(seed_list), ", ".join(str(s) for s in seed_list),
                 sum(len(run["py"]["actions"]) for run in runs)), flush=True)
        for run in runs:
            print("  %-18s seed %d: %d steps, hp %s" % (run["name"], run["seed"], run["steps"],
                                                        "pinned at %d" % CHECK_HP if run["check_hp"] else "real"),
                  flush=True)
        parts = ["highest stage %d" % cov["top_stage"], "games %d" % cov["games"]]
        missing = []
        for item in COVERAGE:
            if item[0] != "stage5":
                parts.append("%s %d" % (item[1], cov[item[0]]))
            if cov[item[0]] == 0:
                missing.append(item[1])
        print("coverage: " + ", ".join(parts), flush=True)
        if len(missing) > 0:
            warnings.append("coverage is missing: " + ", ".join(missing) + " (try more --steps or --seeds)")

        py_cpp_digest = combined([run["py"]["cpp_digest"] for run in runs])
        print("python digest: %s" % py_cpp_digest, flush=True)
        ok, reason = csim.available()
        if not ok:
            print("cpp digest:    (none) the C++ sim cannot be used: %s" % reason, flush=True)
            status = 1
        else:
            cpp_each = []
            cpp_digests = []
            for run in runs:
                each, digest = run_cpp(run, run["py"]["actions"])
                cpp_each.append(each)
                cpp_digests.append(digest)
            print("cpp digest:    %s" % combined(cpp_digests), flush=True)
            if combined(cpp_digests) == py_cpp_digest:
                print("IDENTICAL (python vs cpp)", flush=True)
            else:
                explain_difference(runs, "cpp_each", cpp_each, ["obs/reward/done/info", "game state"])
                status = 1
            a, b = math_inputs()
            if cpp_math_digests(a, b) == python_math_digests(a, b):
                print("exact math (sin, cos, atan2 on %d inputs): IDENTICAL (python vs cpp)" % len(a), flush=True)
            else:
                print("exact math: DIFFERENT (python vs cpp)", flush=True)
                status = 1

        js_runs = []
        for run in runs:
            js_runs.append({"name": run["name"], "seed": run["seed"], "actions": run["py"]["actions"],
                            "check_hp": run["check_hp"], "max_steps": run["max_steps"],
                            "policy_every": run["policy_every"]})
        models = []
        for entry in policies:
            models.append({"id": entry["id"], "file": entry["file"]})
        a, b = math_inputs()
        config = {"web_dir": WEB_DIR, "frame_skip": FRAME_SKIP, "enemy_kinds": ENEMY_KINDS,
                  "runs": js_runs, "models": models, "math": {"a": a, "b": b}}
        js, reason = run_node(config)
        if js is None:
            print("js digest:     (skipped) %s" % reason, flush=True)
            print("policy:        (skipped) the web policy check needs node too", flush=True)
            warnings.append("the JavaScript and web policy checks were skipped: " + reason)
        else:
            if check_js_results(runs, js, policies, notes, a, b, warnings) != 0:
                status = 1
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    if len(warnings) > 0:
        for w in warnings:
            print("WARNING: " + w, flush=True)
        if strict:
            status = 1
    if status == 0 and len(warnings) == 0:
        print("SUMMARY: everything IDENTICAL, nothing skipped", flush=True)
    elif status == 0:
        print("SUMMARY: everything that ran is IDENTICAL, but %d warning(s) above" % len(warnings), flush=True)
    else:
        print("SUMMARY: FAILED (see DIFFERENT / WARNING above)", flush=True)
    return status


def check_js_results(runs, js, policies, notes, a, b, warnings):
    status = 0
    py_js_digest = combined([run["py"]["js_digest"] for run in runs])
    js_digests = []
    js_each = []
    for r in js["runs"]:
        js_digests.append(r["digest"])
        js_each.append(r["each"])
    print("python digest (js format): %s" % py_js_digest, flush=True)
    print("js digest:     %s" % combined(js_digests), flush=True)
    if combined(js_digests) == py_js_digest:
        print("IDENTICAL (python vs js)", flush=True)
    else:
        explain_difference(runs, "js_each", js_each, ["obs/score/hp", "game state", "events"])
        status = 1

    expected = python_constants()
    wrong = []
    for name in expected:
        if js["constants"].get(name) != expected[name]:
            wrong.append(name)
    if len(wrong) == 0:
        print("constants written in the JS code (%d names): IDENTICAL (python vs js)" % len(expected), flush=True)
    else:
        print("constants written in the JS code: DIFFERENT: %s" % ", ".join(wrong), flush=True)
        status = 1
    if js["math"] == python_math_digests(a, b):
        print("exact math (sin, cos, atan2 on %d inputs): IDENTICAL (python vs js)" % len(a), flush=True)
    else:
        print("exact math: DIFFERENT (python vs js)", flush=True)
        status = 1

    for note in notes:
        print("policy note: " + note, flush=True)
    obs_list = []
    same_obs = []
    policy_run_obs = 0
    for i in range(len(runs)):
        run = runs[i]
        obs_list.extend(run["py"]["policy_obs"])
        js_hashes = js["runs"][i]["obs_hashes"]
        for k in range(len(run["py"]["policy_obs"])):
            mine = short_hash(run["py"]["policy_obs"][k].astype("<f4").tobytes())
            same_obs.append(k < len(js_hashes) and js_hashes[k] == mine)
        if run["actor"] == "policy":
            policy_run_obs += len(run["py"]["policy_obs"])
    for entry in policies:
        report = js["models"][entry["id"]]
        if not report["loaded"]:
            print("policy %s: (skipped) %s" % (entry["id"], report["reason"]), flush=True)
            warnings.append("the web policy %s was not compared: %s" % (entry["id"], report["reason"]))
            continue
        js_logits = []
        for r in js["runs"]:
            js_logits.extend(r["logits"][entry["id"]])
        line, differs = compare_policy(entry, obs_list, js_logits, same_obs, policy_run_obs)
        print(line, flush=True)
        if differs:
            print("DIFFERENT (python policy vs js policy)", flush=True)
            status = 1
        else:
            print("IDENTICAL (python policy vs js policy, within %.0e on logits)" % LOGIT_TOL, flush=True)
    return status
