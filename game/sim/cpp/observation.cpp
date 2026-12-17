// 照 training/observation.py 翻的，先用 double 算完再轉 float32
#include <algorithm>
#include <vector>

#include "exactmath.h"
#include "observation.h"
#include "rules_gen.h"

struct Scored {
    double d2;
    int index;
};

// 距離一樣就比 index，順序才會跟 Python 一樣
static bool closer(const Scored& a, const Scored& b) {
    if (a.d2 != b.d2) {
        return a.d2 < b.d2;
    }
    return a.index < b.index;
}

static void add_scored(std::vector<Scored>& scored, double dx, double dy, int index) {
    Scored s;
    s.d2 = dx * dx + dy * dy;
    s.index = index;
    scored.push_back(s);
}

static void mark(double* o, int64_t gx, int64_t gy, double weight) {
    if (0 <= gx && gx < FEAT_GRID && 0 <= gy && gy < FEAT_GRID) {
        int64_t k = FEAT_OFF_GRID + gy * FEAT_GRID + gx;
        if (weight > o[k]) {
            o[k] = weight;
        }
    }
}

static void danger_grid(World& w, double px, double py, double* o) {
    double half = (double) FEAT_GRID / 2.0;
    for (Bullet& b : w.bullets) {
        if (!b.alive) {
            continue;
        }
        for (int l = 0; l < FEAT_LOOKAHEAD_FRAMES_LEN; l++) {
            double t = (double) FEAT_LOOKAHEAD_FRAMES[l];
            double weight = FEAT_LOOKAHEAD_WEIGHT[l];
            int64_t gx = floor_to_int((b.x + b.vx * t - px) / FEAT_CELL + half);
            int64_t gy = floor_to_int((b.y + b.vy * t - py) / FEAT_CELL + half);
            mark(o, gx, gy, weight);
        }
    }
    for (Enemy& e : w.enemies) {
        if (!e.alive) {
            continue;
        }
        double r = e.radius * R_ENEMY_CONTACT_SCALE;
        int64_t x0 = floor_to_int((e.x - r - px) / FEAT_CELL + half);
        int64_t x1 = floor_to_int((e.x + r - px) / FEAT_CELL + half);
        int64_t y0 = floor_to_int((e.y - r - py) / FEAT_CELL + half);
        int64_t y1 = floor_to_int((e.y + r - py) / FEAT_CELL + half);
        if (x1 < 0 || y1 < 0 || x0 >= FEAT_GRID || y0 >= FEAT_GRID) {
            continue;
        }
        for (int64_t gy = max_int(y0, 0); gy < min_int(y1, FEAT_GRID - 1) + 1; gy++) {
            for (int64_t gx = max_int(x0, 0); gx < min_int(x1, FEAT_GRID - 1) + 1; gx++) {
                mark(o, gx, gy, 1.0);
            }
        }
    }
}

void observe(World& w, float* out) {
    double o[FEAT_OBS_DIM];
    for (int i = 0; i < FEAT_OBS_DIM; i++) {
        o[i] = 0.0;
    }
    Player& p = w.player;
    double px = p.x;
    double py = p.y;

    o[0] = px / R_WIDTH * 2 - 1;
    o[1] = py / R_HEIGHT * 2 - 1;
    o[2] = true_div(p.hp, R_PLAYER_MAX_HP);
    o[3] = true_div(p.bombs, R_PLAYER_MAX_BOMBS);
    o[4] = true_div(p.power - 1, R_PLAYER_MAX_POWER - 1);
    if (p.shield) {
        o[5] = 1.0;
    }
    o[6] = true_div(p.invuln, R_INVULN_FRAMES);

    std::vector<Scored> scored;
    for (int i = 0; i < (int) w.bullets.size(); i++) {
        if (w.bullets[i].alive) {
            add_scored(scored, w.bullets[i].x - px, w.bullets[i].y - py, i);
        }
    }
    std::sort(scored.begin(), scored.end(), closer);
    int64_t j = FEAT_OFF_BULLETS;
    for (int i = 0; i < (int) scored.size() && i < FEAT_N_BULLETS; i++) {
        Bullet& b = w.bullets[scored[i].index];
        o[j] = (b.x - px) / FEAT_POS_X;
        o[j + 1] = (b.y - py) / FEAT_POS_Y;
        o[j + 2] = b.vx / FEAT_VEL;
        o[j + 3] = b.vy / FEAT_VEL;
        o[j + 4] = b.r / 10.0;
        j += 5;
    }

    scored.clear();
    for (int i = 0; i < (int) w.enemies.size(); i++) {
        if (w.enemies[i].alive) {
            add_scored(scored, w.enemies[i].x - px, w.enemies[i].y - py, i);
        }
    }
    std::sort(scored.begin(), scored.end(), closer);
    j = FEAT_OFF_ENEMIES;
    for (int i = 0; i < (int) scored.size() && i < FEAT_N_ENEMIES; i++) {
        Enemy& e = w.enemies[scored[i].index];
        o[j] = (e.x - px) / FEAT_POS_X;
        o[j + 1] = (e.y - py) / FEAT_POS_Y;
        o[j + 2] = e.vx / FEAT_VEL;
        o[j + 3] = e.vy / FEAT_VEL;
        o[j + 4] = e.radius / 50.0;
        o[j + 5] = true_div(e.hp, e.max_hp);
        if (e.is_boss) {
            o[j + 6] = 1.0;
        }
        o[j + 7] = 1.0;
        j += 8;
    }

    danger_grid(w, px, py, o);

    scored.clear();
    for (int i = 0; i < (int) w.items.size(); i++) {
        if (w.items[i].alive) {
            add_scored(scored, w.items[i].x - px, w.items[i].y - py, i);
        }
    }
    std::sort(scored.begin(), scored.end(), closer);
    j = FEAT_OFF_ITEMS;
    for (int i = 0; i < (int) scored.size() && i < FEAT_N_ITEMS; i++) {
        Item& it = w.items[scored[i].index];
        o[j] = (it.x - px) / FEAT_POS_X;
        o[j + 1] = (it.y - py) / FEAT_POS_Y;
        o[j + 2] = (double) it.kind / 4.0;
        o[j + 3] = 1.0;
        j += 4;
    }

    // boss 照出生順序，不照距離
    j = FEAT_OFF_BOSS;
    int bosses = 0;
    for (Enemy& e : w.enemies) {
        if (!(e.is_boss && e.alive)) {
            continue;
        }
        if (bosses >= FEAT_N_BOSSES) {
            break;
        }
        bosses++;
        o[j] = 1.0;
        o[j + 1] = (e.x - px) / FEAT_POS_X;
        o[j + 2] = (e.y - py) / FEAT_POS_Y;
        o[j + 3] = true_div(e.hp, e.max_hp);
        if (e.rage) {
            o[j + 4] = 1.0;
        }
        j += 5;
    }

    if (w.player.power > 1) {
        o[FEAT_OFF_POWER_TIMER] = true_div(w.player.power_timer, R_POWER_DECAY_FRAMES);
    }

    for (int i = 0; i < FEAT_OBS_DIM; i++) {
        out[i] = (float) o[i];
    }
}
