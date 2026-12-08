"""Reading and writing WAV files."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.io import wavfile

PEAK_LEVEL = 0.9  # saved files use 90 % of full scale, so nothing clips


def read_wav(path: Path) -> tuple[int, np.ndarray]:
    """Return (sample_rate, mono signal as floats in the range -1..1)."""
    sample_rate, data = wavfile.read(path)
    if data.dtype == np.uint8:
        signal = (data.astype(np.float64) - 128.0) / 128.0
    elif np.issubdtype(data.dtype, np.integer):
        signal = data.astype(np.float64) / -float(np.iinfo(data.dtype).min)
    else:
        signal = data.astype(np.float64)
    if signal.ndim > 1:                    # stereo recording -> mono
        signal = signal.mean(axis=1)
    return sample_rate, signal


def write_wav(path: Path, signal: np.ndarray, sample_rate: int,
              reference_peak: float = 0.0) -> None:
    """Save as 16-bit PCM, scaled so that the largest sample is PEAK_LEVEL.

    reference_peak: scale as if the peak were at least this large. It stops a
    nearly silent result from being turned up to full volume.

    The scaling only changes the loudness. Error measurements are always made
    on the unscaled arrays, never on the saved files.
    """
    peak = max(float(np.max(np.abs(signal))), reference_peak)
    scaled = signal * (PEAK_LEVEL / peak) if peak > 0 else signal
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, sample_rate, np.round(scaled * 32767).astype(np.int16))
