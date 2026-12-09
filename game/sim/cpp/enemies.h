#ifndef ENEMIES_H
#define ENEMIES_H

#include <stdint.h>
#include <vector>

#include "entities.h"
#include "rules_gen.h"

// world.h 會 include 這個檔，不能反過來 include
struct World;

struct Enemy {
    int kind;
    double x;
    double y;
    double vx;
    double vy;
    int64_t hp;
    int64_t max_hp;
    double radius;
    int64_t score;
    double drop;
    int64_t age;
    bool alive;
    int64_t state;
    int64_t timer;
    int64_t fire_timer;
    int64_t alt_timer;
    double home_x;
    double amp;
    double phase;
    double target_y;
    bool is_boss;
    int64_t phase_index;
    int64_t phase_timer;
    bool rage;               // 另一台 TWIN FANG 死了

    bool damageable();
};

// Python 沒給 hp 的地方傳 ENEMY_HP[kind]
Enemy make_enemy(int kind, double x, double y, double vx, double vy, int64_t hp);

int64_t interval(int64_t base, double difficulty);
double boss_fire_rate(World& w);

double aim_angle(double x, double y, Player& target);
void single(std::vector<Bullet>& out, double x, double y, double angle, double speed, int kind = BULLET_ORB);
void fan(std::vector<Bullet>& out, double x, double y, double angle, double speed, int64_t count,
         double spread, int kind = BULLET_ORB);
void ring(std::vector<Bullet>& out, double x, double y, int64_t count, double speed, double offset = 0.0,
          int kind = BULLET_ORB);

void update_enemy(World& w, int i);

#endif
