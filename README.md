# Vertical Shmup

## What is this project

A vertical shmup, and an AI that learned to play it with reinforcement learning (PPO). Both run in the browser.

Demo: [watch the AI](https://rayliangg.github.io/shump/game/web/index.html) or [play it yourself](https://rayliangg.github.io/shump/game/web/play.html)

## Outline

1. [Results](#results)
2. [Usage](#usage)
   1. [Build the environment](#build-the-environment)
   2. [Play](#play)
   3. [Train](#train)
   4. [Monitor training](#monitor-training)
3. [Game rules](#game-rules)
4. [C++ simulator](#c-simulator)
5. [Libraries](#libraries)
6. [Technical details](#technical-details)
7. [Asset licenses](#asset-licenses)

## Results

Each model played the same 500 games. This is how many times it died in each stage, and how many games it cleared:

| Model | Stage 1 | Stage 2 | Stage 3 | Stage 4 | Stage 5 | ALL CLEAR |
|-------|--------:|--------:|--------:|--------:|--------:|----------:|
| Episode 100 | 500 | 0 | 0 | 0 | 0 | 0 (0%) |
| Episode 500 | 494 | 6 | 0 | 0 | 0 | 0 (0%) |
| Episode 2000 | 0 | 0 | 7 | 6 | 162 | 325 (65.0%) |
| Episode 5000 | 0 | 0 | 7 | 4 | 105 | 384 (76.8%) |

Models are in `training/models/ppo/checkpoints/`. The web game uses the ones in `game/web/model/`.

## Usage

### Build the environment

```bash
# 1. Install g++, make and pyenv (Ubuntu / Debian)
sudo apt update
sudo apt install -y build-essential curl git libssl-dev zlib1g-dev libbz2-dev libreadline-dev libsqlite3-dev libffi-dev liblzma-dev
curl https://pyenv.run | bash
echo 'export PATH="$HOME/.pyenv/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc

# 2. Install the packages and build the C++ simulator (only once, in the project folder)
source setup.sh

# 3. Run this in every new terminal (in the project folder)
source .venv/bin/activate

# 4. Build the C++ simulator again after you change game/sim/, training/observation.py or training/environment.py
make
```

### Play

```bash
python -m http.server 8000
```

Then open one of these pages:

- <http://localhost:8000/game/web/index.html>: watch four AIs play
- <http://localhost:8000/game/web/play.html>: play it yourself

Keys: Enter to start, arrow keys or WASD to move, X to drop a bomb, P to pause, M to mute.

### Train

```bash
# Search for hyperparameters
python -m training tune
# Train with the best ones found
python -m training train --device cuda --yaml training/models/tune/best.yml
```

Training overwrites the models in the web game. The old `training/models/ppo` folder is kept as `ppo_old_<date>`.

### Monitor training

```bash
tensorboard --logdir training/models/ppo/tensorboard
```

Then open <http://localhost:6006/>.

## Game rules

5 stages, each with about 60 seconds of enemies and then a boss. Beat the last boss to get ALL CLEAR. Bosses change attack at 66% and 33% HP, or after 30 seconds.

| Stage | Difficulty | Boss | Boss HP |
|-------|-----------:|------|--------:|
| 1 | 1.00 | WARDEN | 200 |
| 2 | 1.42 | DREADNOUGHT | 250 |
| 3 | 1.95 | TWIN FANG (two ships) | 150 each |
| 4 | 2.60 | DREADNOUGHT + 3 minions | 350 |
| 5 | 3.38 | DREADNOUGHT + 6 minions, and a Gunship at 10% boss HP | 400 |

Difficulty = enemy count × enemy HP × enemy fire rate. Each one goes up by 0.125 per stage.

| Enemy | HP (stage 1) | Behavior |
|-------|---:|----------|
| Scout | 3 | flies down and shoots at the player |
| Weaver | 4 | sways and fires a fan of 3 bullets |
| Diver | 2 | stops, aims, then rams the player |
| Gunship | 19 | fires rings and lasers, always drops an item |
| Meteor (large / medium / small) | 5 / 3 / 1 | splits into smaller meteors |

Power goes from 1 to 4, and more power means stronger shots. Pick up a POWER item to get +1. You lose 1 when you lose HP, or if you go 15 seconds without a POWER item.

## C++ simulator

There is a C++ simulator so the game runs faster. The results are exactly the same as in Python.

| | Steps per second |
|---|---:|
| Python | 2,300 |
| C++ | 108,000 (47x) |

Same 3 games on one core of an Intel Xeon 2.20GHz. Only the game, no AI running.

## Libraries

- PPO: Stable-Baselines3 1.6.2, RL Baselines3 Zoo 1.6.3, PyTorch 1.13.0
- Hyperparameter search: Optuna 3.0.3
- Environment: Gym 0.21.0, NumPy 1.23.5
- Desktop version: pygame 2.1.2
- Web version: plain JavaScript and Canvas, no libraries

## Technical details

See [TECHNICAL_DETAILS.md](TECHNICAL_DETAILS.md) for how the AI works and how it is trained.

## Asset licenses

Kenney images and sounds (CC0 1.0), KenVector Future font by Kenney (CC BY-SA 3.0), Nunito font (OFL 1.1), "Orbital Colossus" music by Matthew Pablo (CC BY 3.0). Details: `game/assets/CREDITS.txt`.
