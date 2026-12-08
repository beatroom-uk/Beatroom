# Fix my sound – test tool

Run: `python3 tests/fix-sound/run.py` (add `--mp3 somefolder` to also export before/after MP3s to listen to).

**Signal test**: a synthetic singer (vowels, s/t/p sounds, breaths, vibrato, a quiet section) is recorded "badly"
(fan noise + hiss, small-room echo, boxy phone tone, dull mic). The app's own clean-up code runs at Light / Normal / Strong
and each result is measured against the clean original:

| check | pass mark |
|---|---|
| background noise removed | Light ≥5 dB, Normal ≥7 dB, Strong ≥8 dB |
| room-echo tail removed | Light ≥4 dB, Normal ≥7 dB, Strong ≥9 dB |
| quiet section evened out | within ±4 dB of the loud parts |
| voice shape kept | closer to the clean voice than the bad recording was |
| distortion | under 0.05 % of samples in the soft-limit zone |

**App test**: records a Studio take (fake mic), taps *Fix my sound on my last take*, checks Before/After, a Fine-tune
slider, autotune + saving a mix, and that the fix is remembered after reload. Any page error fails the run.
