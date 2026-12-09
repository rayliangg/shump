"""build-sim：rules.py -> rules_gen.h，然後編譯
用系統的 c++ 編，可以用 SHMUP_CXX 換 compiler，多的參數放 SHMUP_CXX_FLAGS
"""
import hashlib
import math
import os
import shlex
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
HEADER = os.path.join(HERE, "rules_gen.h")
LIB_NAME = "_sim.so"
LIB_PATH = os.path.join(HERE, LIB_NAME)
TMP_NAME = "_sim_build_tmp"
# 不能開 FMA 和 fast-math，會跟 Python 差最後一個 bit
FLAGS = ["-std=c++17", "-O2", "-ffp-contract=off", "-fno-fast-math", "-fPIC", "-shared",
         "-Wall", "-Wextra"]

# 要加新種類得先改 C++
CPP_KINDS = ["scout", "weaver", "diver", "gunship", "meteor_big", "meteor_medium", "meteor_small",
             "boss_warden", "boss_fang", "boss_dreadnought"]
CPP_BULLETS = ["orb", "big", "laser"]
CPP_WAVES = ["scout_line", "scout_vee", "weavers", "divers", "meteors", "gunship"]


def check_int(name, value):
    # bool 也算 int，所以用 type() 比
    if type(value) != int:
        raise ValueError("%s must be an int for the C++ sim, not %r" % (name, value))
    # 只收 32-bit，在 C++ 裡相乘才不會爆 int64
    if value > 2147483647 or value < -2147483648:
        raise ValueError("%s is too large for the C++ sim: %r" % (name, value))


def float_literal(name, value):
    # 用 hex float，十進位可能差最後一個 bit
    if type(value) != int and type(value) != float:
        raise ValueError("%s must be a number for the C++ sim, not %r" % (name, value))
    value = float(value)
    if math.isinf(value) or math.isnan(value):
        raise ValueError("%s: inf / nan cannot be used in the C++ sim" % name)
    return value.hex()


def add_int(lines, name, value):
    check_int(name, value)
    lines.append("const int64_t %s = %d;" % (name, value))


def add_float(lines, name, value):
    lines.append("const double %s = %s;    // %r" % (name, float_literal(name, value), float(value)))


def add_bool(lines, name, value):
    if type(value) != bool:
        raise ValueError("%s must be True or False for the C++ sim, not %r" % (name, value))
    if value:
        lines.append("const bool %s = true;" % name)
    else:
        lines.append("const bool %s = false;" % name)


def add_index(lines, name, value):
    lines.append("const int %s = %d;" % (name, value))


def check_not_empty(name, values):
    if len(values) == 0:
        raise ValueError("%s must not be empty for the C++ sim" % name)


def add_int_list(lines, name, values):
    check_not_empty(name, values)
    texts = []
    for value in values:
        check_int(name, value)
        texts.append("%d" % value)
    lines.append("const int64_t %s[] = {%s};" % (name, ", ".join(texts)))
    lines.append("const int %s_LEN = %d;" % (name, len(values)))


def add_float_list(lines, name, values):
    check_not_empty(name, values)
    texts = []
    readable = []
    for value in values:
        texts.append(float_literal(name, value))
        readable.append(repr(float(value)))
    lines.append("// %s = %s" % (name, ", ".join(readable)))
    lines.append("const double %s[] = {%s};" % (name, ", ".join(texts)))
    lines.append("const int %s_LEN = %d;" % (name, len(values)))


def add_bool_list(lines, name, values):
    check_not_empty(name, values)
    texts = []
    for value in values:
        if type(value) != bool:
            raise ValueError("%s must contain only True / False, not %r" % (name, value))
        if value:
            texts.append("true")
        else:
            texts.append("false")
    lines.append("const bool %s[] = {%s};" % (name, ", ".join(texts)))


def add_index_list(lines, name, values):
    check_not_empty(name, values)
    texts = []
    for value in values:
        texts.append("%d" % value)
    lines.append("const int %s[] = {%s};" % (name, ", ".join(texts)))


