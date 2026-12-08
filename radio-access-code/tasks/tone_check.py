"""Step 1 of the assignment: verify the frequency shift with two tones.

500 Hz on the 6 kHz carrier  -> peaks at  5.5 and  6.5 kHz
1000 Hz on the 14 kHz carrier -> peaks at 13 and 15 kHz
"""
from __future__ import annotations

from radio.audio_io import write_wav
from radio.config import AUDIO_DIR, FIGURE_DIR, RadioConfig
from radio.messages import tone
from radio.metrics import output_snr_db, strongest_peaks
from radio.receiver import receive
from radio.transmitter import transmit
from reporting.plots import save_spectra, save_waveforms

ALPHA_TONE_HZ = 500.0
BRAVO_TONE_HZ = 1000.0


def expected_peaks(cfg: RadioConfig) -> list[float]:
    return sorted([
        cfg.alpha_carrier - ALPHA_TONE_HZ, cfg.alpha_carrier + ALPHA_TONE_HZ,
        cfg.bravo_carrier - BRAVO_TONE_HZ, cfg.bravo_carrier + BRAVO_TONE_HZ,
    ])


def run(cfg: RadioConfig) -> None:
    fs = cfg.sample_rate
    messages = {"alpha": tone(ALPHA_TONE_HZ, 1.0, fs),
                "bravo": tone(BRAVO_TONE_HZ, 1.0, fs)}
    mixture = transmit(messages["alpha"], messages["bravo"], cfg)
    recovered = receive(mixture, cfg)

    found = strongest_peaks(mixture, fs, 4)
    print("Expected peaks (Hz):", expected_peaks(cfg))
    print("Measured peaks (Hz):", found)
    if found != expected_peaks(cfg):
        raise RuntimeError("tone check failed: spectral peaks are not where expected")
    for station, message in messages.items():
        print(f"Recovered {station}: output SNR = "
              f"{output_snr_db(message, recovered[station]):.1f} dB")

    write_wav(AUDIO_DIR / "tones" / "tone_mixture.wav", mixture, fs)
    save_spectra([("Mixture of two modulated tones", mixture),
                  ("Recovered Alpha: one peak at 0.5 kHz", recovered["alpha"]),
                  ("Recovered Bravo: one peak at 1 kHz", recovered["bravo"])],
                 fs, FIGURE_DIR / "tones_spectra.png")
    save_waveforms(
        [("Transmitted mixture", [("mixture", mixture)]),
         ("Alpha", [("original", messages["alpha"]), ("recovered", recovered["alpha"])]),
         ("Bravo", [("original", messages["bravo"]), ("recovered", recovered["bravo"])])],
        fs, FIGURE_DIR / "tones_waveforms.png", window=(0.100, 0.106))
