#ifndef DIRECTOR_H
#define DIRECTOR_H

#include <stdint.h>

#include "enemies.h"

struct World;

const int IDLE = 0;
const int WARNING = 1;
const int BOSS_FIGHT = 2;

struct Director {
    int state;
    int64_t wave_timer;
    int64_t warn_timer;
    bool late_done;

    void reset();
    void update(World& w);
    Enemy spawn_boss(World& w, int kind, double x);
    void spawn_adds(World& w, const int* kinds, int start, int end, int gap);
    void boss_defeated();
    void spawn_wave(World& w);

    void scout_line(World& w);
    void scout_vee(World& w);
    void weavers(World& w);
    void divers(World& w);
    void meteors(World& w);
    void gunship(World& w);
};

#endif
