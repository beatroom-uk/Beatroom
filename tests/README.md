# BeatRoom test tools
Each feature has its own test tool (agreed rule: research first, then build a test so results are measured, not guessed).
- `fix-sound/` – Fix my sound clean-up (signal measurements + app flow)
- `producer-tag/` – BeatRoom sound tag + "Prod. by BeatRoom" label
- `accounts/` – Continue with Google, saved songs, admin view of all songs
- `shop/` – Buy buttons, shop links ("Use for all beats" store link), family free + clean
Run any with `python3 tests/<name>/run.py`. Needs playwright + Chrome.

## new-features
`python3 tests/new-features/run.py` — NEW badges, play counter (once per visit), Most played sort, moods, rhyme helper (Datamuse faked), Share my song video (real recording, checked with ffprobe: video + sound, 720×1280, right length, progress bar colour), Song of the week (opt-in only, first name only), licence link + page, Google tags. 33 checks.

## free-download
`python3 tests/daytime.py tests/free-download/run.py` — beats are free: ⬇ Free on every beat except demos, no Buy/£ anywhere, the downloaded file is byte-for-byte the clean beat with a 'Prod. by BeatRoom' name, licence + privacy pages say free. (Replaces the old shop test, retired when the £10 shop was removed on 30 Dec 2026.)

- **pro-vocal/** — runs a test voice through the old and new vocal chain and measures evenness, harsh S sounds, rumble, loudness, width, clipping and beat ducking.
