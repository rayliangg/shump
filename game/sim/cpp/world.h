#ifndef WORLD_H
#define WORLD_H

#include <stdint.h>
#include <vector>

#include "director.h"
#include "enemies.h"
#include "entities.h"
#include "rng.h"

// 只記算 reward 要用的
const int EV_EXPLODE = 1;
const int EV_HIT = 2;
const int EV_SHIELD = 4;
const int EV_BOMB = 5;
const int EV_PICKUP = 8;

// v1 是敵人種類，撿道具時是道具種類
struct Event {
    int type;
    int64_t v1;
};

struct World {
    Rng rng;
    Player player;
    std::vector<Enemy> enemies;
    std::vector<Bullet> bullets;
    std::vector<Shot> shots;
    std::vector<Item> items;
    Director director;
    std::vector<Event> events;
    int64_t stage;
    int64_t stage_frame;
    int64_t score;
    int64_t cancel_score;            // 消彈的分數，不算 reward
    bool done;
    bool cleared;

    World();
    void reset(uint32_t seed);

    double difficulty();
    double stage_factor(const double* table, int64_t table_len);
    double fire_rate();
    int64_t stage_hp(int64_t base);
    double bullet_speed();

    void emit(int type, int64_t v1 = 0);
    int64_t step(int64_t dx, int64_t dy, bool bomb);

    void shots_vs_enemies();
    void damage_enemy(int i, int64_t amount);
    void boss_phase_change(int i, int64_t phase, bool timed_out);
    bool last_stage_boss(int gone);
    void all_clear();
    void next_stage();
    int64_t player_collisions();
    int64_t hit_player();
    void use_bomb();
    void cancel_bullets(bool use_radius, double radius);
    void pickups();
    int64_t pick_item_kind();
    void remove_dead();
};

#endif
