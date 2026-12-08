"""Experiment 3: can a loud adjacent station leak into the output?

Bravo is moved next to Alpha (4.5 kHz spacing: 4-8 and 8.5-12.5 kHz, so the bands
do NOT overlap) and only its level is changed.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from experiments.runner import Experiment, TrialSignals
from radio.config import RadioConfig
from radio.messages import MessagePair
from radio.receiver import receive
from radio.transmitter import transmit

SPACING_HZ = 4500.0


def run_trial(level_db: float, pair: MessagePair, cfg: RadioConfig,
              rng: np.random.Generator) -> TrialSignals:
    case = replace(cfg, bravo_carrier=cfg.alpha_carrier + SPACING_HZ)
    bravo = pair.bravo * 10.0 ** (level_db / 20.0)   # dB -> amplitude factor
    mixture = transmit(pair.alpha, bravo, case)
    return TrialSignals(mixture, {"alpha": pair.alpha, "bravo": bravo},
                        receive(mixture, case))


EXPERIMENT = Experiment(
    key="neighbour",
    title="Experiment 3: neighbour strength",
    factor="Bravo level relative to Alpha (dB)",
    fixed="Carrier spacing 4.5 kHz, no noise, same receiver filter",
    settings=(0, 10, 20, 30, 40),
    prediction=("The bands do not overlap, but the filter is not ideal. The leaked "
                "part is a fixed fraction of the neighbour, so +10 dB of neighbour "
                "should cost about 10 dB of Alpha output SNR."),
    explanation=("The receiver is linear, so leaked power grows in step with the "
                 "neighbour. Its shifted copy starts at 2.5 kHz, on the filter edge."),
    run_trial=run_trial,
    plotted=("alpha",),   # Alpha is the victim; Bravo is the loud station
)
