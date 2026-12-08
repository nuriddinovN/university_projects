"""Experiment 2: how does noise affect the recovered speech?

Baseline carriers and filter. White Gaussian noise is added at a full-band SNR.
"""
from __future__ import annotations

import numpy as np

from experiments.runner import Experiment, TrialSignals
from radio.config import RadioConfig
from radio.messages import MessagePair
from radio.receiver import receive
from radio.transmitter import add_noise, transmit


def run_trial(snr_db: float, pair: MessagePair, cfg: RadioConfig,
              rng: np.random.Generator) -> TrialSignals:
    mixture = add_noise(transmit(pair.alpha, pair.bravo, cfg), snr_db, rng)
    return TrialSignals(mixture, {"alpha": pair.alpha, "bravo": pair.bravo},
                        receive(mixture, cfg))


def theoretical_output_snr(snr_db: float, cfg: RadioConfig) -> float:
    """Output SNR = input SNR + 10*log10(fs / (4 * cutoff)) for equal-power stations.

    Mixture power = P. Noise variance = P / SNR_in. Multiplying by 2cos doubles
    the noise power; the low-pass keeps the fraction cutoff / (fs/2) of it.
    """
    return snr_db + 10.0 * np.log10(cfg.sample_rate / (4.0 * cfg.cutoff))


EXPERIMENT = Experiment(
    key="noise",
    title="Experiment 2: noise level",
    factor="Input SNR, full band (dB)",
    fixed="Carriers 6 and 14 kHz, equal power, same receiver filter",
    settings=(20, 10, 0, -10),
    prediction=("The low-pass keeps only about 2.5 of the 24 kHz of white noise, so "
                "output SNR should be about 6.8 dB above input SNR and fall 1 dB "
                "per 1 dB."),
    explanation=("White noise is spread evenly up to 24 kHz. The filter removes most "
                 "of it, but noise inside the message band cannot be removed."),
    run_trial=run_trial,
    theory=theoretical_output_snr,
)
