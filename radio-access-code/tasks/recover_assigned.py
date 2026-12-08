"""Recover the two access codes from the assigned mixture.

With no options this processes both instructor files. With options (the "live
change" of the final demo) the results go to outputs/live/ and are compared by
ear with the normal ones.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np

from radio.audio_io import read_wav, write_wav
from radio.config import ASSIGNED_DIR, AUDIO_DIR, FIGURE_DIR, OUTPUT_DIR, RadioConfig
from radio.receiver import receive
from reporting.plots import save_spectra, save_waveforms

ASSIGNED_FILES = {"clean": "mixture_clean.wav", "noisy": "mixture_noisy_0dB.wav"}


def load_mixture(path: Path, cfg: RadioConfig) -> np.ndarray:
    sample_rate, mixture = read_wav(path)
    if sample_rate != cfg.sample_rate:
        raise ValueError(f"{path.name}: expected {cfg.sample_rate} Hz, got {sample_rate} Hz")
    return mixture


def recover_all(cfg: RadioConfig) -> None:
    for label, filename in ASSIGNED_FILES.items():
        mixture = load_mixture(ASSIGNED_DIR / filename, cfg)
        recovered = receive(mixture, cfg)
        for station, signal in recovered.items():
            path = AUDIO_DIR / "assigned" / f"{station}_{label}.wav"
            write_wav(path, signal, cfg.sample_rate)
            print(f"saved {path.relative_to(OUTPUT_DIR.parent)}")
        save_spectra(
            [(f"Received mixture ({label})", mixture),
             (f"Recovered Alpha (carrier {cfg.alpha_carrier / 1000:g} kHz)", recovered["alpha"]),
             (f"Recovered Bravo (carrier {cfg.bravo_carrier / 1000:g} kHz)", recovered["bravo"])],
            cfg.sample_rate, FIGURE_DIR / f"assigned_{label}_spectra.png")
        save_waveforms(
            [("Received mixture", [("mixture", mixture)]),
             ("Recovered Alpha", [("alpha", recovered["alpha"])]),
             ("Recovered Bravo", [("bravo", recovered["bravo"])])],
            cfg.sample_rate, FIGURE_DIR / f"assigned_{label}_waveforms.png")
    print("\nListen to the files in outputs/audio/assigned/ and write down both codes.")


def recover_with_changes(cfg: RadioConfig, input_file: Path | None = None,
                         phase_deg: float = 0.0, frequency_error: float = 0.0,
                         cutoff: float | None = None, num_taps: int | None = None) -> None:
    """Run the receiver with deliberately changed settings."""
    changed = replace(cfg, cutoff=cutoff or cfg.cutoff,
                      num_taps=num_taps or cfg.num_taps)
    source = Path(input_file) if input_file else ASSIGNED_DIR / ASSIGNED_FILES["clean"]
    mixture = load_mixture(source, cfg)

    normal = receive(mixture, cfg)
    modified = receive(mixture, changed, np.radians(phase_deg), frequency_error)

    tag = (f"phase{phase_deg:g}_df{frequency_error:g}_"
           f"cut{changed.cutoff:g}_taps{changed.num_taps}")
    live_dir = OUTPUT_DIR / "live"
    for station, signal in modified.items():
        # Same volume scale as the normal receiver, so a vanishing signal stays quiet.
        write_wav(live_dir / f"{tag}_{station}.wav", signal, cfg.sample_rate,
                  reference_peak=float(np.max(np.abs(normal[station]))))
        ratio = np.sqrt(np.mean(signal ** 2) / np.mean(normal[station] ** 2))
        print(f"{station}: loudness relative to the normal receiver = {ratio:.3f}")
    save_spectra([("Received mixture", mixture),
                  ("Alpha with changed settings", modified["alpha"]),
                  ("Bravo with changed settings", modified["bravo"])],
                 cfg.sample_rate, live_dir / f"{tag}_spectra.png")
    print(f"saved to outputs/live/ with the prefix {tag}")
