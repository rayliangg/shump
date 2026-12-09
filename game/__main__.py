"""Play the game: python -m game

    python -m game                    play yourself (A on the title screen: watch PPO play; TAB toggles the autopilot)
    python -m game --autopilot        watch the PPO autopilot play (uses training/models/ppo/checkpoints/ppo_ep5000.zip)

Run it from the project folder.
"""
import argparse

from game.paths import DEFAULT_MODEL


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m game", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--autopilot", action="store_true", help="start with the PPO autopilot playing")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="model the autopilot uses")
    ap.add_argument("--seed", type=int, default=None, help="use this fixed seed for every game")
    ap.add_argument("--speed", type=int, default=1,
                    help="simulation steps per screen frame while the autopilot plays (to speed up)")
    args = ap.parse_args(argv)

    from game.pygame_ui.app import App          # --help 不用載入 pygame
    app = App(args.autopilot, args.model, args.seed, args.speed)
    app.run()


if __name__ == "__main__":
    main()
