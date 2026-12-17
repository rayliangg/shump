// Python 的 int 用 int64_t，float 用 double
#ifndef ENTITIES_H
#define ENTITIES_H

#include <stdint.h>
#include <vector>

struct Shot {
    double x;
    double y;
    double vx;
    double vy;
    bool alive;

    void update();
};

Shot make_shot(double x, double y, double vx, double vy);

struct Bullet {
    double x;
    double y;
    double vx;
    double vy;
    double r;
    bool grazed;
    bool alive;

    void update();
};

Bullet make_bullet(double x, double y, double vx, double vy, int kind);

struct Player {
    double x;
    double y;
    int64_t hp;
    int64_t bombs;
    int64_t power;
    bool shield;
    int64_t invuln;
    int64_t fire_cooldown;
    int64_t power_timer;

    void reset();
    void move(int64_t dx, int64_t dy);
    void add_shots(std::vector<Shot>& shots);
};

struct Item {
    double x;
    double y;
    double vy;
    int64_t kind;
    bool magnet;
    bool alive;

    void update(Player& player);
};

Item make_item(double x, double y, int64_t kind);

#endif
