// 不要在這裡 push 到 w.enemies，Enemy& e 會壞掉
#include "enemies.h"
#include "exactmath.h"
#include "world.h"

bool Enemy::damageable() {
    return y > 10;
}

Enemy make_enemy(int kind, double x, double y, double vx, double vy, int64_t hp) {
    Enemy e;
    e.kind = kind;
    e.x = x;
    e.y = y;
    e.vx = vx;
    e.vy = vy;
    e.hp = hp;
    e.max_hp = hp;
    e.radius = ENEMY_RADIUS[kind];
    e.score = ENEMY_SCORE[kind];
    e.drop = ENEMY_DROP[kind];
    e.age = 0;
    e.alive = true;
    e.state = 0;
    e.timer = 0;
    e.fire_timer = 60;
    e.alt_timer = 60;
    e.home_x = x;
    e.amp = 0.0;
    e.phase = 0.0;
    e.target_y = 0.0;
    e.is_boss = ENEMY_IS_BOSS[kind];
    e.phase_index = 0;
    e.phase_timer = 0;
    e.rage = false;
    return e;
}

int64_t interval(int64_t base, double difficulty) {
    return max_int(4, floor_to_int((double) base / difficulty));
}

double boss_fire_rate(World& w) {
    return R_BOSS_FIRE_RATE[min_int(w.stage, R_BOSS_FIRE_RATE_LEN) - 1];
}

static bool offscreen(Enemy& e) {
    double margin = 60.0;
    return (e.y > R_HEIGHT + margin || e.y < -margin - 40 || e.x < -margin || e.x > R_WIDTH + margin);
}

double aim_angle(double x, double y, Player& target) {
    return exact_atan2(target.y - y, target.x - x);
}

void single(std::vector<Bullet>& out, double x, double y, double angle, double speed, int kind) {
    out.push_back(make_bullet(x, y, exact_cos(angle) * speed, exact_sin(angle) * speed, kind));
}

void fan(std::vector<Bullet>& out, double x, double y, double angle, double speed, int64_t count,
         double spread, int kind) {
    double start = angle - spread / 2;
    double step = spread / (double) (count - 1);
    for (int64_t i = 0; i < count; i++) {
        single(out, x, y, start + step * (double) i, speed, kind);
    }
}

void ring(std::vector<Bullet>& out, double x, double y, int64_t count, double speed, double offset, int kind) {
    double step = ENEMIES_TAU / (double) count;
    for (int64_t i = 0; i < count; i++) {
        single(out, x, y, offset + step * (double) i, speed, kind);
    }
}

static void update_scout(World& w, int i) {
    Enemy& e = w.enemies[i];
    e.x += e.vx;
    e.y += e.vy;
    if (e.y > 0) {
        e.fire_timer -= 1;
        if (e.fire_timer <= 0) {
            double a = aim_angle(e.x, e.y, w.player);
            single(w.bullets, e.x, e.y, a, 3.0 * w.bullet_speed());
            e.fire_timer = interval(90, w.fire_rate());
        }
    }
    if (e.y > R_HEIGHT + 40) {
        e.alive = false;
    }
}

static void update_weaver(World& w, int i) {
    Enemy& e = w.enemies[i];
    double new_x = e.home_x + e.amp * exact_sin((double) e.age * 0.03 + e.phase);
    e.vx = new_x - e.x;
    e.x = new_x;
    e.y += e.vy;
    if (e.y > 0) {
        e.fire_timer -= 1;
        if (e.fire_timer <= 0) {
            fan(w.bullets, e.x, e.y, ENEMIES_HALF_PI, 2.6 * w.bullet_speed(), 3, 0.5);
            e.fire_timer = interval(110, w.fire_rate());
        }
    }
    if (e.y > R_HEIGHT + 40) {
        e.alive = false;
    }
}

static void update_diver(World& w, int i) {
    Enemy& e = w.enemies[i];
    if (e.state == 0) {
        e.y += e.vy;
        if (e.y >= e.target_y) {
            e.state = 1;
            e.timer = 35;
            e.vy = 0.0;
        }
    } else if (e.state == 1) {
        e.timer -= 1;
        if (e.timer <= 0) {
            double a = aim_angle(e.x, e.y, w.player);
            double speed = 7.5 * w.bullet_speed();
            e.vx = exact_cos(a) * speed;
            e.vy = exact_sin(a) * speed;
            e.state = 2;
        }
    } else {
        e.x += e.vx;
        e.y += e.vy;
        if (offscreen(e)) {
            e.alive = false;
        }
    }
}

