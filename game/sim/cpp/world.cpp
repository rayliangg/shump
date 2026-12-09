// 迴圈裡會 push_back 到 enemies，所以都用 index，之前拿的 reference 不能再用
#include "exactmath.h"
#include "world.h"

World::World() {
    reset(0);
}

void World::reset(uint32_t seed) {
    rng.seed(seed);
    player.reset();
    enemies.clear();
    bullets.clear();
    shots.clear();
    items.clear();
    director.reset();
    events.clear();
    stage = 1;
    stage_frame = 0;
    score = 0;
    cancel_score = 0;
    done = false;
    cleared = false;
}

double World::difficulty() {
    double progress = min_double(true_div(stage_frame, R_BOSS_TIME), 1.0);
    return R_DIFFICULTY_SCALE * (1.0 + R_DIFFICULTY_IN_STAGE * progress);
}

double World::stage_factor(const double* table, int64_t table_len) {
    return table[min_int(stage, table_len) - 1];
}

double World::fire_rate() {
    return difficulty() * stage_factor(R_STAGE_BULLET_DENSITY, R_STAGE_BULLET_DENSITY_LEN);
}

// 小數照機率進位，整數不抽亂數
int64_t World::stage_hp(int64_t base) {
    double hp = (double) base * stage_factor(R_STAGE_ENEMY_HP, R_STAGE_ENEMY_HP_LEN);
    int64_t whole = floor_to_int(hp);
    if (hp > (double) whole && rng.random() < hp - (double) whole) {
        whole += 1;
    }
    return whole;
}

double World::bullet_speed() {
    return 0.85 + 0.15 * difficulty();
}

void World::emit(int type, int64_t v1) {
    Event ev;
    ev.type = type;
    ev.v1 = v1;
    events.push_back(ev);
}

int64_t World::pick_item_kind() {
    return rng.weighted(R_ITEM_WEIGHTS, R_ITEM_WEIGHTS_LEN);
}

int64_t World::step(int64_t dx, int64_t dy, bool bomb) {
    if (done) {
        return 0;
    }
    events.clear();
    stage_frame += 1;
    Player& p = player;

    p.move(dx, dy);
    if (bomb && p.bombs > 0) {       // 先移動再放炸彈
        use_bomb();
    }
    if (p.invuln > 0) {
        p.invuln -= 1;
    }
    if (p.power > 1) {
        p.power_timer += 1;
        if (p.power_timer >= R_POWER_DECAY_FRAMES) {
            p.power -= 1;
            p.power_timer = 0;
        }
    } else {
        p.power_timer = 0;
    }
    p.fire_cooldown -= 1;
    if (p.fire_cooldown <= 0) {
        p.add_shots(shots);
        p.fire_cooldown = R_FIRE_INTERVAL;
    }

    director.update(*this);
    // n 先存起來，新加的這輪不跑
    int n = (int) enemies.size();
    for (int i = 0; i < n; i++) {
        if (enemies[i].alive) {
            update_enemy(*this, i);
        }
    }
    for (Shot& s : shots) {
        s.update();
    }
    for (Bullet& b : bullets) {
        b.update();
    }
    for (Item& it : items) {
        it.update(p);
    }

    shots_vs_enemies();
    int64_t lost = player_collisions();
    pickups();

    remove_dead();
    if (p.hp <= 0) {
        done = true;
    }
    return lost;
}

void World::remove_dead() {
    int keep = 0;
    for (int i = 0; i < (int) enemies.size(); i++) {
        if (enemies[i].alive) {
            enemies[keep] = enemies[i];
            keep++;
        }
    }
    enemies.resize(keep);

    keep = 0;
    for (int i = 0; i < (int) bullets.size(); i++) {
        if (bullets[i].alive) {
            bullets[keep] = bullets[i];
            keep++;
        }
    }
    bullets.resize(keep);

    keep = 0;
    for (int i = 0; i < (int) shots.size(); i++) {
        if (shots[i].alive) {
            shots[keep] = shots[i];
            keep++;
        }
    }
    shots.resize(keep);

    keep = 0;
    for (int i = 0; i < (int) items.size(); i++) {
        if (items[i].alive) {
            items[keep] = items[i];
            keep++;
        }
    }
    items.resize(keep);
}

void World::shots_vs_enemies() {
    for (int si = 0; si < (int) shots.size(); si++) {
        if (!shots[si].alive) {
            continue;
        }
        // 每圈重讀 size，剛裂開的隕石也要跑到
        for (int ei = 0; ei < (int) enemies.size(); ei++) {
            if (!enemies[ei].alive || !enemies[ei].damageable()) {
                continue;
            }
            double dx = enemies[ei].x - shots[si].x;
            double dy = enemies[ei].y - shots[si].y;
            double rr = enemies[ei].radius + R_SHOT_RADIUS;
            if (dx * dx + dy * dy < rr * rr) {
                shots[si].alive = false;
                damage_enemy(ei, R_SHOT_DAMAGE);
                break;
            }
        }
    }
}

void World::damage_enemy(int i, int64_t amount) {
    Enemy& e = enemies[i];
    e.hp -= amount;
    if (e.hp > 0) {
        emit(EV_HIT, e.kind);
        return;
    }
    e.alive = false;
    score += e.score;
    emit(EV_EXPLODE, e.kind);
    Enemy dead = enemies[i];
    if (dead.is_boss) {
        for (int64_t n = 0; n < R_BOSS_ITEM_DROPS; n++) {
            double x = dead.x + rng.uniform(-60, 60);
            double y = dead.y + rng.uniform(-30, 30);
            int64_t kind = pick_item_kind();
            items.push_back(make_item(x, y, kind));
        }
        cancel_bullets(false, 0.0);
        if (last_stage_boss(i)) {
            if (stage >= R_FINAL_STAGE) {
                all_clear();
            } else {
                next_stage();
            }
        }
        return;
    }
    if (dead.drop > 0 && rng.chance(dead.drop)) {
        int64_t kind = pick_item_kind();
        items.push_back(make_item(dead.x, dead.y, kind));
    }
    int child = ENEMY_SPLIT[dead.kind];
    if (child >= 0) {
        for (int side = -1; side <= 1; side += 2) {
            int64_t hp = stage_hp(ENEMY_HP[child]);
            enemies.push_back(make_enemy(child, dead.x + (double) (side * 10), dead.y,
                                         (double) side * 1.2 + dead.vx * 0.5, dead.vy, hp));
        }
    }
}