def add_rules(lines):
    from game.sim import rules

    lines.append("")
    lines.append("// ---- game/sim/rules.py ----")
    add_int(lines, "R_WIDTH", rules.WIDTH)
    add_int(lines, "R_HEIGHT", rules.HEIGHT)
    add_float(lines, "R_PLAYER_SPEED", rules.PLAYER_SPEED)
    add_float(lines, "R_PLAYER_RADIUS", rules.PLAYER_RADIUS)
    add_float(lines, "R_PLAYER_GRAZE_RADIUS", rules.PLAYER_GRAZE_RADIUS)
    add_float(lines, "R_PLAYER_HALF_W", rules.PLAYER_HALF_W)
    add_float(lines, "R_PLAYER_HALF_H", rules.PLAYER_HALF_H)
    add_float(lines, "R_PLAYER_START_Y", rules.PLAYER_START_Y)
    add_int(lines, "R_PLAYER_MAX_HP", rules.PLAYER_MAX_HP)
    add_int(lines, "R_PLAYER_START_BOMBS", rules.PLAYER_START_BOMBS)
    add_int(lines, "R_PLAYER_MAX_BOMBS", rules.PLAYER_MAX_BOMBS)
    add_int(lines, "R_PLAYER_MAX_POWER", rules.PLAYER_MAX_POWER)
    add_int(lines, "R_POWER_DECAY_FRAMES", rules.POWER_DECAY_FRAMES)
    add_int(lines, "R_INVULN_FRAMES", rules.INVULN_FRAMES)
    add_int(lines, "R_SHIELD_INVULN_FRAMES", rules.SHIELD_INVULN_FRAMES)
    add_int(lines, "R_BOMB_INVULN_FRAMES", rules.BOMB_INVULN_FRAMES)
    add_int(lines, "R_BOMB_DAMAGE", rules.BOMB_DAMAGE)
    add_bool(lines, "R_AUTO_BOMB", rules.AUTO_BOMB)
    add_int(lines, "R_CONTACT_DAMAGE_TO_ENEMY", rules.CONTACT_DAMAGE_TO_ENEMY)
    add_float(lines, "R_DIAGONAL", rules.DIAGONAL)
    add_int(lines, "R_FIRE_INTERVAL", rules.FIRE_INTERVAL)
    add_float(lines, "R_SHOT_SPEED", rules.SHOT_SPEED)
    add_float(lines, "R_SHOT_RADIUS", rules.SHOT_RADIUS)
    add_int(lines, "R_SHOT_DAMAGE", rules.SHOT_DAMAGE)
    add_int(lines, "R_ITEM_POWER", rules.ITEM_POWER)
    add_int(lines, "R_ITEM_HEAL", rules.ITEM_HEAL)
    add_int(lines, "R_ITEM_SHIELD", rules.ITEM_SHIELD)
    add_int(lines, "R_ITEM_BOMB", rules.ITEM_BOMB)
    add_int_list(lines, "R_ITEM_WEIGHTS", rules.ITEM_WEIGHTS)
    add_int(lines, "R_ITEM_SCORE_VALUE", rules.ITEM_SCORE_VALUE)
    add_float(lines, "R_ITEM_PICKUP_RADIUS", rules.ITEM_PICKUP_RADIUS)
    add_float(lines, "R_ITEM_FALL_SPEED", rules.ITEM_FALL_SPEED)
    add_float(lines, "R_ITEM_POP_SPEED", rules.ITEM_POP_SPEED)
    add_float(lines, "R_ITEM_MAGNET_RADIUS", rules.ITEM_MAGNET_RADIUS)
    add_float(lines, "R_ITEM_MAGNET_SPEED", rules.ITEM_MAGNET_SPEED)
    add_float(lines, "R_COLLECT_LINE_Y", rules.COLLECT_LINE_Y)
    add_int(lines, "R_GRAZE_SCORE", rules.GRAZE_SCORE)
    add_int(lines, "R_BULLET_CANCEL_SCORE", rules.BULLET_CANCEL_SCORE)
    add_float(lines, "R_BULLET_MARGIN", rules.BULLET_MARGIN)
    add_int(lines, "R_BOSS_ITEM_DROPS", rules.BOSS_ITEM_DROPS)
    if len(rules.PHASE_THRESHOLDS) < 2:
        raise ValueError("PHASE_THRESHOLDS needs (at least) 2 entries for the C++ sim")
    add_float_list(lines, "R_PHASE_THRESHOLDS", rules.PHASE_THRESHOLDS)
    add_int(lines, "R_BOSS_PHASE_TIME", rules.BOSS_PHASE_TIME)
    add_int(lines, "R_PHASE_BONUS", rules.PHASE_BONUS)
    add_float(lines, "R_TWIN_OFFSET", rules.TWIN_OFFSET)
    add_float(lines, "R_RAGE_SPEEDUP", rules.RAGE_SPEEDUP)
    add_float(lines, "R_FANG_BULLET_SCALE", rules.FANG_BULLET_SCALE)
    add_int(lines, "R_FANG_RUSH_SHOT_INTERVAL", rules.FANG_RUSH_SHOT_INTERVAL)
    add_float(lines, "R_FANG_RUSH_MARGIN", rules.FANG_RUSH_MARGIN)
    add_int(lines, "R_FINAL_STAGE", rules.FINAL_STAGE)
    add_int(lines, "R_CLEAR_BONUS", rules.CLEAR_BONUS)
    add_int(lines, "R_CLEAR_BONUS_PER_HP", rules.CLEAR_BONUS_PER_HP)
    add_float(lines, "R_ENEMY_CONTACT_SCALE", rules.ENEMY_CONTACT_SCALE)
    add_int(lines, "R_WAVE_INTERVAL_START", rules.WAVE_INTERVAL_START)
    add_int(lines, "R_WAVE_INTERVAL_MIN", rules.WAVE_INTERVAL_MIN)
    add_int(lines, "R_BOSS_TIME", rules.BOSS_TIME)
    add_int(lines, "R_BOSS_WARNING_FRAMES", rules.BOSS_WARNING_FRAMES)
    add_float(lines, "R_DIFFICULTY_SCALE", rules.DIFFICULTY_SCALE)
    add_float(lines, "R_DIFFICULTY_IN_STAGE", rules.DIFFICULTY_IN_STAGE)
    add_float_list(lines, "R_STAGE_ENEMY_COUNT", rules.STAGE_ENEMY_COUNT)
    add_float_list(lines, "R_STAGE_ENEMY_HP", rules.STAGE_ENEMY_HP)
    add_float_list(lines, "R_STAGE_BULLET_DENSITY", rules.STAGE_BULLET_DENSITY)
    for rate in rules.BOSS_FIRE_RATE:
        if not rate > 0:
            raise ValueError("every value in R.BOSS_FIRE_RATE must be > 0")
    add_float_list(lines, "R_BOSS_FIRE_RATE", rules.BOSS_FIRE_RATE)
    add_int(lines, "R_GUNSHIP_AFTER", rules.GUNSHIP_AFTER)


