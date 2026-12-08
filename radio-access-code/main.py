"""Radio Access-Code Challenge - single entry point.

    python main.py all                      run everything and build the slides
    python main.py tones                    tone check (frequency shift)
    python main.py dft                      direct DFT validation
    python main.py recover                  recover the assigned mix
    python main.py experiment noise         separation | noise | neighbour | all
    python main.py cases                    difficult cases
    python main.py codes --alpha 12345 --bravo 67890
    python main.py slides                   rebuild the presentation

Live changes for the demo:
    python main.py recover --phase-deg 90
    python main.py recover --freq-error 5
    python main.py recover --cutoff 800
"""
from __future__ import annotations

import argparse
import json

from experiments import ALL_EXPERIMENTS
from experiments.runner import run_experiment
from radio.config import OUTPUT_DIR, load_config
from tasks import dft_validation, difficult_cases, recover_assigned, tone_check

CODES_FILE = OUTPUT_DIR / "codes.json"


def five_digits(text: str) -> str:
    if len(text) != 5 or not text.isdigit():
        raise argparse.ArgumentTypeError("a code is exactly five digits")
    return text


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("all", help="run everything")
    commands.add_parser("tones", help="tone check")
    commands.add_parser("dft", help="direct DFT validation")
    commands.add_parser("cases", help="difficult cases")
    commands.add_parser("slides", help="build the presentation")

    recover = commands.add_parser("recover", help="recover the assigned mix")
    recover.add_argument("--input", help="another WAV mixture")
    recover.add_argument("--phase-deg", type=float, default=0.0,
                         help="receiver carrier phase error in degrees")
    recover.add_argument("--freq-error", type=float, default=0.0,
                         help="receiver carrier frequency error in Hz")
    recover.add_argument("--cutoff", type=float, help="low-pass cutoff in Hz")
    recover.add_argument("--taps", type=int, help="FIR length (odd number)")

    experiment = commands.add_parser("experiment", help="run a controlled experiment")
    experiment.add_argument("name", choices=[*ALL_EXPERIMENTS, "all"])

    codes = commands.add_parser("codes", help="save the codes you heard")
    codes.add_argument("--alpha", type=five_digits, required=True)
    codes.add_argument("--bravo", type=five_digits, required=True)
    return parser


def run_experiments(name: str, cfg) -> None:
    selected = ALL_EXPERIMENTS.values() if name == "all" else [ALL_EXPERIMENTS[name]]
    for experiment in selected:
        run_experiment(experiment, cfg)


def build_slides() -> None:
    try:
        from reporting import slides
    except ImportError:
        raise SystemExit("python-pptx is missing: pip install -r requirements.txt")
    print(f"saved {slides.build()}")


def main() -> None:
    args = build_parser().parse_args()
    cfg = load_config()

    if args.command == "tones":
        tone_check.run(cfg)
    elif args.command == "dft":
        dft_validation.run(cfg)
    elif args.command == "cases":
        difficult_cases.run(cfg)
    elif args.command == "experiment":
        run_experiments(args.name, cfg)
    elif args.command == "slides":
        build_slides()
    elif args.command == "codes":
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        CODES_FILE.write_text(json.dumps({"alpha": args.alpha, "bravo": args.bravo}),
                              encoding="utf-8")
        print("codes saved. Now run: python main.py slides")
    elif args.command == "recover":
        changed = (args.input or args.phase_deg or args.freq_error
                   or args.cutoff or args.taps)
        if changed:
            recover_assigned.recover_with_changes(
                cfg, args.input, args.phase_deg, args.freq_error, args.cutoff, args.taps)
        else:
            recover_assigned.recover_all(cfg)
    elif args.command == "all":
        tone_check.run(cfg)
        dft_validation.run(cfg)
        recover_assigned.recover_all(cfg)
        run_experiments("all", cfg)
        difficult_cases.run(cfg)
        build_slides()


if __name__ == "__main__":
    main()
