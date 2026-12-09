// 照 py/director.py 翻的，抽亂數的順序要一樣
#include "director.h"
#include "exactmath.h"
#include "world.h"

void Director::reset() {
    state = IDLE;
    wave_timer = 90;
    warn_timer = 0;
    late_done = false;
}

void Director::update(World& w) {
    if (state == IDLE) {
        if (w.stage_frame >= R_BOSS_TIME) {
            state = WARNING;
            warn_timer = R_BOSS_WARNING_FRAMES;
            return;
        }
        wave_timer -= 1;
        if (wave_timer <= 0) {
            spawn_wave(w);
            double base = max_double((double) R_WAVE_INTERVAL_MIN,
                                     (double) R_WAVE_INTERVAL_START
                                     / (w.difficulty() * w.stage_factor(R_STAGE_ENEMY_COUNT, R_STAGE_ENEMY_COUNT_LEN)));
            wave_timer = floor_to_int(base * w.rng.uniform(0.8, 1.2));
        }
    } else if (state == WARNING) {
        warn_timer -= 1;
        if (warn_timer <= 0) {
            int kind = R_BOSS_ORDER[min_int(w.stage, R_FINAL_STAGE) - 1];
            if (ENEMY_BOSS_COUNT[kind] == 2) {
                w.enemies.push_back(spawn_boss(w, kind, true_div(R_WIDTH, 2) - R_TWIN_OFFSET));
                w.enemies.push_back(spawn_boss(w, kind, true_div(R_WIDTH, 2) + R_TWIN_OFFSET));
            } else {
                w.enemies.push_back(spawn_boss(w, kind, true_div(R_WIDTH, 2)));
            }
            state = BOSS_FIGHT;
            late_done = false;
            int s = min_int(w.stage, R_FINAL_STAGE) - 1;
            spawn_adds(w, R_BOSS_ADDS_KINDS, R_BOSS_ADDS_START[s], R_BOSS_ADDS_START[s + 1], 1);
        }
    } else if (state == BOSS_FIGHT) {
        if (!late_done) {
            for (int i = 0; i < (int) w.enemies.size(); i++) {
                const Enemy& e = w.enemies[i];
                if (e.alive && e.is_boss && e.hp * 100 <= e.max_hp * R_BOSS_LATE_ADD_PERCENT) {
                    late_done = true;
                    int s = min_int(w.stage, R_FINAL_STAGE) - 1;
                    spawn_adds(w, R_BOSS_LATE_ADDS_KINDS, R_BOSS_LATE_ADDS_START[s], R_BOSS_LATE_ADDS_START[s + 1], 2);
                    break;
                }
            }
        }
    }
}

Enemy Director::spawn_boss(World& w, int kind, double x) {
    int64_t hp = R_BOSS_HP[min_int(w.stage, R_FINAL_STAGE) - 1];
    Enemy e = make_enemy(kind, x, -60.0, 0.0, 0.0, hp);
    e.home_x = x;
    e.target_y = ENEMY_ENTRY_Y[kind];
    e.fire_timer = 40;
    e.alt_timer = 70;
    return e;
}

void Director::spawn_adds(World& w, const int* kinds, int start, int end, int gap) {
    int first = (int) w.enemies.size();
    int64_t n = end - start;
    for (int64_t i = 0; i < n; i++) {
        int kind = kinds[start + i];
        double x = true_div(R_WIDTH * (i + 1), n + gap);
        Enemy e;
        if (kind == KIND_WEAVER) {
            e = make_enemy(kind, x, -30.0, 0.0, 1.6, ENEMY_HP[kind]);
            e.amp = 70.0;
            e.fire_timer = 70;
        } else if (kind == KIND_DIVER) {
            e = make_enemy(kind, x, -30.0, 0.0, 3.0, ENEMY_HP[kind]);
            e.target_y = 150.0;
        } else if (kind == KIND_GUNSHIP) {
            e = make_enemy(kind, x, -40.0, 0.0, 1.5, ENEMY_HP[kind]);
            e.target_y = 160.0;
            e.fire_timer = 60;
            e.alt_timer = 40;
        } else if (kind == KIND_SCOUT) {
            e = make_enemy(kind, x, -30.0, 0.0, 2.2, ENEMY_HP[kind]);
            e.fire_timer = 60;
        } else {
            e = make_enemy(kind, x, -40.0, 0.0, 2.0, ENEMY_HP[kind]);
        }
        w.enemies.push_back(e);
    }
    double density = w.stage_factor(R_STAGE_BULLET_DENSITY, R_STAGE_BULLET_DENSITY_LEN);
    for (int i = first; i < (int) w.enemies.size(); i++) {
        int64_t hp = w.stage_hp(w.enemies[i].max_hp);
        w.enemies[i].hp = hp;
        w.enemies[i].max_hp = hp;
        w.enemies[i].fire_timer = floor_to_int((double) w.enemies[i].fire_timer / density);
    }
}

void Director::boss_defeated() {
    state = IDLE;
    wave_timer = 150;
}