def add_bullet_kinds(lines):
    from game.sim import rules

    names = []
    radius = []
    for name in rules.BULLET_RADIUS:
        if name not in CPP_BULLETS:
            raise ValueError("R.BULLET_RADIUS has a bullet kind the C++ sim does not know: %r" % name)
        names.append(name)
        radius.append(rules.BULLET_RADIUS[name])
    lines.append("")
    lines.append("// ---- 子彈種類（R.BULLET_RADIUS 的順序）----")
    for name in CPP_BULLETS:
        if name not in names:
            raise ValueError("R.BULLET_RADIUS has no %r (the C++ sim needs it)" % name)
        add_index(lines, "BULLET_" + name.upper(), names.index(name))
    add_float_list(lines, "R_BULLET_RADIUS", radius)


def add_enemy_kinds(lines):
    from game.sim import rules
    from game.sim.py import enemies

    kinds = []
    for kind in rules.ENEMIES:
        if kind not in CPP_KINDS:
            raise ValueError("R.ENEMIES has a kind the C++ sim does not know: %r" % kind)
        kinds.append(kind)
    for kind in CPP_KINDS:
        if kind not in kinds:
            raise ValueError("R.ENEMIES has no %r (the C++ sim needs it)" % kind)

    hp = []
    radius = []
    score = []
    drop = []
    is_boss = []
    entry_y = []
    boss_count = []
    split = []
    for kind in kinds:
        spec = rules.ENEMIES[kind]
        hp.append(spec["hp"])
        radius.append(spec["radius"])
        score.append(spec["score"])
        drop.append(spec["drop"])
        if "boss" in spec:
            is_boss.append(spec["boss"])
        else:
            is_boss.append(False)
        if kind in enemies.ENTRY_Y:                  # 只有 boss 有
            entry_y.append(enemies.ENTRY_Y[kind])
        else:
            entry_y.append(0.0)
        if kind in rules.BOSS_COUNT:
            boss_count.append(rules.BOSS_COUNT[kind])
        else:
            boss_count.append(1)
        if kind in enemies.SPLITS:                   # -1 = 不會分裂
            split.append(kinds.index(enemies.SPLITS[kind]))
        else:
            split.append(-1)

    lines.append("")
    lines.append("// ---- 敵人種類（R.ENEMIES 的順序）----")
    for kind in CPP_KINDS:
        add_index(lines, "KIND_" + kind.upper(), kinds.index(kind))
    add_int_list(lines, "ENEMY_HP", hp)
    add_float_list(lines, "ENEMY_RADIUS", radius)
    add_int_list(lines, "ENEMY_SCORE", score)
    add_float_list(lines, "ENEMY_DROP", drop)
    add_bool_list(lines, "ENEMY_IS_BOSS", is_boss)
    add_float_list(lines, "ENEMY_ENTRY_Y", entry_y)
    add_int_list(lines, "ENEMY_BOSS_COUNT", boss_count)
    add_index_list(lines, "ENEMY_SPLIT", split)

    # 少填 C++ 也不會報錯，這裡先檢查
    if rules.FINAL_STAGE < 1 or rules.FINAL_STAGE > len(rules.BOSS_ORDER):
        raise ValueError("R.FINAL_STAGE must be between 1 and len(R.BOSS_ORDER)")
    boss_order = []
    for name in rules.BOSS_ORDER:
        if name not in kinds:
            raise ValueError("R.BOSS_ORDER has a kind that is not in R.ENEMIES: %r" % name)
        boss_order.append(kinds.index(name))
    for stage in range(rules.FINAL_STAGE):
        name = rules.BOSS_ORDER[stage]
        k = kinds.index(name)
        if not is_boss[k] or name not in enemies.ENTRY_Y:
            raise ValueError("%r must be a boss in R.ENEMIES, with an entry in enemies.ENTRY_Y" % name)
    add_index_list(lines, "R_BOSS_ORDER", boss_order)

    if len(rules.BOSS_HP) < rules.FINAL_STAGE:
        raise ValueError("R.BOSS_HP needs one value for each stage")
    if len(rules.BOSS_FIRE_RATE) < rules.FINAL_STAGE:
        raise ValueError("R.BOSS_FIRE_RATE needs one value for each stage")
    add_int_list(lines, "R_BOSS_HP", list(rules.BOSS_HP))
    add_int(lines, "R_BOSS_LATE_ADD_PERCENT", rules.BOSS_LATE_ADD_PERCENT)
    add_stage_kinds(lines, "R_BOSS_ADDS", rules.BOSS_ADDS, kinds, is_boss)
    add_stage_kinds(lines, "R_BOSS_LATE_ADDS", rules.BOSS_LATE_ADDS, kinds, is_boss)


