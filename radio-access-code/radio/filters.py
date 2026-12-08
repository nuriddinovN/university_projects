"""Filters used by the transmitter and the receiver."""
from __future__ import annotations

import numpy as np
from scipy.signal import fftconvolve, firwin


def design_lowpass(cutoff: float, sample_rate: int, num_taps: int) -> np.ndarray:
    """Impulse response of a linear-phase FIR low-pass (Hamming window)."""
    if num_taps % 2 == 0:
        raise ValueError("num_taps must be odd so the delay is a whole sample count")
    return firwin(num_taps, cutoff, window="hamming", fs=sample_rate)


def apply_fir(signal: np.ndarray, taps: np.ndarray) -> np.ndarray:
    """Filter by convolution and remove the delay of (num_taps - 1) / 2 samples.

    mode="same" keeps the centre part of the full convolution, so the output
    lines up sample-by-sample with the input.
    """
    return fftconvolve(signal, taps, mode="same")


def bandlimit(signal: np.ndarray, bandwidth: float, sample_rate: int) -> np.ndarray:
    """Remove everything above `bandwidth` by zeroing FFT bins (transmitter side)."""
    spectrum = np.fft.rfft(signal)
    frequencies = np.fft.rfftfreq(len(signal), d=1.0 / sample_rate)
    spectrum[frequencies > bandwidth] = 0.0
    return np.fft.irfft(spectrum, n=len(signal))
