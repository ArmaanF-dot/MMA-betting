# How the vision passes are run

The vision passes need a Claude session that can look at images. They cannot run in the GitHub Actions job.
No API key is used anywhere: do not set `ANTHROPIC_API_KEY`, keep usage credits off.

1. `python video/run_queue.py plan <event_id>` lists fights to analyse, main event first, and which have footage.
2. Put footage you have the right to use in `video/data/footage/<bout_id>.mp4`. Nothing is downloaded by the code.
3. `python video/run_queue.py prepare <event_id>` cuts 1 frame / 2 s, drops dead spans (black or static stretches), and writes
   timestamped grids plus `manifest.json` under `video/data/work/<bout_id>/` (git-ignored). Stops at `fights_per_week`.
4. Vision, either way:
   - **Inside a Claude session (Max plan):** open the grids in `grids/` with the Read tool, one round at a time, with a prompt that
     asks for the schema (`schemas.json_schema_hint`) (fighters A/B confirmed by shorts colour at the start of each round; `unclear` allowed;
     no strike counts). Write the JSON reply to `video/data/results/<bout_id>.coarse.json`. Sonnet for coarse, Opus for close-up.
   - **Local `claude -p`:** same prompt and grids, signed in with the Max plan, output redirected to the same file.
5. `python video/run_queue.py ingest <event_id>` validates each reply against `ufcmodel/video/schemas.py` and stores it in
   `video/data/video.duckdb`. Invalid replies are recorded as `invalid` and retried; a usage limit stops the queue cleanly and
   the next run resumes (finished fights are never redone unless the prompt version changes).
6. `fights_per_week` in `video/config.yaml` is a placeholder (5) until Stage E measures real usage (about 150k tokens per fight is
   an unmeasured guess). Until 3 Jan 2027 usage counts half, so double the measurement.

Close-up windows are chosen from the coarse segments (position changes); `frames.cut_closeup(video, dir, windows)` cuts them
at 5 frames per second.