static void update_gunship(World& w, int i) {
    Enemy& e = w.enemies[i];
    if (e.state == 0) {
        e.y += e.vy;
        if (e.y >= e.target_y) {
            e.state = 1;
            e.timer = 300;
            e.vy = 0.0;
        }
    } else if (e.state == 1) {
        e.vx = exact_sin((double) e.age * 0.02) * 0.8;
        e.x += e.vx;
        e.fire_timer -= 1;
        if (e.fire_timer <= 0) {
            ring(w.bullets, e.x, e.y, 10, 2.2 * w.bullet_speed(), (double) e.age * 0.05);
            e.fire_timer = interval(80, w.fire_rate());
        }
        e.alt_timer -= 1;
        if (e.alt_timer <= 0) {
            double a = aim_angle(e.x, e.y, w.player);
            single(w.bullets, e.x, e.y, a, 5.5 * w.bullet_speed(), BULLET_LASER);
            e.alt_timer = interval(55, w.fire_rate());
        }
        e.timer -= 1;
        if (e.timer <= 0) {
            e.state = 2;
            e.vx = 0.0;
            e.vy = -1.2;
        }
    } else {
        e.y += e.vy;
        if (e.y < -60) {
            e.alive = false;
        }
    }
}

static void update_meteor(World& w, int i) {
    Enemy& e = w.enemies[i];
    e.x += e.vx;
    e.y += e.vy;
    if (offscreen(e)) {
        e.alive = false;
    }
}

static void sway(Enemy& e, double center, double amp, double speed) {
    e.phase += speed;
    double new_x = center + amp * exact_sin(e.phase);
    e.vx = new_x - e.x;
    e.x = new_x;
}

static bool boss_phases(World& w, int i) {
    Enemy& e = w.enemies[i];
    if (e.state == 0) {
        e.y += 1.5;
        if (e.y >= e.target_y) {
            e.state = 1;
        }
        return false;
    }
    e.phase_timer += 1;
    double frac = true_div(e.hp, e.max_hp);
    int64_t phase;
    if (frac > R_PHASE_THRESHOLDS[0]) {
        phase = 0;
    } else if (frac > R_PHASE_THRESHOLDS[1]) {
        phase = 1;
    } else {
        phase = 2;
    }
    if (phase != e.phase_index) {
        w.boss_phase_change(i, phase, false);
    } else if (e.phase_index < 2 && e.phase_timer >= R_BOSS_PHASE_TIME) {
        e.hp = floor_to_int((double) e.max_hp * R_PHASE_THRESHOLDS[e.phase_index]);
        w.boss_phase_change(i, e.phase_index + 1, true);
    }
    e.fire_timer -= 1;
    e.alt_timer -= 1;
    return true;
}

static void update_warden(World& w, int i) {
    if (!boss_phases(w, i)) {
        return;
    }
    Enemy& e = w.enemies[i];
    sway(e, true_div(R_WIDTH, 2), 140, 0.012);
    double bs = w.bullet_speed();
    double d = boss_fire_rate(w);
    if (e.phase_index == 0) {
        if (e.fire_timer <= 0) {
            double a = aim_angle(e.x, e.y, w.player);
            fan(w.bullets, e.x, e.y + 30, a, 3.4 * bs, 5, 0.6);
            e.fire_timer = interval(50, d);
        }
        if (e.alt_timer <= 0) {
            ring(w.bullets, e.x, e.y, 20, 1.9 * bs, e.amp, BULLET_BIG);
            e.amp += 0.3;
            e.alt_timer = interval(130, d);
        }
    } else if (e.phase_index == 1) {
        if (e.fire_timer <= 0) {
            single(w.bullets, e.x, e.y, e.amp, 2.5 * bs);
            single(w.bullets, e.x, e.y, e.amp + MATH_PI, 2.5 * bs);
            e.amp += 0.22;
            e.fire_timer = 5;
        }
        if (e.alt_timer <= 0) {
            double a = aim_angle(e.x, e.y, w.player);
            fan(w.bullets, e.x, e.y + 30, a, 6.0 * bs, 3, 0.25, BULLET_LASER);
            e.alt_timer = interval(90, d);
        }
    } else {
        if (e.fire_timer <= 0) {
            ring(w.bullets, e.x, e.y, 24, 2.4 * bs, e.amp);
            e.amp += 0.13;
            e.fire_timer = interval(30, d);
        }
        if (e.alt_timer <= 0) {
            double a = aim_angle(e.x, e.y, w.player);
            single(w.bullets, e.x, e.y + 30, a, 4.2 * bs);
            e.alt_timer = 10;
        }
    }
}

