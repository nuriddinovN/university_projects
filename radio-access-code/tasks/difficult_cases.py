"""Two difficult cases, their cause, and what can (and cannot) fix them.

Case 1  A loud neighbour leaks although the bands do not overlap.
        Cause: the real filter is not ideal. A narrower filter fixes it.
Case 2  The carriers are too close, so the transmitted bands overlap.
        Cause: information is mixed before reception. No low-pass can fix it.
"""
from __future__ import annotations

import csv
from dataclasses import replace

import numpy as np

from radio.audio_io import write_wav
from radio.config import AUDIO_DIR, FIGURE_DIR, TRIAL_DIR, RadioConfig
from radio.messages import MessagePair, load_message_pairs
from radio.metrics import output_snr_db
from radio.receiver import demodulate
from radio.transmitter import transmit
from reporting.plots import save_spectra

NARROW_CUTOFF_HZ = 2200.0
CASES = (
    # key, carrier spacing (Hz), neighbour level (dB), description
    ("leakage", 4500.0, 40.0, "Loud neighbour (+40 dB), 4.5 kHz spacing"),
    ("overlap", 2000.0, 0.0, "Overlapping bands, 2 kHz spacing"),
)


def run_case(pair: MessagePair, cfg: RadioConfig, spacing: float,
             level_db: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (mixture, Alpha with the normal filter, Alpha with the narrow filter)."""
    case_cfg = replace(cfg, bravo_carrier=cfg.alpha_carrier + spacing)
    mixture = transmit(pair.alpha, pair.bravo * 10 ** (level_db / 20), case_cfg)
    normal = demodulate(mixture, case_cfg.alpha_carrier, case_cfg)
    narrow = demodulate(mixture, case_cfg.alpha_carrier,
                        replace(case_cfg, cutoff=NARROW_CUTOFF_HZ))
    return mixture, normal, narrow


def run(cfg: RadioConfig) -> None:
    pair = load_message_pairs(cfg)[0]
    rows = []
    for key, spacing, level_db, description in CASES:
        mixture, normal, narrow = run_case(pair, cfg, spacing, level_db)
        row = {"case": key, "description": description,
               "normal_filter_snr_db": f"{output_snr_db(pair.alpha, normal):.1f}",
               "narrow_filter_snr_db": f"{output_snr_db(pair.alpha, narrow):.1f}"}
        rows.append(row)
        print(f"{description}: {row['normal_filter_snr_db']} dB with the normal filter, "
              f"{row['narrow_filter_snr_db']} dB with a {NARROW_CUTOFF_HZ:g} Hz cutoff")

        reference = float(np.max(np.abs(pair.alpha)))
        for name, signal in (("input_mixture", mixture), ("normal", normal),
                             ("narrow", narrow)):
            write_wav(AUDIO_DIR / "difficult_cases" / f"{key}_{name}.wav", signal,
                      cfg.sample_rate, reference_peak=reference)
        save_spectra([("Received mixture", mixture),
                      (f"Recovered Alpha, cutoff {cfg.cutoff:g} Hz", normal),
                      (f"Recovered Alpha, cutoff {NARROW_CUTOFF_HZ:g} Hz", narrow)],
                     cfg.sample_rate, FIGURE_DIR / f"difficult_{key}.png", max_khz=16,
                     width=7.0)

    TRIAL_DIR.mkdir(parents=True, exist_ok=True)
    with open(TRIAL_DIR / "difficult_cases.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
