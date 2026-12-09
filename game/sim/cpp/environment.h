// 時間上限在 Python 那邊算
#ifndef ENV_H
#define ENV_H

#include <stdint.h>

#include "world.h"

void env_reset(World& w, uint32_t seed, float* obs_out);

// info_out：hp_lost、score、stage、cleared
int env_step(World& w, int action, float* obs_out, double* reward_out, int64_t* info_out);

#endif
