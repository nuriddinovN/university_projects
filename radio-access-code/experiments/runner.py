"""Shared machinery: settings x trials, trial records, plots, example audio."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from typing import Callable

import numpy as np

from radio.audio_io import write_wav
from radio.config import AUDIO_DIR, FIGURE_DIR, TRIAL_DIR, RadioConfig
from radio.messages import MessagePair, load_message_pairs
from radio.metrics import output_snr_db
from reporting.plots import save_experiment

STATIONS = ("alpha", "bravo")


@dataclass
class TrialSignals:
    """What one trial produces."""

    mixture: np.ndarray
    targets: dict[str, np.ndarray]    # clean messages that were sent
    estimates: dict[str, np.ndarray]  # what the receiver recovered


TrialFunction = Callable[[float, MessagePair, RadioConfig, np.random.Generator],
                         TrialSignals]


@dataclass(frozen=True)
class Experiment:
    key: str
    title: str
    factor: str                  # the ONE thing that changes
    fixed: str                   # what is held constant
    settings: tuple[float, ...]
    prediction: str              # what theory says should happen
    explanation: str
    run_trial: TrialFunction
    plotted: tuple[str, ...] = STATIONS
    theory: Callable[[float, RadioConfig], float] | None = None


def run_experiment(experiment: Experiment, cfg: RadioConfig) -> None:
    pairs = load_message_pairs(cfg)
    snr = {s: np.zeros((len(experiment.settings), len(pairs))) for s in STATIONS}
    records = []

    print(f"\n=== {experiment.title} ===\nPrediction: {experiment.prediction}")
    for i, setting in enumerate(experiment.settings):
        for t, pair in enumerate(pairs):
            seed = 1000 * (t + 1) + i          # makes every trial reproducible
            signals = experiment.run_trial(setting, pair, cfg, np.random.default_rng(seed))
            for station in STATIONS:
                snr[station][i, t] = output_snr_db(signals.targets[station],
                                                   signals.estimates[station])
            records.append({
                "setting": f"{setting:g}", "trial": t + 1, "messages": pair.name,
                "seed": seed,
                "alpha_output_snr_db": f"{snr['alpha'][i, t]:.2f}",
                "bravo_output_snr_db": f"{snr['bravo'][i, t]:.2f}",
            })
            if t == 0:
                _save_example_audio(experiment, setting, signals, cfg.sample_rate)

    _write_csv(f"{experiment.key}_trials.csv", records)
    theory = ([experiment.theory(s, cfg) for s in experiment.settings]
              if experiment.theory else None)
    _write_summary(experiment, snr, theory)
    save_experiment(list(experiment.settings),
                    {s: snr[s] for s in experiment.plotted},
                    experiment.factor, experiment.title,
                    FIGURE_DIR / f"experiment_{experiment.key}.png", theory)


def _save_example_audio(experiment: Experiment, setting: float,
                        signals: TrialSignals, sample_rate: int) -> None:
    """Input and output audio of trial 1, to play during the presentation."""
    folder = AUDIO_DIR / "experiments" / experiment.key
    write_wav(folder / f"setting_{setting:g}_input.wav", signals.mixture, sample_rate)
    write_wav(folder / f"setting_{setting:g}_alpha.wav", signals.estimates["alpha"],
              sample_rate,
              reference_peak=float(np.max(np.abs(signals.targets["alpha"]))))


def _write_summary(experiment: Experiment, snr: dict[str, np.ndarray],
                   theory: list[float] | None) -> None:
    rows = []
    for i, setting in enumerate(experiment.settings):
        row = {"setting": f"{setting:g}"}
        for station in STATIONS:
            row[f"{station}_mean_db"] = f"{snr[station][i].mean():.1f}"
            row[f"{station}_std_db"] = f"{snr[station][i].std(ddof=1):.1f}"
        row["theory_db"] = f"{theory[i]:.1f}" if theory else ""
        rows.append(row)
        print(f"  {setting:>7g} : Alpha {row['alpha_mean_db']:>6} dB, "
              f"Bravo {row['bravo_mean_db']:>6} dB"
              + (f", theory {row['theory_db']} dB" if theory else ""))
    _write_csv(f"{experiment.key}_summary.csv", rows)


def _write_csv(name: str, rows: list[dict]) -> None:
    TRIAL_DIR.mkdir(parents=True, exist_ok=True)
    with open(TRIAL_DIR / name, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