def add_stage_kinds(lines, name, table, kinds, is_boss):
    # 第 s 關是 KINDS[START[s]] 到 KINDS[START[s + 1] - 1]，最後補 -1 免得 array 是空的
    from game.sim import rules

    if len(table) < rules.FINAL_STAGE:
        raise ValueError("%s needs one entry for each stage" % name)
    flat = []
    start = []
    for stage in range(rules.FINAL_STAGE):
        start.append(len(flat))
        for kind in table[stage]:
            if kind not in kinds or is_boss[kinds.index(kind)]:
                raise ValueError("%s can only have normal enemies from R.ENEMIES, not %r" % (name, kind))
            flat.append(kinds.index(kind))
    start.append(len(flat))
    flat.append(-1)
    add_index_list(lines, name + "_KINDS", flat)
    add_index_list(lines, name + "_START", start)


def add_waves(lines):
    from game.sim import rules

    names = []
    weights = []
    for i in range(len(rules.WAVES)):
        name = rules.WAVES[i][0]
        if name not in CPP_WAVES:
            raise ValueError("R.WAVES has a wave the C++ sim does not know: %r" % name)
        if name in names:
            raise ValueError("R.WAVES has %r twice" % name)
        names.append(name)
        weights.append(rules.WAVES[i][1])
    lines.append("")
    lines.append("// ---- wave 種類（R.WAVES 的順序）----")
    for name in CPP_WAVES:
        if name in names:
            add_index(lines, "WAVE_" + name.upper(), names.index(name))
        else:
            add_index(lines, "WAVE_" + name.upper(), -1)
    add_int_list(lines, "R_WAVE_WEIGHTS", weights)


