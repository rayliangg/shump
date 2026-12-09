"""用 ctypes 叫 C++ 版，兩邊結果不一樣就是 C++ 錯
注意 rules hash 只看數字，邏輯改了 .cpp 沒改它不會發現
"""
import ctypes
import os

import numpy as np

from game.sim.cpp.build import LIB_PATH, newest_source_time, rules_hash
from training.observation import OBS_DIM

INFO_LEN = 4                   # hp_lost, score, stage, cleared

_cache = {}


def problem_with(lib):
    lib.sim_rules_hash.restype = ctypes.c_char_p
    lib.sim_rules_hash.argtypes = []
    if lib.sim_rules_hash().decode() != rules_hash():
        return ("a number the C++ sim uses (game/sim/rules.py, training/observation.py, training/environment.py, "
                "game/sim/py/enemies.py or game/sim/py/exactmath.py) changed since the C++ sim was built")
    if newest_source_time() > os.path.getmtime(LIB_PATH):
        return "a .cpp / .h file in game/sim/cpp is newer than the built library"
    return ""


def set_up_functions(lib):
    # 型別要跟 api.cpp 的 int64_t、uint32_t 一樣
    lib.sim_new.restype = ctypes.c_void_p
    lib.sim_new.argtypes = []
    lib.sim_free.restype = None
    lib.sim_free.argtypes = [ctypes.c_void_p]
    lib.sim_reset.restype = None
    lib.sim_reset.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
    lib.sim_step.restype = ctypes.c_int
    lib.sim_step.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    lib.sim_debug_set_hp.restype = None
    lib.sim_debug_set_hp.argtypes = [ctypes.c_void_p, ctypes.c_int64]
    lib.sim_debug_state.restype = ctypes.c_int64
    lib.sim_debug_state.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64]
    lib.sim_debug_math.restype = None
    lib.sim_debug_math.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64,
                                   ctypes.c_void_p]


def load():
    if "lib" in _cache:
        return _cache["lib"]
    if "error" in _cache:
        raise RuntimeError(_cache["error"])
    reason = ""
    lib = None
    if not os.path.exists(LIB_PATH):
        reason = "the C++ sim is not built"
    else:
        try:
            lib = ctypes.CDLL(LIB_PATH)
        except OSError as exc:
            reason = "cannot load %s: %s" % (LIB_PATH, exc)
    if reason == "":
        reason = problem_with(lib)
    if reason != "":
        _cache["error"] = reason + " (run: python -m training build-sim)"
        raise RuntimeError(_cache["error"])
    set_up_functions(lib)
    _cache["lib"] = lib
    return lib


def available():
    try:
        load()
    except RuntimeError as exc:
        return False, str(exc)
    return True, ""


class Sim:
    def __init__(self):
        self.handle = None                       # load() 失敗時 __del__ 還是會跑
        self.lib = load()
        self.handle = self.lib.sim_new()
        self.obs = np.zeros(OBS_DIM, dtype=np.float32)
        self.reward = np.zeros(1, dtype=np.float64)
        self.info = np.zeros(INFO_LEN, dtype=np.int64)
        # C++ 直接寫進上面的 array，不能換新的
        self.obs_pointer = self.obs.ctypes.data
        self.reward_pointer = self.reward.ctypes.data
        self.info_pointer = self.info.ctypes.data

    def __del__(self):
        if self.handle is not None:
            self.lib.sim_free(self.handle)
            self.handle = None

    def reset(self, seed):
        # Python 的 Rng.seed 也只用到 mod 2^32
        self.lib.sim_reset(self.handle, int(seed) % 4294967296, self.obs_pointer)

    def step(self, action):
        # 時間上限不在這裡算
        done = self.lib.sim_step(self.handle, int(action), self.obs_pointer, self.reward_pointer,
                                 self.info_pointer)
        if done < 0:
            raise IndexError("action out of range: %r" % action)
        return done == 1

    def debug_set_hp(self, hp):
        self.lib.sim_debug_set_hp(self.handle, int(hp))

    def debug_state(self):
        out = np.zeros(4096, dtype=np.float64)
        n = self.lib.sim_debug_state(self.handle, out.ctypes.data, len(out))
        if n > len(out):                         # 放不下，再來一次
            out = np.zeros(n, dtype=np.float64)
            self.lib.sim_debug_state(self.handle, out.ctypes.data, len(out))
        return out[:n]


def debug_math(which, a, b):
    lib = load()
    a = np.ascontiguousarray(a, dtype=np.float64)
    b = np.ascontiguousarray(b, dtype=np.float64)
    out = np.zeros(len(a), dtype=np.float64)
    lib.sim_debug_math(which, a.ctypes.data, b.ctypes.data, len(a), out.ctypes.data)
    return out

