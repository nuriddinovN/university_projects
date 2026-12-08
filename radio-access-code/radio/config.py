"""Project paths and radio settings.

Carrier frequencies, sample rate and bandwidth are read from the instructor's
receiver_parameters.json. The receiver filter settings are a design choice.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSIGNED_DIR = PROJECT_ROOT / "data" / "assigned"
MESSAGES_DIR = PROJECT_ROOT / "data" / "messages"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
AUDIO_DIR = OUTPUT_DIR / "audio"
FIGURE_DIR = OUTPUT_DIR / "figures"
TRIAL_DIR = OUTPUT_DIR / "trials"

PARAMETER_FILE = ASSIGNED_DIR / "receiver_parameters.json"


@dataclass(frozen=True)
class RadioConfig:
    """All numbers that describe one transmitter/receiver set-up."""

    sample_rate: int = 48_000
    alpha_carrier: float = 6_000.0
    bravo_carrier: float = 14_000.0
    message_bandwidth: float = 2_000.0
    cutoff: float = 2_500.0   # receiver low-pass cutoff (Hz)
    num_taps: int = 513       # receiver FIR length (odd = whole-sample delay)

    @property
    def carriers(self) -> dict[str, float]:
        return {"alpha": self.alpha_carrier, "bravo": self.bravo_carrier}


def load_config(path: Path = PARAMETER_FILE) -> RadioConfig:
    """Build the configuration from the instructor's parameter file."""
    params = json.loads(Path(path).read_text(encoding="utf-8"))
    return RadioConfig(
        sample_rate=int(params["sample_rate_Hz"]),
        alpha_carrier=float(params["carriers_Hz"]["Alpha"]),
        bravo_carrier=float(params["carriers_Hz"]["Bravo"]),
        message_bandwidth=float(params["message_bandwidth_Hz"]),
    )
