"""Experiment 1: when do the two channels become hard to separate?

Alpha stays at 6 kHz; Bravo is moved closer. No noise, equal message power.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from experiments.runner import Experiment, TrialSignals
from radio.config import RadioConfig
from radio.messages import MessagePair
from radio.receiver import receive
from radio.transmitter import transmit


def run_trial(spacing_hz: float, pair: MessagePair, cfg: RadioConfig,
              rng: np.random.Generator) -> TrialSignals:
    case = replace(cfg, bravo_carrier=cfg.alpha_carrier + spacing_hz)
    mixture = transmit(pair.alpha, pair.bravo, case)
    return TrialSignals(mixture, {"alpha": pair.alpha, "bravo": pair.bravo},
                        receive(mixture, case))


EXPERIMENT = Experiment(
    key="separation",
    title="Experiment 1: carrier separation",
    factor="Carrier spacing (Hz)",
    fixed="Alpha at 6 kHz, equal power, no noise, same receiver filter",
    settings=(8000, 5000, 4500, 4000, 3000, 2000),
    prediction=("Each station occupies its carrier +/- 2 kHz. Spacing below 4 kHz "
                "makes the bands overlap, so the output SNR should collapse. Near "
                "4 kHz the non-ideal filter should already leak a little."),
    explanation=("After mixing, Bravo starts at (spacing - 2 kHz). What falls inside "
                 "the filter stays. At 3 kHz only the weaker upper part of the voice "
                 "gets in; at 2 kHz nearly all of it does."),
    run_trial=run_trial,
)
