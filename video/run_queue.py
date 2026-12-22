"""Prepare and ingest for the vision passes. Usage (from repo root):
  python video/run_queue.py plan <event_id>      # print the queue for an event (no footage needed)
  python video/run_queue.py prepare <event_id>   # cut frames + grids for queued fights that have footage
  python video/run_queue.py ingest <event_id>    # validate and store JSON replies found in results_dir
See video/RUNNING.md. Never reads ANTHROPIC_API_KEY. Respects fights_per_week in video/config.yaml."""
import json
import sys
from pathlib import Path

import duckdb

from ufcmodel.video import footage, frames, queue as Q, store
from ufcmodel.video.style import StyleMatcher, load_fighters, load_table

ROOT = Path(__file__).resolve().parents[1]


def setup(event_id):
    cfg = Q.load_config()
    con = duckdb.connect(str(ROOT / "data/processed/ufc.duckdb"), read_only=True)
    t = load_table(con)
    ev = con.execute("select date from events where event_id=?", [event_id]).fetchone()[0]
    m = StyleMatcher(t, load_fighters(con))
    bouts = t[t.event_id == event_id]
    fd = ROOT / cfg["footage_dir"]
    return cfg, m, Q.build_queue(m, bouts, event_id, ev, cfg, has_footage=lambda b: footage.has_footage(b, fd)), fd


def main(cmd, event_id):
    cfg, m, tasks, fd = setup(event_id)
    vdb = store.connect(ROOT / cfg["db_path"])
    res_dir, work = ROOT / cfg["results_dir"], ROOT / cfg["work_dir"]
    if cmd == "plan":
        for t in tasks:
            print(t.priority, t.bout_id, t.kind, "footage" if footage.has_footage(t.bout_id, fd) else "MISSING", "|", t.reason)
    elif cmd == "prepare":
        cap, used = cfg["fights_per_week"], Q.fights_this_week(vdb)
        left = max(cap - used, 0)
        for t in tasks:
            vid = footage.footage_path(t.bout_id, fd)
            if t.kind != "coarse" or vid is None or store.is_done(vdb, t.bout_id, t.prompt_version):
                continue
            if left <= 0:
                print("weekly cap reached; stop"); break
            man = frames.process_fight(vid, work / t.bout_id)
            (work / t.bout_id / "manifest.json").write_text(json.dumps(man, indent=1))
            print("prepared", t.bout_id, man["frames_kept"], "frames,", len(man["grids"]), "grids"); left -= 1
    elif cmd == "ingest":
        def runner(task, vid):
            f = res_dir / f"{task.bout_id}.{task.kind}.json"
            if not f.exists():
                raise FileNotFoundError(f)
            d = json.loads(f.read_text())
            return Q.PassResult(d["result"] if "result" in d else d, d.get("frames_used", 0), d.get("model", cfg["models"][task.kind]), d.get("tokens_used", 0))
        ready = [t for t in tasks if (res_dir / f"{t.bout_id}.{t.kind}.json").exists()]
        print(Q.run_queue(ready, vdb, runner, cfg, fd))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
