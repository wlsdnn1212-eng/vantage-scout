"""Stage 1 — extract compact event tables from the GRID VALORANT feeds.

Inputs (read only, never copied into the repo):
  * ``val/events_{seriesId}_grid.jsonl.zst``           GRID series feed
  * ``val-ability-supplements/{seriesId}.jsonl.zst``   cast position / aim
  * ``val/series.csv``, ``meta/games.csv``, ``meta/rosters.csv``

Outputs (gzipped CSV shards in the git-ignored cache directory):
  * ``casts``   one row per in-grid ability cast (position, aim, round context)
  * ``kills``   one row per player kill (weapon, position, round context)
  * ``rounds``  one row per played round (sides, winner, plant location)
"""

from __future__ import annotations

import calendar
import csv
import gzip
import json
import os
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import zstandard

from .paths import cache_dir, data_dir, meta_dir, supplement_dir, val_dir

# Lines that can contain information we need. Everything else (damage ticks,
# ability events, pick-ups, clock ticks, ...) is skipped before json.loads.
_NEEDLES = (
    '"player-killed-player"',
    '"game-started-round"',
    '"round-ended-freezetime"',
    '"team-won-round"',
    '"player-completed-plantBomb"',
)

CAST_COLUMNS = [
    "series_id", "game_id", "round", "elapsed_ms", "side", "team_id",
    "player_id", "agent", "ability", "slot", "x", "y", "z",
    "vx", "vy", "dirx", "diry", "dirz", "quality", "team_won",
]
KILL_COLUMNS = [
    "series_id", "game_id", "round", "elapsed_ms", "side", "team_id",
    "player_id", "agent", "weapon", "victim_id", "victim_agent",
    "x", "y", "loadout", "first_kill", "team_won",
]
ROUND_COLUMNS = [
    "series_id", "game_id", "round", "team1_id", "team2_id",
    "team1_side", "team2_side", "winner_team_id", "duration_ms",
    "plant", "plant_x", "plant_y", "plant_elapsed_ms",
]
GAME_COLUMNS = [
    "series_id", "game_id", "game_number", "map", "patch", "event", "stage",
    "scheduled_start", "started_at", "team1_id", "team1_name", "team1_side",
    "team1_score", "team2_id", "team2_name", "team2_side", "team2_score",
    "winner_team_id", "session_valid",
]


def iso_ms(s: str) -> int:
    """Fast parser for GRID timestamps ``2026-09-01T23:25:05.211Z`` -> epoch ms."""
    y = int(s[0:4]); mo = int(s[5:7]); d = int(s[8:10])
    h = int(s[11:13]); mi = int(s[14:16]); se = int(s[17:19])
    ms = int(s[20:23]) if len(s) >= 23 else 0
    return calendar.timegm((y, mo, d, h, mi, se, 0, 0, 0)) * 1000 + ms


# ---------------------------------------------------------------------------
# Metadata
# ---------------------------------------------------------------------------