void Director::spawn_wave(World& w) {
    bool allow_gunship = w.stage_frame > R_GUNSHIP_AFTER;
    int choices[R_WAVE_WEIGHTS_LEN];
    int64_t weights[R_WAVE_WEIGHTS_LEN];
    int n = 0;
    for (int i = 0; i < R_WAVE_WEIGHTS_LEN; i++) {
        if (i != WAVE_GUNSHIP || allow_gunship) {
            choices[n] = i;
            weights[n] = R_WAVE_WEIGHTS[i];
            n++;
        }
    }
    int first = (int) w.enemies.size();
    int wave = choices[w.rng.weighted(weights, n)];
    if (wave == WAVE_SCOUT_LINE) {
        scout_line(w);
    } else if (wave == WAVE_SCOUT_VEE) {
        scout_vee(w);
    } else if (wave == WAVE_WEAVERS) {
        weavers(w);
    } else if (wave == WAVE_DIVERS) {
        divers(w);
    } else if (wave == WAVE_METEORS) {
        meteors(w);
    } else if (wave == WAVE_GUNSHIP) {
        gunship(w);
    }
    double density = w.stage_factor(R_STAGE_BULLET_DENSITY, R_STAGE_BULLET_DENSITY_LEN);
    for (int i = first; i < (int) w.enemies.size(); i++) {
        int64_t hp = w.stage_hp(w.enemies[i].max_hp);
        w.enemies[i].hp = hp;
        w.enemies[i].max_hp = hp;
        w.enemies[i].fire_timer = floor_to_int((double) w.enemies[i].fire_timer / density);
    }
}

void Director::scout_line(World& w) {
    int64_t n = 3 + w.rng.randint(0, 2);
    double spacing = true_div(R_WIDTH, n + 1);
    for (int64_t i = 0; i < n; i++) {
        Enemy e = make_enemy(KIND_SCOUT, spacing * (double) (i + 1), -30.0 - (double) (20 * i), 0.0, 2.2,
                             ENEMY_HP[KIND_SCOUT]);
        e.fire_timer = w.rng.randint(30, 90);
        w.enemies.push_back(e);
    }
}

void Director::scout_vee(World& w) {
    double cx = w.rng.uniform(140, R_WIDTH - 140);
    for (int64_t i = -2; i < 3; i++) {
        int64_t abs_i = i;
        if (abs_i < 0) {
            abs_i = -abs_i;
        }
        Enemy e = make_enemy(KIND_SCOUT, cx + (double) (i * 45), -30.0 - (double) (abs_i * 35), 0.0, 2.4,
                             ENEMY_HP[KIND_SCOUT]);
        e.fire_timer = w.rng.randint(30, 90);
        w.enemies.push_back(e);
    }
}

void Director::weavers(World& w) {
    double amp = w.rng.uniform(50, 90);
    for (int side = -1; side <= 1; side += 2) {
        Enemy e = make_enemy(KIND_WEAVER, 0.0, -30.0, 0.0, 1.6, ENEMY_HP[KIND_WEAVER]);
        e.home_x = true_div(R_WIDTH, 2) + (double) side * w.rng.uniform(70, 150);
        e.amp = amp;
        if (side < 0) {
            e.phase = 0.0;
        } else {
            e.phase = MATH_PI;
        }
        e.x = e.home_x + amp * exact_sin(e.phase);
        e.fire_timer = w.rng.randint(40, 100);
        w.enemies.push_back(e);
    }
}

void Director::divers(World& w) {
    int64_t n = w.rng.randint(2, 3);
    for (int64_t i = 0; i < n; i++) {
        double x = w.rng.uniform(60, R_WIDTH - 60);
        Enemy e = make_enemy(KIND_DIVER, x, -30.0 - (double) (40 * i), 0.0, 3.0, ENEMY_HP[KIND_DIVER]);
        e.target_y = w.rng.uniform(70, 200);
        w.enemies.push_back(e);
    }
}

void Director::meteors(World& w) {
    int64_t n = w.rng.randint(2, 4);
    for (int64_t i = 0; i < n; i++) {
        int kind = KIND_METEOR_MEDIUM;
        if (w.rng.chance(0.4)) {
            kind = KIND_METEOR_BIG;
        }
        double x = w.rng.uniform(40, R_WIDTH - 40);
        double y = -40 - w.rng.uniform(0, 80);
        double vx = w.rng.uniform(-1.2, 1.2);
        double vy = w.rng.uniform(1.5, 3.0);
        w.enemies.push_back(make_enemy(kind, x, y, vx, vy, ENEMY_HP[kind]));
    }
}

void Director::gunship(World& w) {
    double x = w.rng.uniform(100, R_WIDTH - 100);
    Enemy e = make_enemy(KIND_GUNSHIP, x, -40.0, 0.0, 1.5, ENEMY_HP[KIND_GUNSHIP]);
    e.target_y = w.rng.uniform(110, 210);
    e.fire_timer = 60;
    e.alt_timer = 40;
    w.enemies.push_back(e);
}
