"""Automatic checks of the signal chain:  python -m unittest -v"""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from radio.audio_io import read_wav, write_wav
from radio.config import RadioConfig
from radio.dft import bin_frequencies, direct_dft
from radio.filters import apply_fir, bandlimit, design_lowpass
from radio.messages import tone
from radio.metrics import output_snr_db, strongest_peaks
from radio.receiver import demodulate, receive
from radio.transmitter import add_noise, transmit

CFG = RadioConfig()
FS = CFG.sample_rate


class DftTests(unittest.TestCase):
    def test_direct_dft_matches_fft(self):
        x = np.random.default_rng(1).standard_normal(64)
        np.testing.assert_allclose(direct_dft(x), np.fft.fft(x), atol=1e-10)

    def test_bin_frequencies(self):
        self.assertEqual(bin_frequencies(96, FS)[12], 6000.0)


class SignalChainTests(unittest.TestCase):
    def setUp(self):
        self.alpha = tone(500, 0.5, FS)
        self.bravo = tone(1000, 0.5, FS)
        self.mixture = transmit(self.alpha, self.bravo, CFG)

    def test_modulation_moves_tones_to_sidebands(self):
        self.assertEqual(strongest_peaks(self.mixture, FS, 4), [5500, 6500, 13000, 15000])

    def test_receiver_recovers_both_messages(self):
        recovered = receive(self.mixture, CFG)
        self.assertGreater(output_snr_db(self.alpha, recovered["alpha"]), 40)
        self.assertGreater(output_snr_db(self.bravo, recovered["bravo"]), 40)

    def test_phase_error_scales_output_by_cosine(self):
        out = demodulate(self.mixture, CFG.alpha_carrier, CFG, phase_error=np.pi / 3)
        np.testing.assert_allclose(out[2000:-2000], 0.5 * self.alpha[2000:-2000], atol=2e-3)

    def test_quadrature_carrier_removes_the_message(self):
        out = demodulate(self.mixture, CFG.alpha_carrier, CFG, phase_error=np.pi / 2)
        self.assertLess(np.max(np.abs(out[2000:-2000])), 2e-3)


class BuildingBlockTests(unittest.TestCase):
    def test_noise_power_follows_the_snr_definition(self):
        clean = tone(1000, 2.0, FS)
        noise = add_noise(clean, 0.0, np.random.default_rng(2)) - clean
        self.assertAlmostEqual(np.mean(noise ** 2) / np.mean(clean ** 2), 1.0, delta=0.02)

    def test_bandlimit_removes_high_frequencies(self):
        x = tone(1000, 1.0, FS) + tone(5000, 1.0, FS)
        np.testing.assert_allclose(bandlimit(x, 2000, FS), tone(1000, 1.0, FS), atol=1e-9)

    def test_filter_delay_is_removed(self):
        impulse = np.zeros(2001)
        impulse[1000] = 1.0
        out = apply_fir(impulse, design_lowpass(2500, FS, 513))
        self.assertEqual(int(np.argmax(out)), 1000)

    def test_wav_round_trip(self):
        x = tone(440, 0.1, FS, amplitude=0.9)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.wav"
            write_wav(path, x, FS)
            rate, y = read_wav(path)
        self.assertEqual(rate, FS)
        np.testing.assert_allclose(y, x, atol=1e-4)


if __name__ == "__main__":
    unittest.main()