void World::boss_phase_change(int i, int64_t phase, bool timed_out) {
    Enemy& e = enemies[i];
    e.phase_index = phase;
    e.phase_timer = 0;
    e.fire_timer = 40;
    e.alt_timer = 70;
    cancel_bullets(false, 0.0);
    if (!timed_out) {
        score += R_PHASE_BONUS;
    }
}

bool World::last_stage_boss(int gone) {
    bool others = false;
    for (int j = 0; j < (int) enemies.size(); j++) {
        Enemy& o = enemies[j];
        if (j == gone || !o.alive || !o.is_boss) {
            continue;
        }
        others = true;
        if (!o.rage) {
            o.rage = true;
        }
    }
    return !others;
}

void World::all_clear() {
    cleared = true;
    score += R_CLEAR_BONUS + R_CLEAR_BONUS_PER_HP * player.hp;
    done = true;
}

void World::next_stage() {
    stage += 1;
    stage_frame = 0;
    director.boss_defeated();
}

int64_t World::player_collisions() {
    Player& p = player;
    int64_t lost = 0;
    for (Bullet& b : bullets) {
        if (!b.alive) {
            continue;
        }
        double dx = b.x - p.x;
        double dy = b.y - p.y;
        double d2 = dx * dx + dy * dy;
        double rr = R_PLAYER_RADIUS + b.r;
        if (d2 < rr * rr) {
            if (p.invuln == 0) {
                b.alive = false;
                lost += hit_player();
            }
        } else if (!b.grazed) {
            double gr = R_PLAYER_GRAZE_RADIUS + b.r;
            if (d2 < gr * gr) {
                b.grazed = true;
                score += R_GRAZE_SCORE;
            }
        }
    }
    for (int ei = 0; ei < (int) enemies.size(); ei++) {
        if (!enemies[ei].alive) {
            continue;
        }
        double dx = enemies[ei].x - p.x;
        double dy = enemies[ei].y - p.y;
        double rr = R_PLAYER_RADIUS + enemies[ei].radius * R_ENEMY_CONTACT_SCALE;
        if (dx * dx + dy * dy < rr * rr && p.invuln == 0) {
            if (!enemies[ei].is_boss) {
                damage_enemy(ei, R_CONTACT_DAMAGE_TO_ENEMY);
            }
            lost += hit_player();
        }
    }
    return lost;
}

int64_t World::hit_player() {
    Player& p = player;
    if (p.shield) {
        p.shield = false;
        p.invuln = R_SHIELD_INVULN_FRAMES;
        cancel_bullets(true, 90.0);
        emit(EV_SHIELD);
        return 0;
    }
    if (R_AUTO_BOMB && p.bombs > 0) {
        use_bomb();
        return 0;
    }
    p.hp -= 1;
    p.power = max_int(1, p.power - 1);
    p.power_timer = 0;
    p.invuln = R_INVULN_FRAMES;
    return 1;
}

void World::use_bomb() {
    Player& p = player;
    p.bombs -= 1;
    p.invuln = max_int(p.invuln, R_BOMB_INVULN_FRAMES);
    emit(EV_BOMB);
    cancel_bullets(false, 0.0);
    // 先記數量，炸出來的碎片不炸
    int n = (int) enemies.size();
    for (int i = 0; i < n; i++) {
        if (enemies[i].alive && enemies[i].damageable()) {
            damage_enemy(i, R_BOMB_DAMAGE);
        }
    }
}

void World::cancel_bullets(bool use_radius, double radius) {
    Player& p = player;
    for (Bullet& b : bullets) {
        if (!b.alive) {
            continue;
        }
        if (use_radius) {
            double dx = b.x - p.x;
            double dy = b.y - p.y;
            if (dx * dx + dy * dy > radius * radius) {
                continue;
            }
        }
        b.alive = false;
        score += R_BULLET_CANCEL_SCORE;
        cancel_score += R_BULLET_CANCEL_SCORE;
    }
}

void World::pickups() {
    Player& p = player;
    double rr = R_ITEM_PICKUP_RADIUS * R_ITEM_PICKUP_RADIUS;
    for (Item& it : items) {
        if (!it.alive) {
            continue;
        }
        double dx = it.x - p.x;
        double dy = it.y - p.y;
        if (dx * dx + dy * dy >= rr) {
            continue;
        }
        it.alive = false;
        int64_t k = it.kind;
        if (k == R_ITEM_POWER) {
            p.power_timer = 0;
            if (p.power < R_PLAYER_MAX_POWER) {
                p.power += 1;
            } else {
                score += 200;
            }
        } else if (k == R_ITEM_HEAL) {
            p.hp = min_int(p.hp + 1, R_PLAYER_MAX_HP);
        } else if (k == R_ITEM_SHIELD) {
            p.shield = true;
        } else if (k == R_ITEM_BOMB) {
            p.bombs = min_int(p.bombs + 1, R_PLAYER_MAX_BOMBS);
        } else {
            score += R_ITEM_SCORE_VALUE;
        }
        emit(EV_PICKUP, k);
    }
}