def add_other_modules(lines):
    from game.sim.py import enemies, exactmath
    # 放檔案最上面會 circular import
    from training import environment, observation

    lines.append("")
    lines.append("// ---- training/observation.py ----")
    dx = []
    dy = []
    bomb = []
    for action in observation.ACTIONS:
        dx.append(action[0])
        dy.append(action[1])
        bomb.append(action[2])
    add_int(lines, "FEAT_N_ACTIONS", observation.N_ACTIONS)
    add_int_list(lines, "FEAT_ACTION_DX", dx)
    add_int_list(lines, "FEAT_ACTION_DY", dy)
    add_int_list(lines, "FEAT_ACTION_BOMB", bomb)
    add_int(lines, "FEAT_N_BULLETS", observation.N_BULLETS)
    add_int(lines, "FEAT_N_ENEMIES", observation.N_ENEMIES)
    add_int(lines, "FEAT_N_ITEMS", observation.N_ITEMS)
    add_int(lines, "FEAT_N_BOSSES", observation.N_BOSSES)
    add_int(lines, "FEAT_GRID", observation.GRID)
    add_float(lines, "FEAT_CELL", observation.CELL)
    frames = []
    weights = []
    for pair in observation.LOOKAHEAD:
        frames.append(pair[0])
        weights.append(pair[1])
    add_int_list(lines, "FEAT_LOOKAHEAD_FRAMES", frames)
    add_float_list(lines, "FEAT_LOOKAHEAD_WEIGHT", weights)
    add_float(lines, "FEAT_POS_X", observation.POS_X)
    add_float(lines, "FEAT_POS_Y", observation.POS_Y)
    add_float(lines, "FEAT_VEL", observation.VEL)
    add_int(lines, "FEAT_OFF_BULLETS", observation.OFF_BULLETS)
    add_int(lines, "FEAT_OFF_ENEMIES", observation.OFF_ENEMIES)
    add_int(lines, "FEAT_OFF_GRID", observation.OFF_GRID)
    add_int(lines, "FEAT_OFF_ITEMS", observation.OFF_ITEMS)
    add_int(lines, "FEAT_OFF_BOSS", observation.OFF_BOSS)
    add_int(lines, "FEAT_OFF_POWER_TIMER", observation.OFF_POWER_TIMER)
    add_int(lines, "FEAT_OBS_DIM", observation.OBS_DIM)

    lines.append("")
    lines.append("// ---- training/environment.py ----")
    add_int(lines, "ENV_FRAME_SKIP", environment.FRAME_SKIP)
    add_float(lines, "ENV_REWARD_ALIVE", environment.REWARD_ALIVE)
    add_float(lines, "ENV_REWARD_HP_LOST", environment.REWARD_HP_LOST)
    add_float(lines, "ENV_REWARD_BOMB_SPENT", environment.REWARD_BOMB_SPENT)
    add_float(lines, "ENV_REWARD_SHIELD_LOST", environment.REWARD_SHIELD_LOST)
    add_float(lines, "ENV_REWARD_PICKUP", environment.REWARD_PICKUP)
    add_float(lines, "ENV_REWARD_PER_SCORE", environment.REWARD_PER_SCORE)
    add_float(lines, "ENV_REWARD_BOSS_HIT", environment.REWARD_BOSS_HIT)
    add_float(lines, "ENV_REWARD_BOSS_KILL", environment.REWARD_BOSS_KILL)
    add_float(lines, "ENV_REWARD_DEATH", environment.REWARD_DEATH)
    add_float(lines, "ENV_REWARD_CLEAR", environment.REWARD_CLEAR)

    lines.append("")
    lines.append("// ---- game/sim/py/enemies.py ----")
    add_float(lines, "ENEMIES_HALF_PI", enemies.HALF_PI)
    add_float(lines, "ENEMIES_TAU", enemies.TAU)
    add_float(lines, "MATH_PI", math.pi)

    lines.append("")
    lines.append("// ---- game/sim/py/exactmath.py ----")
    add_float(lines, "EXACT_PI", exactmath.PI)
    add_float(lines, "EXACT_HALF_PI", exactmath.HALF_PI)
    add_float(lines, "EXACT_QUARTER_PI", exactmath.QUARTER_PI)
    add_float(lines, "EXACT_TAN_PI_8", exactmath.TAN_PI_8)
    add_float_list(lines, "EXACT_SIN", exactmath._SIN)
    add_float_list(lines, "EXACT_COS", exactmath._COS)
    add_float_list(lines, "EXACT_ATAN", exactmath._ATAN)


