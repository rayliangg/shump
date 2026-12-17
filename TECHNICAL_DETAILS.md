# Technical Details

- [Reinforcement learning](#reinforcement-learning)
- [Checking the simulators](#checking-the-simulators)
- [Project layout](#project-layout)
- [README](README.md)

## Reinforcement learning

The AI does not see the picture. About 30 times per second it reads 411 numbers and picks one of 10 actions: stay, move in 8 directions, or drop a bomb.

### Observation

| Part | Size | What each entry holds |
|------|-----:|------|
| Player | 7 | x, y, HP, bombs, power, shield, invincibility time left |
| Bullets | 48 × 5 = 240 | position (dx, dy), velocity (vx, vy), radius |
| Enemies | 8 × 8 = 64 | position (dx, dy), velocity (vx, vy), radius, HP, is it a boss, is the slot used |
| Danger grid | 9 × 9 = 81 | how dangerous each cell around the player is, from 0 to 1 |
| Items | 2 × 4 = 8 | position (dx, dy), kind, is the slot used |
| Bosses | 2 × 5 = 10 | is the slot used, position (dx, dy), HP, rage |
| Power timer | 1 | how close the power is to dropping one level, from 0 to 1 |
| **Total** | **411** | |

- Positions are relative to the player, and only the closest bullets, enemies and items are included.
- The danger grid shows enemies, and where bullets are now and in the next 0.3 seconds.

The code is in `training/observation.py`.

### Reward

| Event | Reward |
|-------|-------:|
| each step alive | +0.01 |
| pick up an item | +0.05 |
| 100 points (not from cancelled bullets) | +0.02 |
| hit a boss | +0.003 |
| defeat a boss | +1 |
| ALL CLEAR | +5 |
| lose 1 HP | -1 |
| use a bomb | -0.5 |
| shield broken | -0.3 |
| death | -1 |

### Training

PPO trains on 16 games at once and stops after 5000 episodes (games). Models are saved and tested on 10 games at episodes 100, 500, 2000 and 5000. The learning rate, clip range and entropy are lowered between 5 and 30 million steps.

The hyperparameters in `training/hyperparams/ppo.yml` came from an automatic search over the ranges in `training/search_space.py`.

### Differences from RL Zoo

Training and the search use [RL Baselines3 Zoo](https://github.com/DLR-RM/rl-baselines3-zoo) 1.6.3 without changing its code. These settings are different:

| Training | RL Zoo | This project |
|------|------|------|
| When it stops | after a number of steps | after 5000 episodes |
| Testing during training | every 25,000 steps, always the most likely action | at 4 milestones, actions picked by probability |
| Learning rate, clip range, entropy | constant (the first two can also be lowered linearly from the start) | all three lowered between 5 and 30 million steps |

| Search range | RL Zoo | This project |
|------|------|------|
| `batch_size` | 8 to 512 | 1024 to 32768 |
| `batch_size` limit | `n_steps` | `n_steps` × number of games |
| `n_steps` | 8 to 2048 | 128 to 2048 |
| `n_epochs` | 1, 5, 10, 20 | 5, 10, 20 |
| `learning_rate` | 0.00001 to 1 | 0.00001 to 0.001 |
| Network | 64×64 or 256×256 | 256×256 |

The other search ranges are the same. To search with RL Zoo's own ranges, use `python -m training tune --space stock`.

## Checking the simulators

The game logic exists in Python, C++ and JavaScript. This checks that all three match at every step (the JavaScript part needs [Node.js](https://nodejs.org)):

```bash
python -m training check-sim
```

## Project layout

```
game/                  the game: game logic, pygame version, web version, images and sounds
training/              AI training, hyperparameter search and the trained models
requirements.txt       Python packages
setup.sh               installs the Python packages, then runs make
Makefile               builds the C++ simulator
README.md              how to play and train
TECHNICAL_DETAILS.md   this file
```
