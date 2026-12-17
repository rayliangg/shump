// 照 training/environment.py 翻的，reward 要照一樣的順序加
#include "environment.h"
#include "observation.h"
#include "rules_gen.h"

void env_reset(World& w, uint32_t seed, float* obs_out) {
    w.reset(seed);
    observe(w, obs_out);
}

int env_step(World& w, int action, float* obs_out, double* reward_out, int64_t* info_out) {
    if (action < 0 || action >= FEAT_N_ACTIONS) {
        return -1;
    }
    int64_t dx = FEAT_ACTION_DX[action];
    int64_t dy = FEAT_ACTION_DY[action];
    bool bomb = FEAT_ACTION_BOMB[action] == 1;
    // 消彈的分數不算 reward
    int64_t score0 = w.score - w.cancel_score;
    double reward = ENV_REWARD_ALIVE;
    int64_t hp_lost = 0;
    for (int64_t f = 0; f < ENV_FRAME_SKIP; f++) {
        bool press_bomb = bomb && f == 0;
        hp_lost += w.step(dx, dy, press_bomb);
        for (Event& ev : w.events) {
            if (ev.type == EV_BOMB) {
                reward += ENV_REWARD_BOMB_SPENT;
            } else if (ev.type == EV_SHIELD) {
                reward += ENV_REWARD_SHIELD_LOST;
            } else if (ev.type == EV_PICKUP) {
                reward += ENV_REWARD_PICKUP;
            } else if (ev.type == EV_HIT && ENEMY_IS_BOSS[ev.v1]) {
                reward += ENV_REWARD_BOSS_HIT;
            } else if (ev.type == EV_EXPLODE && ENEMY_IS_BOSS[ev.v1]) {
                reward += ENV_REWARD_BOSS_KILL;
            }
        }
        if (w.done) {
            break;
        }
    }
    reward += ENV_REWARD_HP_LOST * (double) hp_lost + ENV_REWARD_PER_SCORE * (double) (w.score - w.cancel_score - score0);
    if (w.done) {
        if (w.player.hp <= 0) {
            reward += ENV_REWARD_DEATH;
        } else if (w.cleared) {
            reward += ENV_REWARD_CLEAR;
        }
    }
    *reward_out = reward;
    info_out[0] = hp_lost;
    info_out[1] = w.score;
    info_out[2] = w.stage;
    if (w.cleared) {
        info_out[3] = 1;
    } else {
        info_out[3] = 0;
    }
    observe(w, obs_out);
    if (w.done) {
        return 1;
    }
    return 0;
}
