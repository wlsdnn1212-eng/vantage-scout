"""Stage 1b — Operator possession per round.

The GRID feed emits a full ``seriesState`` at the end of freeze time (the
moment the round becomes live, i.e. after buying). Reading only those lines we
can see which players hold an ``operator`` in their inventory at round start:

  * "how often does a team buy / hold the Operator"  -> rounds with an Operator
  * "who is holding it"                               -> player + agent split
  * "does possession shift between players/agents"   -> holder distribution

Output: ``op_poss_{shard}.csv.gz`` with columns
``series_id, game_id, round, team_id, player_id, agent``.
"""

from __future__ import annotations

import csv
import gzip
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import zstandard

from .extract import iso_ms, load_meta
from .paths import cache_dir, val_dir

OP_COLUMNS = ["series_id", "game_id", "round", "team_id", "player_id", "agent"]


def extract_operator_possessions_series(sid: str):
    rows = []
    path = val_dir() / f"events_{sid}_grid.jsonl.zst"
    with zstandard.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if '"round-ended-freezetime"' not in line:
                continue
            env = json.loads(line)
            for e in env["events"]:
                if e["type"] != "round-ended-freezetime":
                    continue
                ss = e.get("seriesState")
                if not (e.get("includesFullState") and ss):
                    continue
                for g in ss.get("games") or []:
                    gid = g.get("id")
                    segs = g.get("segments") or []
                    rn = segs[-1].get("sequenceNumber") if segs else None
                    if not gid or not rn:
                        continue
                    for tm in g.get("teams") or []:
                        tid = tm.get("id")
                        for p in tm.get("players") or []:
                            items = (p.get("inventory") or {}).get("items") or []
                            if any(it.get("id") == "operator" for it in items):
                                agent = (p.get("character") or {}).get("name", "")
                                rows.append([sid, gid, int(rn), tid, p.get("id"), agent])
    return rows


def _worker(args):
    idx, sids = args
    out = cache_dir() / "derived"
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    t0 = time.time()
    with gzip.open(out / f"op_poss_{idx}.csv.gz", "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(OP_COLUMNS)
        for sid in sids:
            try:
                rows = extract_operator_possessions_series(sid)
            except Exception as exc:  # noqa: BLE001
                print(f"[op] {sid} failed: {exc}", file=sys.stderr)
                continue
            w.writerows(rows)
            n += len(rows)
    return {"shard": idx, "rows": n, "seconds": round(time.time() - t0, 2)}


def run_extract_operator(workers: int = 4) -> dict:
    _, _, series = load_meta()
    sids = sorted(series.keys())
    n_shards = 8
    chunks = [(i, sids[i::n_shards]) for i in range(n_shards)]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(_worker, chunks))
    return {"rows": sum(r["rows"] for r in res), "seconds": round(sum(r["seconds"] for r in res), 2)}


if __name__ == "__main__":
    t0 = time.time()
    print(run_extract_operator(workers=4))
    print("wall", round(time.time() - t0, 1), "s")