static void update_fang(World& w, int i) {
    if (!boss_phases(w, i)) {
        return;
    }
    Enemy& e = w.enemies[i];
    double bs = w.bullet_speed() * R_FANG_BULLET_SCALE;
    double d = boss_fire_rate(w);
    if (e.rage) {
        d = d * R_RAGE_SPEEDUP;
    }
    double side = 1.0;
    if (e.home_x < true_div(R_WIDTH, 2)) {
        side = -1.0;
    }
    if (e.phase_index < 2) {
        sway(e, e.home_x, 80, 0.02);
    } else {
        double target = min_double(max_double(w.player.x + side * 60, R_FANG_RUSH_MARGIN),
                                   (double) R_WIDTH - R_FANG_RUSH_MARGIN);
        e.vx = min_double(max_double(target - e.x, -3.0), 3.0);
        e.x += e.vx;
    }
    if (e.phase_index == 0) {
        if (e.fire_timer <= 0) {
            for (int gun = -1; gun <= 1; gun += 2) {
                double gx = e.x + (double) (gun * 50);
                double gy = e.y + 20;
                double a = aim_angle(gx, gy, w.player);
                fan(w.bullets, gx, gy, a, 5.5 * bs, 3, 0.2, BULLET_LASER);
            }
            e.fire_timer = interval(30, d);
        }
        if (e.alt_timer <= 0) {
            ring(w.bullets, e.x, e.y, 12, 2.0 * bs, e.amp);
            e.amp += 0.25;
            e.alt_timer = interval(60, d);
        }
    } else if (e.phase_index == 1) {
        if (e.fire_timer <= 0) {
            for (int k = 0; k < 4; k++) {
                single(w.bullets, e.x, e.y, e.amp + (double) k * ENEMIES_HALF_PI, 2.6 * bs);
                single(w.bullets, e.x, e.y, -e.amp + (double) k * ENEMIES_HALF_PI + 0.4, 2.2 * bs);
            }
            e.amp += 0.17;
            e.fire_timer = interval(24, d);
        }
    } else {
        if (e.fire_timer <= 0) {
            ring(w.bullets, e.x, e.y, 18, 2.0 * bs, e.amp, BULLET_BIG);
            e.amp += 0.17;
            e.fire_timer = interval(45, d);
        }
        if (e.alt_timer <= 0) {
            double a = aim_angle(e.x, e.y, w.player);
            single(w.bullets, e.x, e.y + 30, a, 4.4 * bs);
            e.alt_timer = R_FANG_RUSH_SHOT_INTERVAL;
        }
    }
}

static void update_dreadnought(World& w, int i) {
    if (!boss_phases(w, i)) {
        return;
    }
    Enemy& e = w.enemies[i];
    double bs = w.bullet_speed();
    double d = boss_fire_rate(w);
    if (e.phase_index < 2) {
        sway(e, true_div(R_WIDTH, 2), 120, 0.015);
    } else {
        sway(e, true_div(R_WIDTH, 2), 160, 0.025);
    }
    if (e.phase_index == 0) {
        if (e.fire_timer <= 0) {
            if (e.amp != 0.0) {
                e.amp = 0.0;
            } else {
                e.amp = 1.0;
            }
            fan(w.bullets, e.x, e.y + 30, ENEMIES_HALF_PI + e.amp * 0.12, 2.4 * bs, 11, 2.4);
            e.fire_timer = interval(40, d);
        }
        if (e.alt_timer <= 0) {
            double a = aim_angle(e.x, e.y, w.player);
            fan(w.bullets, e.x, e.y + 30, a, 5.5 * bs, 3, 0.3, BULLET_LASER);
            e.alt_timer = interval(70, d);
        }
    } else if (e.phase_index == 1) {
        if (e.fire_timer <= 0) {
            ring(w.bullets, e.x, e.y, 16, 2.3 * bs, e.amp);
            ring(w.bullets, e.x, e.y, 16, 1.9 * bs, -e.amp);
            e.amp += 0.22;
            e.fire_timer = interval(36, d);
        }
    } else {
        if (e.fire_timer <= 0) {
            ring(w.bullets, e.x, e.y, 16, 2.0 * bs, e.amp, BULLET_BIG);
            e.amp += 0.2;
            e.fire_timer = interval(40, d);
        }
        if (e.alt_timer <= 0) {
            double a = aim_angle(e.x, e.y, w.player);
            fan(w.bullets, e.x, e.y + 30, a, 4.0 * bs, 5, 0.5);
            e.alt_timer = interval(28, d);
        }
    }
}

void update_enemy(World& w, int i) {
    Enemy& e = w.enemies[i];
    e.age += 1;
    int k = e.kind;
    if (k == KIND_SCOUT) {
        update_scout(w, i);
    } else if (k == KIND_WEAVER) {
        update_weaver(w, i);
    } else if (k == KIND_DIVER) {
        update_diver(w, i);
    } else if (k == KIND_GUNSHIP) {
        update_gunship(w, i);
    } else if (k == KIND_METEOR_BIG || k == KIND_METEOR_MEDIUM || k == KIND_METEOR_SMALL) {
        update_meteor(w, i);
    } else if (k == KIND_BOSS_WARDEN) {
        update_warden(w, i);
    } else if (k == KIND_BOSS_FANG) {
        update_fang(w, i);
    } else if (k == KIND_BOSS_DREADNOUGHT) {
        update_dreadnought(w, i);
    }
}
