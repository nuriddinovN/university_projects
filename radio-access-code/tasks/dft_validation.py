"""Validate the direct DFT and demonstrate bins, magnitude, phase and leakage."""
from __future__ import annotations

import csv
import time

import matplotlib.pyplot as plt
import numpy as np

from radio.config import FIGURE_DIR, TRIAL_DIR, RadioConfig
from radio.dft import bin_frequencies, direct_dft
from reporting.plots import BLUE, ORANGE, save, to_db

TOLERANCE = 1e-9
DEMO_N = 96  # at 48 kHz the bins are 500 Hz apart


def test_signals(N: int) -> dict[str, np.ndarray]:
    n = np.arange(N)
    rng = np.random.default_rng(N)
    return {
        "impulse": np.eye(1, N, 0).ravel(),
        "constant": np.ones(N),
        "cosine on a bin": np.cos(2 * np.pi * 2 * n / N),
        "cosine between bins": np.cos(2 * np.pi * 2.5 * n / N),
        "two tones with phase": np.sin(2 * np.pi * n / N + 0.7)
        + 0.5 * np.cos(2 * np.pi * 3 * n / N - 1.1),
        "random": rng.standard_normal(N),
        "complex exponential": np.exp(2j * np.pi * 3 * n / N),
    }


def compare_with_fft() -> None:
    rows = []
    for N in (8, 16, 64, 128):
        for name, x in test_signals(N).items():
            error = float(np.max(np.abs(direct_dft(x) - np.fft.fft(x))))
            rows.append({"N": N, "signal": name, "max_abs_error": f"{error:.2e}",
                         "passed": error < TOLERANCE})
    TRIAL_DIR.mkdir(parents=True, exist_ok=True)
    with open(TRIAL_DIR / "dft_validation.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    worst = max(float(r["max_abs_error"]) for r in rows)
    passed = sum(r["passed"] for r in rows)
    print(f"Direct DFT vs NumPy FFT: {passed}/{len(rows)} cases passed, "
          f"largest difference {worst:.2e}")
    if passed != len(rows):
        raise RuntimeError("direct DFT validation failed")


def compare_speed() -> None:
    for N in (128, 256, 512):
        x = np.random.default_rng(0).standard_normal(N)
        start = time.perf_counter()
        direct_dft(x)
        direct = time.perf_counter() - start
        start = time.perf_counter()
        np.fft.fft(x)
        fast = time.perf_counter() - start
        print(f"N = {N:4d}: direct DFT {direct * 1000:8.1f} ms, FFT {fast * 1000:.3f} ms")


def show_magnitude_phase_leakage(sample_rate: int) -> None:
    n = np.arange(DEMO_N)
    frequencies = bin_frequencies(DEMO_N, sample_rate)
    half = slice(0, DEMO_N // 2 + 1)
    phase_deg = 60.0
    on_bin = np.cos(2 * np.pi * 6000 * n / sample_rate + np.radians(phase_deg))
    off_bin = np.cos(2 * np.pi * 6250 * n / sample_rate + np.radians(phase_deg))

    X_on, X_off = direct_dft(on_bin), direct_dft(off_bin)
    X_hann = direct_dft(off_bin * np.hanning(DEMO_N))
    m = int(round(6000 * DEMO_N / sample_rate))
    print(f"Bin spacing fs/N = {sample_rate / DEMO_N:.0f} Hz, 6000 Hz is bin m = {m}")
    print(f"|X[{m}]| = {abs(X_on[m]):.2f} (theory N/2 = {DEMO_N / 2:.0f}), "
          f"phase = {np.degrees(np.angle(X_on[m])):.2f} deg (theory {phase_deg:.0f})")

    fig, axes = plt.subplots(3, 1, figsize=(10, 8.5))
    axes[0].stem(frequencies[half] / 1000, np.abs(X_on[half]) / (DEMO_N / 2),
                 basefmt=" ")
    axes[0].set(title="6000 Hz fits the window exactly: one bin (no leakage)",
                ylabel="Amplitude")
    axes[1].plot(frequencies[half] / 1000, to_db(np.abs(X_off[half]) / (DEMO_N / 2)),
                 marker="o", color=ORANGE, label="no window")
    axes[1].plot(frequencies[half] / 1000, to_db(np.abs(X_hann[half]) / (DEMO_N / 4)),
                 marker=".", color=BLUE, label="Hann window")
    axes[1].set(title="6250 Hz falls between two bins: leakage",
                ylabel="Magnitude (dB)", ylim=(-80, 5))
    axes[1].legend()
    # Phase is meaningless where the magnitude is practically zero.
    phase = np.where(np.abs(X_on) > 1e-6, np.degrees(np.angle(X_on)), 0.0)
    axes[2].stem(frequencies[half] / 1000, phase[half], basefmt=" ")
    axes[2].set(title=f"Phase of the 6000 Hz tone: {phase_deg:.0f} degrees at its bin",
                ylabel="Phase (deg)", xlabel="Frequency (kHz)")
    save(fig, FIGURE_DIR / "dft_bins_phase_leakage.png")


def run(cfg: RadioConfig) -> None:
    compare_with_fft()
    compare_speed()
    show_magnitude_phase_leakage(cfg.sample_rate)
