# Step-by-step guide

## Part 1. Set up (once, about 10 minutes)

1. Install Python 3.9 or newer from python.org.
   On Windows, tick **"Add python.exe to PATH"** in the installer.
2. Open a terminal **inside that folder**.
   Windows: open the folder, click the address bar, type `cmd`, press Enter.
   macOS: right-click the folder, "New Terminal at Folder".
3. Create and activate an environment.

   Windows:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   ```
   macOS / Linux:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   ```
4. Install the libraries (needs internet):
   ```
   pip install -r requirements.txt
   ```
6. Check that everything works:
   ```
   python -m unittest -v
   ```
   The last line must be `OK`.

Next time you only need step 3 and the `activate` line.

## Part 2. Run the project

7. ```
   python main.py all
   ```
   This usually takes under a minute. It creates `outputs/` and the presentation.
8. Put on headphones and play:
   - `outputs/audio/assigned/alpha_clean.wav`
   - `outputs/audio/assigned/bravo_clean.wav`
9. Write each five-digit code down. It is spoken twice: both readings must match.
   Replay both after a short break to confirm your reading.
10. Save the codes (replace the example digits with yours):
    ```
    python main.py codes --alpha 12345 --bravo 67890
    ```
11. Open `student.json` and check your name, ID and `mix_number`.
12. **Close PowerPoint**, then:
    ```
    python main.py slides
    ```
    This overwrites the presentation, so make your own manual edits only after it.

If your number in the registration sheet is **not 11**: replace the four files in `data/assigned/` with
your folder's files, change `mix_number`, and run from step 7 again.

## Part 3. Recommended: use your own voices

The test messages are computer voices. Your own recordings make the work more
clearly yours.

13. Record 6 clips of 4 seconds or longer, for example with Audacity.
    Export each as WAV.
14. Delete the six files in `data/messages/`, copy yours in.
15. Run `python main.py all` again. The numbers will change a little. Read slides 9-12
    and check that every sentence still matches its plot.

## Part 4. Understand it (60 % of the grade is individual)

16. Read `docs/EXPLANATION_AND_QA.md`.
17. Read `radio/transmitter.py`, `radio/receiver.py`, `radio/filters.py`
    and `radio/dft.py`. Together they are short.
18. Study **all three** files in `experiments/`. For each one, be able to explain:
    what changes, what stays fixed, the prediction, the result, the reason.
19. Practise: change one value in an experiment's `settings`, predict the result out
    loud, run `python main.py experiment <name>`, compare. Then restore the value.
20. Read `docs/CONTRIBUTIONS.md` and check that it is correct.

## Part 5. Rehearse the demo

21. Run these and, before each one, say what you expect:

    | Command | Expected |
    |---|---|
    | `python main.py recover` | Two clear voices |
    | `python main.py recover --phase-deg 90` | Near silence |
    | `python main.py recover --phase-deg 60` | Quieter: half the amplitude |
    | `python main.py recover --freq-error 5` | Voice pulses, 10 dips per second |
    | `python main.py recover --cutoff 800` | Muffled voice |

    Results of changed runs are in `outputs/live/`.
22. Time the presentation. The slide notes suggest what to say.

## Part 6. What to bring

- [ ] Laptop with the project folder, tested on that laptop
- [ ] Presentation
- [ ] `data/assigned/` (input audio) and `outputs/audio/` (output audio)
- [ ] `outputs/figures/` and `outputs/trials/`
- [ ] Both codes
- [ ] Contribution sheet
- [ ] Headphones or a speaker

## If something goes wrong

| Message | Fix |
|---|---|
| `python is not recognized` | Reinstall Python with "Add to PATH", or type `py` instead |
| `No module named ...` | Activate the environment (step 4), then step 5 |
| `can't open file 'main.py'` | Your terminal is not inside the project folder |
| `PermissionError` on the .pptx | Close PowerPoint and run again |
| `Need at least 6 WAV files` | Put six recordings in `data/messages/` |
