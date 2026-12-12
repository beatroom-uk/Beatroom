# BeatRoom test tools
Each feature has its own test tool (agreed rule: research first, then build a test so results are measured, not guessed).
- `fix-sound/` – Fix my sound clean-up (signal measurements + app flow)
- `producer-tag/` – BeatRoom sound tag + "Prod. by BeatRoom" label
- `accounts/` – Continue with Google, saved songs, admin view of all songs
- `shop/` – Buy buttons, shop links ("Use for all beats" store link), family free + clean
Run any with `python3 tests/<name>/run.py`. Needs playwright + Chrome.
