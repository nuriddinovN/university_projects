"""Direct implementation of the Discrete Fourier Transform.

    X[m] = sum_{n=0}^{N-1} x[n] * exp(-j*2*pi*n*m/N),   m = 0 .. N-1
    bin m corresponds to the frequency  f_m = m * fs / N

Two nested loops over N samples give N*N complex multiplications. This is only
for short signals; the rest of the project uses NumPy's FFT.
"""
from __future__ import annotations

import numpy as np


def direct_dft(x: np.ndarray) -> np.ndarray:
    samples = np.asarray(x, dtype=complex)
    N = len(samples)
    X = np.zeros(N, dtype=complex)
    for m in range(N):                      # one output bin at a time
        total = 0.0 + 0.0j
        for n in range(N):                  # correlate with exp(-j*2*pi*n*m/N)
            total += samples[n] * np.exp(-2j * np.pi * n * m / N)
        X[m] = total
    return X


def bin_frequencies(N: int, sample_rate: float) -> np.ndarray:
    """f_m = m * fs / N for every bin."""
    return np.arange(N) * sample_rate / N
