# Explanation and likely questions

The numbers below come from the supplied test messages. If you record your own
voices, use the values from `outputs/trials/`.

## 1. The signal path

1. Each voice x(t) is limited to 0-2 kHz (`filters.bandlimit`).
2. **Modulation:** s(t) = x(t) cos(2*pi*fc*t). Multiplying by a cosine copies the
   spectrum of x to fc-2 kHz ... fc+2 kHz (and to the negative side).
3. **Channel:** r(t) = a(t)cos(2*pi*6000t) + b(t)cos(2*pi*14000t) + noise.
4. **Mixing in the receiver:** multiply r by 2cos(2*pi*fc*t). For the wanted station
   2x cos^2 = x + x cos(2*pi*2fc*t): the message is back at 0 Hz.
5. **Low-pass:** keeps 0-2 kHz and removes every other copy.

This is called **coherent (synchronous) demodulation**. It needs the same carrier
frequency and phase as the transmitter.

## 2. The filter

- FIR: output y[n] = sum of h[k] x[n-k]. Designed with the window method (Hamming).
- 513 taps, symmetric, therefore **linear phase**: every frequency is delayed by the
  same (513-1)/2 = 256 samples = 5.3 ms. The code removes that delay, so the output lines up
  with the clean target.
- Cutoff 2.5 kHz is the -6 dB point. Flat to 2 kHz, about -52 dB at 2.655 kHz.
- More taps: sharper edge, more computation. Fewer taps: wider edge.

## 3. DFT, bins, magnitude, phase, leakage

- X[m] = sum over n of x[n] exp(-j*2*pi*n*m/N). It compares the signal with N complex
  sinusoids.
- Bin m is at f = m*fs/N. Spacing is fs/N = 1 / (window length in seconds).
- |X[m]|: how much of that frequency. A cosine of amplitude A on a bin gives A*N/2.
- angle(X[m]): the starting phase of that component.
- For real signals X[N-m] is the conjugate of X[m], so only 0 to fs/2 is plotted.
- **Leakage:** the DFT treats the window as one period of a repeating signal. If a tone
  does not fit a whole number of cycles, there is a jump at the edge and energy spreads
  into other bins. A Hann window reduces far leakage but widens the main peak.
- Direct DFT: N^2 operations. FFT: about N log N. Same result.

## 4. Experiment 1: carrier separation

| Spacing (Hz) | 8000 | 5000 | 4500 | 4000 | 3000 | 2000 |
|---|---|---|---|---|---|---|
| Alpha output SNR (dB) | 68 | 68 | 52 | 33 | 18 | 3 |

After mixing Alpha down, Bravo appears around the spacing D, from D-2 kHz to D+2 kHz.
- D >= 5 kHz: starts at 3 kHz or higher, fully in the stopband.
- D = 4.5 kHz: starts at 2.5 kHz, on the filter edge.
- D = 4 kHz: bands only touch, but the filter passes 2-2.5 kHz.
- D < 4 kHz: the transmitted bands overlap. No low-pass can separate them.
- 3 kHz is less bad than 2 kHz because only Bravo above about 0.65 kHz gets in, and
  speech is weaker there.

*Why is 8 kHz not infinitely good?* The filter has a tiny ripple and finite attenuation.

## 5. Experiment 2: noise level

| Input SNR (dB) | 20 | 10 | 0 | -10 |
|---|---|---|---|---|
| Output SNR (dB) | 27 | 17 | 7 | -3 |

**Derivation** (equal-power stations):
- Mixture power = (Pa + Pb)/2 = P. Noise variance = P / SNRin.
- Multiplying by 2cos: noise power x 2 (because (2cos)^2 averages 2).
- Low-pass keeps the fraction 2500 / 24000 of white noise.
- Output noise = 2 * (P/SNRin) * 2500/24000. Signal = P.
- Output SNR = SNRin * 4.8, that is **SNRin + 6.8 dB**.

*Can a better filter help?* A little: a 2.2 kHz cutoff removes some noise (about
10 log10(2500/2200) = 0.6 dB). Noise inside 0-2 kHz stays.

## 6. Experiment 3: neighbour strength

Spacing fixed at 4.5 kHz.

| Neighbour level (dB) | 0 | 10 | 20 | 30 | 40 |
|---|---|---|---|---|---|
| Alpha output SNR (dB) | 52 | 42 | 32 | 22 | 12 |

The receiver is linear. The wanted part is unchanged and the leak grows with the
neighbour, so each +10 dB costs 10 dB. The bands do **not** overlap (4-8 and
8.5-12.5 kHz): the cause is the non-ideal filter. With a 2.2 kHz cutoff the +40 dB
case improves from 15 to 33 dB (one message pair, see `difficult_cases.csv`).

*Why is 15 dB here but 12 dB in the table?* The table is the mean of three message
pairs; the difficult-case run uses only the first pair.

## 7. Questions to practise

1. **What is DSB-SC?** Double sideband, suppressed carrier: two sidebands around fc
   and no separate carrier line.
2. **Bandwidth of one station after modulation?** 4 kHz, twice the message bandwidth.
3. **Why 2cos and not cos?** cos^2 gives a factor 1/2; the 2 cancels it.
4. **Where is everything after mixing at 6 kHz?** Alpha: 0-2 and 10-14 kHz.
   Bravo: 6-10 and 18-22 kHz.
5. **Phase error phi?** Output x cos(phi). 90 degrees gives nothing.
6. **Why does phase error not simply add noise?** 2cos(wt) cos(wt+phi) =
   cos(phi) + cos(2wt+phi): only a constant gain survives the filter.
7. **Frequency error?** Output x(t) cos(2*pi*df*t): the voice fades periodically.
8. **Without the low-pass?** You hear the voice plus high-frequency copies.
9. **Cutoff below 2 kHz?** Muffled speech: part of the message is removed.
10. **Cutoff far above 6 kHz?** The other station's copy gets in.
11. **Nyquist frequency here?** 24 kHz. Highest transmitted frequency is 16 kHz.
12. **Carrier at 23 kHz?** The part of the upper sideband above 24 kHz (24-25 kHz)
    would fold back to 23-24 kHz and corrupt the signal.
13. **Bin spacing for the 20 s file?** 1/20 = 0.05 Hz.
14. **Bin spacing for N = 96 at 48 kHz?** 500 Hz.
15. **Does the DFT of a real signal use all N bins?** The upper half mirrors the lower.
16. **Why is the mixture not understandable?** The speech sits at 4-8 and 12-16 kHz,
    shifted away from its natural frequencies.
17. **What does 0 dB SNR mean in the noisy file?** Noise power equals the power of the
    clean mixture, over the full 0-24 kHz.
18. **Why is the noisy file still understandable after receiving?** Most of the noise
    is outside 0-2.5 kHz and is filtered away.
19. **How do you know the output is right without a clean target?** For the assigned
    mix: by listening and by the spectrum. For numbers, I use my own test messages.
20. **What did you check automatically?** `tests/test_radio.py`.