def load_meta() -> Tuple[Dict[str, dict], Dict[str, Dict[str, dict]], Dict[str, dict]]:
    """Return (games_by_id, rosters_by_game, series_rows)."""
    games: Dict[str, dict] = {}
    with open(meta_dir() / "games.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] != "val":
                continue
            games[r["game_id"]] = r
    rosters: Dict[str, Dict[str, dict]] = defaultdict(dict)
    with open(meta_dir() / "rosters.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] != "val":
                continue
            slot = rosters[r["game_id"]]
            # rosters.csv can repeat a player across feed sessions; keep the
            # first (session 1) record.
            if r["player_id"] not in slot:
                slot[r["player_id"]] = r
    series: Dict[str, dict] = {}
    with open(val_dir() / "series.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            series[r["series_id"]] = r
    return games, rosters, series


def load_series_meta() -> List[dict]:
    """Rows for the derived games table (meta/games.csv + val/series.csv)."""
    series = {}
    with open(val_dir() / "series.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            series[r["series_id"]] = r
    out = []
    with open(meta_dir() / "games.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] != "val":
                continue
            s = series.get(r["series_id"], {})
            out.append({
                "series_id": r["series_id"], "game_id": r["game_id"],
                "game_number": r["game_number"], "map": r["map"], "patch": r["patch"],
                "event": s.get("event", ""), "stage": s.get("stage", ""),
                "scheduled_start": s.get("scheduled_start", ""),
                "started_at": r["started_at"], "team1_id": r["team1_id"],
                "team1_name": r["team1_name"], "team1_side": r["team1_side"],
                "team1_score": r["team1_score"], "team2_id": r["team2_id"],
                "team2_name": r["team2_name"], "team2_side": r["team2_side"],
                "team2_score": r["team2_score"],
                "winner_team_id": r["winner_team_id"],
                "session_valid": r["session_valid"],
            })
    return out


# ---------------------------------------------------------------------------
# Feed extraction
# ---------------------------------------------------------------------------

def _round_num(rid: Optional[str]) -> Optional[int]:
    if not rid or not rid.startswith("round-"):
        return None
    try:
        return int(rid.split("-", 1)[1])
    except ValueError:
        return None


def _harvest_full_state(ss: dict, sides: dict, bounds: dict, round_present: dict) -> None:
    """Pull round sides and map bounds out of a full ``seriesState`` snapshot."""
    for g in ss.get("games") or []:
        gid = g.get("id")
        if not gid:
            continue
        mp = g.get("map") or {}
        if mp.get("name") and mp.get("bounds") and mp["name"] not in bounds:
            bounds[mp["name"]] = mp["bounds"]
        segs = g.get("segments") or []
        if segs:
            last = segs[-1]
            rn = last.get("sequenceNumber")
            teams = last.get("teams") or []
            if rn and teams:
                sm = {t.get("id"): t.get("side") for t in teams if t.get("id") and t.get("side")}
                if len(sm) == 2:
                    sides[(gid, int(rn))] = sm
                    round_present[gid] = round_present.get(gid, 0) + 1


def _extract_feed(sid: str, game_ids: set):
    """Parse one series feed -> (kills, action_starts, round_winner, sides, plant, bounds)."""
    kills: List[list] = []
    action_start: Dict[Tuple[str, int], int] = {}
    round_start: Dict[Tuple[str, int], int] = {}
    round_end: Dict[Tuple[str, int], int] = {}
    round_winner: Dict[Tuple[str, int], str] = {}
    sides: Dict[Tuple[str, int], Dict[str, str]] = {}
    plant: Dict[Tuple[str, int], Tuple[float, float, int]] = {}
    bounds: Dict[str, dict] = {}
    round_present: Dict[str, int] = defaultdict(int)
    cur_game: Optional[str] = None
    cur_round = 0
    path = val_dir() / f"events_{sid}_grid.jsonl.zst"
    with zstandard.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if not any(n in line for n in _NEEDLES):
                continue
            env = json.loads(line)
            occ = iso_ms(env["occurredAt"])
            for e in env["events"]:
                t = e["type"]
                if t == "game-started-round":
                    gid = (e.get("actor") or {}).get("id")
                    if gid:
                        cur_game = gid
                    tg = (e.get("target") or {}).get("state") or {}
                    rn = _round_num(tg.get("id"))
                    if rn is None:
                        rn = cur_round + 1
                    cur_round = rn
                    if cur_game:
                        round_start[(cur_game, rn)] = occ
                    if e.get("includesFullState") and e.get("seriesState"):
                        _harvest_full_state(e["seriesState"], sides, bounds, round_present)
                elif t == "round-ended-freezetime":
                    aid = (e.get("actor") or {}).get("id")
                    rn = _round_num(aid) or cur_round
                    if cur_game:
                        action_start[(cur_game, rn)] = occ
                    if e.get("includesFullState") and e.get("seriesState"):
                        _harvest_full_state(e["seriesState"], sides, bounds, round_present)
                elif t == "team-won-round":
                    tg = (e.get("target") or {}).get("state") or {}
                    rn = _round_num(tg.get("id")) or cur_round
                    if cur_game:
                        winner = (e.get("actor") or {}).get("id")
                        if winner:
                            round_winner[(cur_game, rn)] = winner
                        round_end[(cur_game, rn)] = occ
                    if e.get("includesFullState") and e.get("seriesState"):
                        _harvest_full_state(e["seriesState"], sides, bounds, round_present)
                elif t == "player-completed-plantBomb":
                    st = (e.get("actor") or {}).get("state") or {}
                    pos = (st.get("game") or {}).get("position")
                    if cur_game and pos and (cur_game, cur_round) not in plant:
                        start = action_start.get((cur_game, cur_round), occ)
                        plant[(cur_game, cur_round)] = (pos["x"], pos["y"], occ - start)
                    if e.get("includesFullState") and e.get("seriesState"):
                        _harvest_full_state(e["seriesState"], sides, bounds, round_present)
                elif t == "player-killed-player":
                    if not cur_game or cur_game not in game_ids:
                        continue
                    a = e.get("actor") or {}
                    tg = e.get("target") or {}
                    astate = a.get("state") or {}
                    agame = astate.get("game") or {}
                    pos = agame.get("position") or {}
                    delta = a.get("stateDelta") or {}
                    rdelta = delta.get("round") or {}
                    wk = rdelta.get("weaponKills") or {}
                    weapon = max(wk, key=wk.get) if wk else ""
                    start = action_start.get((cur_game, cur_round), occ)
                    kills.append([
                        sid, cur_game, cur_round, occ - start,
                        a.get("id"), weapon, tg.get("id"),
                        round(pos.get("x", 0.0), 1), round(pos.get("y", 0.0), 1),
                        agame.get("loadoutValue", 0), 1 if rdelta.get("firstKill") else 0,
                    ])
    return kills, action_start, round_end, round_winner, sides, plant, bounds, round_present, round_start


def _fallback_side(start_side: str, rn: int) -> str:
    """Standard VALORANT half-time swap when a round side is missing."""
    other = "defender" if start_side == "attacker" else "attacker"
    if rn <= 12:
        return start_side
    if rn <= 24:
        return other
    # Overtime: teams alternate every round (OT round 25 uses the second-half side).
    return other if (rn - 25) % 2 == 0 else start_side


def extract_series(sid: str, games: Dict[str, dict], rosters: Dict[str, Dict[str, dict]]):
    """Extract casts, kills and rounds for one GRID series."""
    series_games = {gid: g for gid, g in games.items() if g["series_id"] == sid}
    game_ids = set(series_games)
    kills, action_start, round_end, round_winner, sides, plant, bounds, _, round_start = _extract_feed(sid, game_ids)

    # ---- rounds table -----------------------------------------------------
    rounds_rows: List[list] = []
    side_lookup: Dict[Tuple[str, int], Dict[str, str]] = {}
    for gid, g in series_games.items():
        rs = sorted({rn for (gg, rn) in action_start if gg == gid} |
                    {rn for (gg, rn) in round_winner if gg == gid})
        for rn in rs:
            sm = sides.get((gid, rn))
            t1, t2 = g["team1_id"], g["team2_id"]
            if sm:
                t1s = sm.get(t1) or _fallback_side(g["team1_side"], rn)
                t2s = sm.get(t2) or ("defender" if t1s == "attacker" else "attacker")
                side_lookup[(gid, rn)] = {t1: t1s, t2: t2s}
            else:
                t1s = _fallback_side(g["team1_side"], rn)
                t2s = "defender" if t1s == "attacker" else "attacker"
                side_lookup[(gid, rn)] = {t1: t1s, t2: t2s}
            st = action_start.get((gid, rn))
            en = round_end.get((gid, rn))
            dur = (en - st) if (st is not None and en is not None) else ""
            pl = plant.get((gid, rn))
            rounds_rows.append([
                sid, gid, rn, t1, t2, t1s, t2s, round_winner.get((gid, rn), ""),
                dur, 1 if pl else 0,
                round(pl[0], 1) if pl else "", round(pl[1], 1) if pl else "",
                pl[2] if pl else "",
            ])

    # ---- kills table (attach roster identity + side) -----------------------
    kill_rows: List[list] = []
    for k in kills:
        (_, gid, rn, elapsed, pid, weapon, vid, x, y, loadout, first_kill) = k
        rr = rosters.get(gid, {})
        kr = rr.get(pid)
        vr = rr.get(vid)
        if not kr or not vr:
            continue
        sm = side_lookup.get((gid, rn))
        side = sm.get(kr["team_id"], kr["side"]) if sm else kr["side"]
        winner = round_winner.get((gid, rn))
        # Keep only sensible in-round timings (round max is 100 s + plant timeout).
        if elapsed < 0 or elapsed > 160_000:
            continue
        kill_rows.append([
            sid, gid, rn, elapsed, side, kr["team_id"], pid, kr["character_name"],
            weapon, vid, vr["character_name"], x, y, loadout, first_kill,
            1 if (winner and winner == kr["team_id"]) else 0,
        ])

    # ---- casts table (ability supplement) ---------------------------------
    # Round boundaries are the ``game-started-round`` timestamps (freeze time
    # start): placeable utility is often cast during the buy phase, and those
    # casts belong to the upcoming round, not to the round that just ended.
    casts_rows: List[list] = []
    starts_by_game: Dict[str, List[Tuple[int, int]]] = defaultdict(list)
    for (gid, rn), t0 in round_start.items():
        starts_by_game[gid].append((t0, rn))
    for gid in starts_by_game:
        starts_by_game[gid].sort()
    supp_path = supplement_dir() / f"{sid}.jsonl.zst"
    if supp_path.exists():
        with zstandard.open(supp_path, "rt", encoding="utf-8") as f:
            for line in f:
                c = json.loads(line)
                if not c.get("in_grid"):
                    continue
                gid = c.get("game_id")
                if gid not in game_ids:
                    continue
                rr = rosters.get(gid, {})
                pr = rr.get(c.get("player_id"))
                if not pr or not pr.get("character_name"):
                    continue
                q = c.get("quality", "")
                interp = c.get("interpolated")
                fb, fa = c.get("frame_before"), c.get("frame_after")
                frame = None
                if q == "ok":
                    if not interp:
                        continue
                    pos, view = interp["position"], interp["view"]
                    vel = interp.get("velocity") or {}
                elif q == "gap_exceeded":
                    cands = [x for x in (fb, fa) if x]
                    if not cands:
                        continue
                    frame = min(cands, key=lambda x: abs(x.get("offset_ms", 10**9)))
                    pos, view = frame["position"], frame["view"]
                    vel = frame.get("velocity") or {}
                elif q in ("missing_after", "missing_before"):
                    if interp:
                        pos, view = interp["position"], interp["view"]
                        vel = interp.get("velocity") or {}
                    elif fb or fa:
                        frame = fb or fa
                        pos, view = frame["position"], frame["view"]
                        vel = frame.get("velocity") or {}
                    else:
                        continue
                else:  # missing_both / unknown
                    continue
                t = iso_ms(c["occurred_at"])
                starts = starts_by_game.get(gid) or []
                rn = None
                for (st, r) in starts:
                    if st <= t:
                        rn = r
                    else:
                        break
                if rn is None:
                    continue  # before the first round of the map started
                a0 = action_start.get((gid, rn))
                if a0 is None:
                    continue
                elapsed = t - a0
                if elapsed < 0:
                    elapsed = 0.0  # buy-phase placement -> counts as 0 s into the round
                if elapsed > 160_000:
                    continue
                sm = side_lookup.get((gid, rn))
                side = sm.get(pr["team_id"], pr["side"]) if sm else pr["side"]
                winner = round_winner.get((gid, rn))
                casts_rows.append([
                    sid, gid, rn, elapsed, side, pr["team_id"], pr["player_id"],
                    pr["character_name"], c.get("ability") or "", c.get("slot") or "",
                    round(pos["x"], 1), round(pos["y"], 1), round(pos.get("z", 0.0), 1),
                    round(vel.get("x", 0.0), 1), round(vel.get("y", 0.0), 1),
                    round(view.get("x", 0.0), 4), round(view.get("y", 0.0), 4),
                    round(view.get("z", 0.0), 4), q,
                    1 if (winner and winner == pr["team_id"]) else 0,
                ])

    return casts_rows, kill_rows, rounds_rows, bounds


# ---------------------------------------------------------------------------
# Parallel driver
# ---------------------------------------------------------------------------

_WORKER_CTX: dict = {}


def _init_worker(games, rosters, series_ids):
    _WORKER_CTX["games"] = games
    _WORKER_CTX["rosters"] = rosters
    _WORKER_CTX["series_ids"] = series_ids


def _worker_shard(args):
    shard_idx, sids = args
    games = _WORKER_CTX["games"]
    rosters = _WORKER_CTX["rosters"]
    out_dir = cache_dir() / "derived"
    out_dir.mkdir(parents=True, exist_ok=True)
    casts_n = kills_n = rounds_n = 0
    bounds = {}
    t0 = time.time()
    with gzip.open(out_dir / f"casts_{shard_idx}.csv.gz", "wt", newline="", encoding="utf-8") as fc, \
         gzip.open(out_dir / f"kills_{shard_idx}.csv.gz", "wt", newline="", encoding="utf-8") as fk, \
         gzip.open(out_dir / f"rounds_{shard_idx}.csv.gz", "wt", newline="", encoding="utf-8") as fr:
        wc = csv.writer(fc); wk = csv.writer(fk); wr = csv.writer(fr)
        wc.writerow(CAST_COLUMNS); wk.writerow(KILL_COLUMNS); wr.writerow(ROUND_COLUMNS)
        for sid in sids:
            try:
                casts, kills, rounds, b = extract_series(sid, games, rosters)
            except Exception as exc:  # noqa: BLE001 - report and continue
                print(f"[extract] {sid} failed: {exc}", file=sys.stderr)
                continue
            wc.writerows(casts); wk.writerows(kills); wr.writerows(rounds)
            casts_n += len(casts); kills_n += len(kills); rounds_n += len(rounds)
            for k, v in b.items():
                bounds.setdefault(k, v)
    return {"shard": shard_idx, "series": len(sids), "casts": casts_n, "kills": kills_n,
            "rounds": rounds_n, "seconds": round(time.time() - t0, 2), "bounds": bounds}


def run_extract(workers: int = 4, limit: Optional[int] = None, series_subset: Optional[Iterable[str]] = None) -> dict:
    """Extract every VALORANT series into gzipped CSV shards. Returns stats."""
    games, rosters, series = load_meta()
    sids = sorted(series.keys())
    if series_subset is not None:
        sids = [s for s in sids if s in set(series_subset)]
    if limit:
        sids = sids[:limit]
    out_dir = cache_dir() / "derived"
    out_dir.mkdir(parents=True, exist_ok=True)

    # write games table alongside
    with open(out_dir / "games.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=GAME_COLUMNS)
        w.writeheader()
        w.writerows(load_series_meta())

    if workers <= 1:
        _init_worker(games, rosters, sids)
        n = max(1, min(8, (len(sids) + 199) // 200))
        chunks = [list(sids[i::n]) for i in range(n)]
        res = [_worker_shard((i, chunk)) for i, chunk in enumerate(chunks)]
    else:
        n = min(max(workers * 2, 4), 8)
        chunks = [(i, list(sids[i::n])) for i in range(n)]
        with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
                                 initargs=(games, rosters, sids)) as ex:
            res = list(ex.map(_worker_shard, chunks))

    bounds = {}
    for r in res:
        for k, v in r["bounds"].items():
            bounds.setdefault(k, v)
    # clean stale shards from a larger previous run
    used = {r["shard"] for r in res}
    for p in out_dir.glob("casts_*.csv.gz"):
        i = int(p.name.split("_")[1].split(".")[0])
        if i not in used:
            for kind in ("casts", "kills", "rounds"):
                q = out_dir / f"{kind}_{i}.csv.gz"
                if q.exists():
                    q.unlink()
    with open(out_dir / "bounds.json", "w", encoding="utf-8") as f:
        json.dump(bounds, f, indent=1, sort_keys=True)
    stats = {
        "series": sum(r["series"] for r in res),
        "casts": sum(r["casts"] for r in res),
        "kills": sum(r["kills"] for r in res),
        "rounds": sum(r["rounds"] for r in res),
        "seconds": round(sum(r["seconds"] for r in res), 2),
        "bounds": bounds,
    }
    return stats


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Extract GRID VALORANT event tables")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    t0 = time.time()
    st = run_extract(workers=a.workers, limit=a.limit)
    print({k: v for k, v in st.items() if k != "bounds"})
    print("wall", round(time.time() - t0, 1), "s")
