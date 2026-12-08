# Radio Access-Code Challenge (Signals and Systems, option B)

**Individual submission: Nurmukhammad Nuriddinov, ID U2210167**

Recovers two spoken five-digit codes from one DSB-SC AM mixture (carriers 6 kHz and
14 kHz, 48 kHz sampling), with a test-signal generator, a direct DFT, three
controlled experiments and the presentation.

## Quick start

```
python -m venv .venv
.venv\Scripts\activate          (Windows)
source .venv/bin/activate       (macOS / Linux)
pip install -r requirements.txt
python -m unittest -v
python main.py all
```

## Layout

| Path | Contents |
|---|---|
| `main.py` | The only script you run |
| `radio/` | Signal processing: config, WAV I/O, filters, transmitter, receiver, messages, metrics, direct DFT |
| `tasks/` | Tone check, DFT validation, assigned-mix recovery, difficult cases |
| `experiments/` | `runner.py` plus one file per experiment |
| `reporting/` | Plots and slide builder |
| `student.json` | Name, ID and mix number shown on the slides |
| `tests/` | Automatic checks |
| `data/assigned/` | Instructor's files for mix 11 |
| `data/messages/` | Six spoken test messages made with text-to-speech |
| `outputs/` | Audio, figures, trial records (recreated by `python main.py all`) |
| `presentation/` | PowerPoint |

## Commands

| Command | Does |
|---|---|
| `python main.py all` | Everything, including the slides |
| `python main.py tones` | Tone check |
| `python main.py dft` | Direct DFT validation |
| `python main.py recover` | Recover the assigned mix |
| `python main.py recover --phase-deg 90` | Live change: carrier phase error |
| `python main.py recover --freq-error 5` | Live change: carrier frequency error |
| `python main.py recover --cutoff 800` | Live change: filter cutoff |
| `python main.py experiment separation` | Also `noise`, `neighbour`, `all` |
| `python main.py cases` | Difficult cases |
| `python main.py codes --alpha 12345 --bravo 67890` | Save the two recovered codes |
| `python main.py slides` | Rebuild the presentation |

## Design choices

- **Receiver:** multiply by `2cos(2*pi*fc*n/fs)`, then a 513-tap Hamming-window FIR,
  cutoff 2.5 kHz. Measured response: flat to 2 kHz, -6 dB at 2.5 kHz, about -52 dB at
  2.655 kHz. Its delay of 256 samples (5.3 ms) is removed.
- **Error measure:** output SNR = `10*log10(sum(target^2) / sum((out - target)^2))`.
- **Noise:** full-band SNR, the same definition as `receiver_parameters.json`.
- **Trials:** 3 per setting, each with a different message pair (and noise seed).

## References

- Course slides, INSTRUCTIONS.txt and receiver_parameters.json (Fall 2026).
- MIT OpenCourseWare RES.6-007, Lecture 13, Continuous-Time Modulation:
  https://ocw.mit.edu/courses/res-6-007-signals-and-systems-spring-2011/resources/lecture-13-continuous-time-modulation
- SciPy `firwin`: https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.firwin.html
- NumPy FFT: https://numpy.org/doc/stable/reference/routines.fft
