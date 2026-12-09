"""數值都在這，改完要重跑 build-sim 和 export --rules-only
只能放數字、bool、字串、tuple、dict，不然轉不成 rules.js
"""

WIDTH = 480
HEIGHT = 720
FPS = 60

PLAYER_SPEED = 4.5
PLAYER_RADIUS = 5.0
PLAYER_GRAZE_RADIUS = 20.0
PLAYER_HALF_W = 25.0                # sprite 的一半
PLAYER_HALF_H = 19.0
PLAYER_START_Y = 640.0
PLAYER_MAX_HP = 5
PLAYER_START_BOMBS = 2
PLAYER_MAX_BOMBS = 3
PLAYER_MAX_POWER = 4
POWER_DECAY_FRAMES = 900            # 15 秒掉 1 級
INVULN_FRAMES = 90
SHIELD_INVULN_FRAMES = 60
BOMB_INVULN_FRAMES = 60
BOMB_DAMAGE = 12
AUTO_BOMB = True                    # 沒 shield、還有炸彈時被打到會自動放炸彈，不扣血
CONTACT_DAMAGE_TO_ENEMY = 5         # 撞 boss 不算
DIAGONAL = 0.7071067811865476       # 1/sqrt(2)，寫死 JS 才會一樣

FIRE_INTERVAL = 6
SHOT_SPEED = 13.0
SHOT_RADIUS = 6.0
SHOT_DAMAGE = 1

ITEM_POWER = 0
ITEM_HEAL = 1
ITEM_SHIELD = 2
ITEM_BOMB = 3
ITEM_WEIGHTS = (30, 14, 10, 8, 38)
ITEM_SCORE_VALUE = 500
ITEM_RADIUS = 12.0
ITEM_PICKUP_RADIUS = 26.0
ITEM_FALL_SPEED = 1.6
ITEM_POP_SPEED = -2.2
ITEM_MAGNET_RADIUS = 70.0
ITEM_MAGNET_SPEED = 8.0
COLLECT_LINE_Y = 180.0              # 飛過這條線道具全部吸過來

GRAZE_SCORE = 5
BULLET_CANCEL_SCORE = 10

BULLET_RADIUS = {"orb": 5.0, "big": 9.0, "laser": 4.0}
BULLET_MARGIN = 24.0

# drop 是掉道具的機率，boss 的 hp 沒用到，看 BOSS_HP
ENEMIES = {
    "scout": {"hp": 3, "radius": 18.0, "score": 100, "drop": 0.12},
    "weaver": {"hp": 4, "radius": 20.0, "score": 150, "drop": 0.18},
    "diver": {"hp": 2, "radius": 18.0, "score": 120, "drop": 0.10},
    "gunship": {"hp": 19, "radius": 26.0, "score": 500, "drop": 1.0},
    "meteor_big": {"hp": 5, "radius": 30.0, "score": 50, "drop": 0.08},
    "meteor_medium": {"hp": 3, "radius": 15.0, "score": 30, "drop": 0.05},
    "meteor_small": {"hp": 1, "radius": 9.0, "score": 10, "drop": 0.0},
    "boss_warden": {"hp": 300, "radius": 50.0, "score": 10000, "drop": 1.0, "boss": True},
    "boss_fang": {"hp": 150, "radius": 44.0, "score": 9000, "drop": 1.0, "boss": True},
    "boss_dreadnought": {"hp": 350, "radius": 50.0, "score": 15000, "drop": 1.0, "boss": True},
}
# 每關 boss 的 HP，第 3 關是一台 150
BOSS_HP = (200, 250, 150, 350, 400)
# 跟 boss 一起出來的小怪
BOSS_ADDS = (
    (),
    (),
    (),
    ("scout", "weaver", "diver"),
    ("scout", "weaver", "diver", "meteor_big", "meteor_medium", "meteor_small"),
)
# boss 快死才出來，一場一次
BOSS_LATE_ADDS = ((), (), (), (), ("gunship",))
BOSS_LATE_ADD_PERCENT = 10
BOSS_ITEM_DROPS = 8

BOSS_ORDER = ("boss_warden", "boss_dreadnought", "boss_fang", "boss_dreadnought", "boss_dreadnought")
BOSS_NAMES = {
    "boss_warden": "WARDEN",
    "boss_fang": "TWIN FANG",
    "boss_dreadnought": "DREADNOUGHT",
}
PHASE_NAMES = {
    "boss_warden": ("Aimed Fans", "Twin Spiral", "Last Stand"),
    "boss_fang": ("Crossfire", "Pinwheel", "Fang Rush"),
    "boss_dreadnought": ("Iron Curtain", "Bloom", "Judgement"),
}
PHASE_THRESHOLDS = (0.66, 0.33)     # 剩多少血進 phase 2、3
BOSS_PHASE_TIME = 1800              # 30 秒，最後一個 phase 不限時
PHASE_BONUS = 1000                  # time out 就沒有
BOSS_COUNT = {"boss_fang": 2}
TWIN_OFFSET = 110.0                 # 離畫面中間多遠
RAGE_SPEEDUP = 1.25                 # 剩一台時射速再乘這個
# boss 射速只看這個，不乘難度
BOSS_FIRE_RATE = (1.0, 1.125, 1.25, 1.375, 1.5)
FANG_BULLET_SCALE = 0.85
FANG_RUSH_SHOT_INTERVAL = 14
FANG_RUSH_MARGIN = 50.0
FINAL_STAGE = 5
CLEAR_BONUS = 20000
CLEAR_BONUS_PER_HP = 5000
ENEMY_CONTACT_SCALE = 0.8

WAVE_INTERVAL_START = 150
WAVE_INTERVAL_MIN = 25
BOSS_TIME = 3600                    # 60 秒
BOSS_WARNING_FRAMES = 150
# boss 射速不吃這個
DIFFICULTY_SCALE = 0.85
DIFFICULTY_IN_STAGE = 0.35          # 打到 boss 前慢慢加到 +35%
# 每關的 wave 頻率、小怪 HP、小怪射速
STAGE_ENEMY_COUNT = (1.0, 1.125, 1.25, 1.375, 1.5)
STAGE_ENEMY_HP = (1.0, 1.125, 1.25, 1.375, 1.5)
STAGE_BULLET_DENSITY = (1.0, 1.125, 1.25, 1.375, 1.5)
# 順序不要動，會影響抽亂數
WAVES = (
    ("scout_line", 3),
    ("scout_vee", 2),
    ("weavers", 3),
    ("divers", 2),
    ("meteors", 2),
    ("gunship", 1),
)
GUNSHIP_AFTER = 900
