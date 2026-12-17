#include <cmath>

#include "entities.h"
#include "exactmath.h"
#include "rules_gen.h"

Shot make_shot(double x, double y, double vx, double vy) {
    Shot s;
    s.x = x;
    s.y = y;
    s.vx = vx;
    s.vy = vy;
    s.alive = true;
    return s;
}

void Shot::update() {
    x += vx;
    y += vy;
    if (y < -20 || x < -20 || x > R_WIDTH + 20) {
        alive = false;
    }
}

Bullet make_bullet(double x, double y, double vx, double vy, int kind) {
    Bullet b;
    b.x = x;
    b.y = y;
    b.vx = vx;
    b.vy = vy;
    b.r = R_BULLET_RADIUS[kind];
    b.grazed = false;
    b.alive = true;
    return b;
}

void Bullet::update() {
    x += vx;
    y += vy;
    double m = R_BULLET_MARGIN;
    if (x < -m || x > R_WIDTH + m || y < -m || y > R_HEIGHT + m) {
        alive = false;
    }
}

void Player::reset() {
    x = true_div(R_WIDTH, 2);
    y = R_PLAYER_START_Y;
    hp = R_PLAYER_MAX_HP;
    bombs = R_PLAYER_START_BOMBS;
    power = 1;
    shield = false;
    invuln = 0;
    fire_cooldown = 0;
    power_timer = 0;
}

void Player::move(int64_t dx, int64_t dy) {
    double speed = R_PLAYER_SPEED;
    if (dx != 0 && dy != 0) {
        speed *= R_DIAGONAL;
    }
    x = min_double(max_double(x + (double) dx * speed, R_PLAYER_HALF_W), R_WIDTH - R_PLAYER_HALF_W);
    y = min_double(max_double(y + (double) dy * speed, R_PLAYER_HALF_H), R_HEIGHT - R_PLAYER_HALF_H);
}

void Player::add_shots(std::vector<Shot>& shots) {
    double sx = x;
    double sy = y - R_PLAYER_HALF_H;
    double s = R_SHOT_SPEED;
    if (power == 1) {
        shots.push_back(make_shot(sx, sy, 0.0, -s));
    } else if (power == 2) {
        shots.push_back(make_shot(sx - 8, sy, 0.0, -s));
        shots.push_back(make_shot(sx + 8, sy, 0.0, -s));
    } else if (power == 3) {
        shots.push_back(make_shot(sx, sy, 0.0, -s));
        shots.push_back(make_shot(sx - 6, sy, -1.6, -s));
        shots.push_back(make_shot(sx + 6, sy, 1.6, -s));
    } else {
        shots.push_back(make_shot(sx - 8, sy, 0.0, -s));
        shots.push_back(make_shot(sx + 8, sy, 0.0, -s));
        shots.push_back(make_shot(sx - 10, sy, -2.6, -s));
        shots.push_back(make_shot(sx + 10, sy, 2.6, -s));
        shots.push_back(make_shot(sx, sy - 6, 0.0, -s));
    }
}

Item make_item(double x, double y, int64_t kind) {
    Item it;
    it.x = x;
    it.y = y;
    it.kind = kind;
    it.vy = R_ITEM_POP_SPEED;
    it.magnet = false;
    it.alive = true;
    return it;
}

void Item::update(Player& player) {
    double dx = player.x - x;
    double dy = player.y - y;
    double d2 = dx * dx + dy * dy;
    if (!magnet && (player.y < R_COLLECT_LINE_Y || d2 < R_ITEM_MAGNET_RADIUS * R_ITEM_MAGNET_RADIUS)) {
        magnet = true;
    }
    if (magnet) {
        double d = std::sqrt(d2);
        if (d > 1e-6) {
            double step = min_double(R_ITEM_MAGNET_SPEED, d);
            x += dx / d * step;
            y += dy / d * step;
        }
    } else {
        vy = min_double(vy + 0.08, R_ITEM_FALL_SPEED);
        y += vy;
        if (y > R_HEIGHT + 20) {
            alive = false;
        }
    }
}