def header_body():
    lines = []
    add_rules(lines)
    add_bullet_kinds(lines)
    add_enemy_kinds(lines)
    add_waves(lines)
    add_other_modules(lines)
    return "\n".join(lines) + "\n"


def rules_hash():
    return hashlib.sha256(header_body().encode("utf-8")).hexdigest()


def header_text():
    body = header_body()
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    lines = [
        "// python -m training build-sim 產生的，不要手改",
        "// 小數用 hex float，跟 Python 每個 bit 都一樣",
        "#ifndef RULES_GEN_H",
        "#define RULES_GEN_H",
        "",
        "#include <stdint.h>",
        "",
        "// 下面內容的 sha256，載入 library 時會比對",
        'const char* const RULES_HASH = "%s";' % digest,
    ]
    return "\n".join(lines) + "\n" + body + "\n#endif\n"


def cpp_files():
    names = []
    for name in os.listdir(HERE):
        if name.endswith(".cpp"):
            names.append(name)
    names.sort()
    paths = []
    for name in names:
        paths.append(os.path.join(HERE, name))
    return paths


def newest_source_time():
    newest = 0.0
    for name in os.listdir(HERE):
        if name.endswith(".cpp") or name.endswith(".h"):
            t = os.path.getmtime(os.path.join(HERE, name))
            if t > newest:
                newest = t
    return newest


def find_compiler():
    cxx = os.environ.get("SHMUP_CXX")
    if cxx:
        return [cxx]
    for name in ("c++", "g++"):
        if shutil.which(name):
            return [name]
    raise RuntimeError("C++ compiler not found. Run: sudo apt install build-essential "
                       "(or set SHMUP_CXX to a compiler).")


def extra_flags():
    return shlex.split(os.environ.get("SHMUP_CXX_FLAGS", ""))


def compiler_version(cxx):
    result = subprocess.run(cxx + ["--version"], capture_output=True, text=True, check=True)
    return result.stdout.splitlines()[0].strip()


def build_library():
    cxx = find_compiler()
    version = compiler_version(cxx)
    f = open(HEADER, "w", encoding="utf-8")
    f.write(header_text())
    f.close()
    # 先編到暫存檔再改名，可能有別的 process 在用
    tmp = os.path.join(HERE, TMP_NAME + ".so")
    cmd = cxx + FLAGS + extra_flags() + ["-o", tmp] + cpp_files()
    print(" ".join(cmd), flush=True)
    result = subprocess.run(cmd)
    if result.returncode != 0:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise RuntimeError("the C++ compiler failed (exit code %d)." % result.returncode)
    os.replace(tmp, LIB_PATH)
    return LIB_PATH, version
