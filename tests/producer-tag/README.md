# Producer tag – test tool
Run: `python3 tests/producer-tag/run.py` (add `--mp3 folder` to export the tag sound).
Checks tag length (1–2 s), level (-20..-10 dBFS), no clipping, placement (0.6 s then every 28 s, re-planned after seeking),
admins hear beats clean, Mix Room includes the tag for visitors, and every beat card shows "Prod. by BeatRoom".
