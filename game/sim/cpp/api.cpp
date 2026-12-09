// 給 ctypes 用的，sim_new 完要 sim_free
#include <stddef.h>
#include <stdint.h>

#include <vector>

#include "environment.h"
#include "exactmath.h"
#include "rules_gen.h"
#include "world.h"

extern "C" {

const char* sim_rules_hash() {
    return RULES_HASH;
}

World* sim_new() {
    return new World();
}

void sim_free(World* w) {
    delete w;
}

// seed 已經先 mod 2^32
void sim_reset(World* w, uint32_t seed, float* obs_out) {
    env_reset(*w, seed, obs_out);
}

// action 不合法回傳 -1
int sim_step(World* w, int action, float* obs_out, double* reward_out, int64_t* info_out) {
    return env_step(*w, action, obs_out, reward_out, info_out);
}

void sim_debug_set_hp(World* w, int64_t hp) {
    w->player.hp = hp;
}

// 順序要跟 check.py 的 state_vector、check_js.js 的 stateVector 一樣
int64_t sim_debug_state(World* w, double* out, int64_t cap) {
    std::vector<double> v;
    Player& p = w->player;
    v.push_back((double)w->rng.state);
    v.push_back((double)w->stage);
    v.push_back((double)w->stage_frame);
    v.push_back((double)w->score);
    v.push_back((double)w->cancel_score);
    v.push_back((double)w->done);
    v.push_back((double)w->cleared);
    v.push_back((double)w->director.state);
    v.push_back((double)w->director.wave_timer);
    v.push_back((double)w->director.warn_timer);
    v.push_back((double)w->director.late_done);
    v.push_back(p.x);
    v.push_back(p.y);
    v.push_back((double)p.hp);
    v.push_back((double)p.bombs);
    v.push_back((double)p.power);
    v.push_back((double)p.shield);
    v.push_back((double)p.invuln);
    v.push_back((double)p.fire_cooldown);
    v.push_back((double)p.power_timer);
    v.push_back((double)w->enemies.size());
    v.push_back((double)w->bullets.size());
    v.push_back((double)w->shots.size());
    v.push_back((double)w->items.size());
    for (size_t i = 0; i < w->enemies.size(); i++) {
        Enemy& e = w->enemies[i];
        double values[] = {(double)e.kind, e.x, e.y, e.vx, e.vy, (double)e.hp, (double)e.max_hp,
                           e.radius, (double)e.score, e.drop, (double)e.age, (double)e.alive,
                           (double)e.state, (double)e.timer, (double)e.fire_timer, (double)e.alt_timer,
                           e.home_x, e.amp, e.phase, e.target_y, (double)e.is_boss,
                           (double)e.phase_index, (double)e.phase_timer, (double)e.rage};
        for (int k = 0; k < 24; k++) {
            v.push_back(values[k]);
        }
    }
    for (size_t i = 0; i < w->bullets.size(); i++) {
        Bullet& b = w->bullets[i];
        double values[] = {b.x, b.y, b.vx, b.vy, b.r, (double)b.grazed, (double)b.alive};
        for (int k = 0; k < 7; k++) {
            v.push_back(values[k]);
        }
    }
    for (size_t i = 0; i < w->shots.size(); i++) {
        Shot& s = w->shots[i];
        double values[] = {s.x, s.y, s.vx, s.vy, (double)s.alive};
        for (int k = 0; k < 5; k++) {
            v.push_back(values[k]);
        }
    }
    for (size_t i = 0; i < w->items.size(); i++) {
        Item& it = w->items[i];
        double values[] = {it.x, it.y, it.vy, (double)it.kind, (double)it.magnet, (double)it.alive};
        for (int k = 0; k < 6; k++) {
            v.push_back(values[k]);
        }
    }
    int64_t n = (int64_t)v.size();
    for (int64_t i = 0; i < n && i < cap; i++) {
        out[i] = v[i];
    }
    return n;
}

void sim_debug_math(int which, const double* a, const double* b, int64_t n, double* out) {
    for (int64_t i = 0; i < n; i++) {
        if (which == 0) {
            out[i] = exact_sin(a[i]);
        } else if (which == 1) {
            out[i] = exact_cos(a[i]);
        } else {
            out[i] = exact_atan2(a[i], b[i]);
        }
    }
}

}
