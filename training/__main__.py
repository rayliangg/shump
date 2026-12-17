import argparse
import os
import sys

from training import RUN_DIR, SMOKE_EPISODES, SMOKE_RUN_DIR, TUNE_DIR
from training.environment import SIM_BACKENDS

USAGE = """Command line: python -m training <command>

    tune      search for good PPO hyperparameters (RL Zoo -optimize with Optuna), writes best.yml
    train     train PPO with RL Baselines3 Zoo (no window needed; --device picks CPU or GPU)
    export    export the game rules and the models for the web version
    build-sim build the C++ game sim (faster training; the Python sim stays the reference)
    check-sim check that the Python, C++ and JavaScript sims give exactly the same results (and that the web policy matches the Python one)

Add --help to any command to see all its options. Run it from the project folder.
The hyperparameters are in training/hyperparams/ppo.yml.
To play the game (or watch PPO play it in the pygame window), use python -m game.
"""


def options(args):
    values = vars(args)
    opts = {}
    for key in values:
        if key != "command":
            opts[key] = values[key]
    return opts


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m training", description=USAGE,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command")

    p = sub.add_parser("tune", help="search for good PPO hyperparameters (RL Zoo -optimize), "
                                    "then write the best ones to <tune-dir>/best.yml")
    p.add_argument("--yaml", default="",
                   help="starting hyperparameter file; the search replaces the values it samples "
                        "(default: training/hyperparams/ppo.yml)")
    p.add_argument("--space", default="large", choices=["large", "stock"],
                   help="search space: large = big minibatches (training/search_space.py), stock = RL Zoo's own")
    p.add_argument("--trials", type=int, default=50, help="how many hyperparameter sets to try")
    p.add_argument("--steps", type=int, default=1000000, help="training steps per trial")
    p.add_argument("--eval-episodes", type=int, default=5, help="test games per evaluation of a trial")
    p.add_argument("--tune-dir", default=TUNE_DIR, help="output folder (an old one is renamed, not deleted)")
    p.add_argument("--sim", default="auto", choices=SIM_BACKENDS,
                   help="game sim: auto = C++ if built and up to date, else Python")
    p.add_argument("--vec-env", default="auto", choices=["auto", "subproc", "dummy"],
                   help="subproc = one process per game, dummy = all games in one process")
    p.add_argument("--threads", type=int, default=4, help="torch threads")
    p.add_argument("--device", default="cpu", choices=["auto", "cpu", "cuda"])
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--max-steps", type=int, default=0,
                   help="cut every game after N decisions (0 = the normal limit); only for quick test runs")
    p.add_argument("--workers", type=int, default=1,
                   help="trials run at the same time, each in its own RL Zoo process sharing study.db "
                        "(one trial mostly uses one CPU core; each worker needs about 3 GB of RAM)")
    p.add_argument("--train-after", action="store_true",
                   help="when the search finishes, train with <tune-dir>/best.yml "
                        "(same as python -m training train --yaml <tune-dir>/best.yml)")

    p = sub.add_parser("train",help="train PPO with RL Zoo (stops after max_episodes in the yaml)")
    p.add_argument("--yaml", default="",
                   help="hyperparameter file in RL Zoo format (default: training/hyperparams/ppo.yml)")
    p.add_argument("--sim", default="auto", choices=SIM_BACKENDS,
                   help="game sim: auto = C++ if built and up to date, else Python")
    p.add_argument("--vec-env", default="auto", choices=["auto", "subproc", "dummy"],
                   help="subproc = one process per game, dummy = all games in one process "
                        "(auto: subproc for the Python sim, dummy for the C++ sim)")
    p.add_argument("--threads", type=int, default=4, help="torch threads")
    p.add_argument("--device", default="cpu", choices=["auto", "cpu", "cuda"],
                   help="where the network is computed: auto = the GPU if torch can use one, else the CPU "
                        "(cuda on a machine without a usable GPU also falls back to the CPU)")
    p.add_argument("--n-envs", type=int, default=0, help="games at once (0 = the value in the yaml)")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--max-steps", type=int, default=0,
                   help="cut every game after N decisions (0 = the normal limit); only for quick test runs")
    p.add_argument("--smoke", action="store_true",
                   help="short test run before the real one: %d episodes into %s, one milestone, "
                        "does not touch the real run or game/web/model, then checks the output files"
                        % (SMOKE_EPISODES, SMOKE_RUN_DIR))

    p = sub.add_parser("export", help="export the game rules and all milestone models for the web version "
                                      "(training exports the models automatically, but not the rules)")
    p.add_argument("--run-dir", default=RUN_DIR)
    p.add_argument("--rules-only", action="store_true",
                   help="export only the rules (after you change game/sim/rules.py)")

    sub.add_parser("build-sim", help="compile the C++ game sim (game/sim/cpp/*.cpp) for faster training")

    p = sub.add_parser("check-sim", help="play the same games on the Python, C++ and JavaScript sims and compare "
                                         "them bit for bit, and compare the Python and web policies "
                                         "(the JavaScript part needs Node.js)")
    p.add_argument("--steps", type=int, default=20000,
                   help="decisions in the scripted game of each seed (the two random games get a quarter each)")
    p.add_argument("--seed", type=int, default=1, help="first game seed")
    p.add_argument("--seeds", type=int, default=2, help="how many game seeds (seed, seed+1, ...)")
    p.add_argument("--strict", action="store_true",
                   help="also fail (exit code 1) when a part was skipped or the coverage is incomplete")

    args = ap.parse_args(argv)
    cmd = args.command
    if cmd is None:
        ap.print_help()
    elif cmd == "tune":
        from training.tune import run_tune
        sys.exit(run_tune(options(args)))
    elif cmd == "train":
        from training.train import run_train
        sys.exit(run_train(options(args)))
    elif cmd == "export":
        from game.paths import WEB_DIR
        from training.web_export import export_run, write_rules
        print("Wrote", write_rules())
        if not args.rules_only:
            web_model_dir = os.path.join(WEB_DIR, "model")
            entries = export_run(args.run_dir, [web_model_dir])
            labels = []
            for e in entries:
                labels.append(e["label"])
            if len(entries) > 0:
                print("Exported %d models to %s: %s" % (len(entries), web_model_dir, ", ".join(labels)))
            else:
                print("No model was exported from %s." % args.run_dir)
    elif cmd == "build-sim":
        from game.sim.cpp.build import build_library
        path, version = build_library()
        print("Built %s" % path)
        print("Compiler: %s" % version)
    elif cmd == "check-sim":
        from game.sim.cpp.check import run_check
        sys.exit(run_check(args.steps, args.seed, args.seeds, args.strict))


if __name__ == "__main__":
    main()
