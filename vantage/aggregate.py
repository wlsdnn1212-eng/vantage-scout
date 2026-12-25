"""Stage 2 — aggregate extracted event tables into the VANTAGE data payload.

Everything a coach sees in the dashboard is computed here from the GRID event
tables (Stage 1):

  * ``heat``      per (team × map × side × utility) cast-position grid,
                  round coverage, win context, phase histogram, clustered
                  hotspots (casts / rounds / median time / mean aim) and top
                  casters.
  * ``rounds_den`` rounds + wins per (team × map × side) — the denominator for
                  "share of rounds".
  * ``op``        Operator profiler: kills, possession (held at round start),
                  holder/agent split, phase buckets, per-map view and a
                  kill-position grid per (team × map × side).
  * ``ban``       round win-rate with vs without each agent for a team & side.

All rows from GRID sessions flagged ``session_valid = false`` are excluded.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import re
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path

from .abilities import ABILITY_DESC, CATEGORY_ORDER, classify
from .paths import cache_dir, meta_dir

CELL = 400          # world units per heat-grid cell (4 m)
OFFSET = 20000      # grid origin shift so cells are non-negative
GRID_W = 128
CAST_PHASE_BOUNDS = (15, 30, 45, 60, 90)          # seconds
CAST_PHASE_LABELS = ("0–15s", "15–30s", "30–45s", "45–60s", "60–90s", "90s+")
OP_PHASE_BOUNDS = (20, 40, 60, 100)
OP_PHASE_LABELS = ("0–20s", "20–40s", "40–60s", "60–100s", "100s+")
MAX_HOTSPOTS = 4
MIN_HOTSPOT_CASTS = 2
MAX_PLAYERS_PER_GROUP = 2

SIDE_LETTER = {"attacker": "a", "defender": "d"}
SIDE_WORD = {"a": "attacker", "d": "defender"}


def cell_of(x: float, y: float) -> int:
    cx = int((x + OFFSET) // CELL)
    cy = int((y + OFFSET) // CELL)
    if cx < 0 or cy < 0 or cx >= GRID_W or cy >= GRID_W:
        return -1
    return cy * GRID_W + cx


def phase_of(elapsed_ms: float, bounds) -> int:
    s = elapsed_ms / 1000.0
    for i, b in enumerate(bounds):
        if s < b:
            return i
    return len(bounds)


def _clean_desc(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s or "")
    return re.sub(r"\s+", " ", s).strip()


def _load_json(path: Path):
    return json.load(open(path, encoding="utf-8"))


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _cluster_cells(cells: Counter):
    """8-neighbour flood fill over occupied grid cells.

    Returns a list of clusters: each is a list of (cell_id, count) and the
    mapping cell_id -> cluster index."""
    occupied = {cid: n for cid, n in cells.items() if n > 0}
    cid_to_cluster = {}
    clusters = []
    for cid in occupied:
        if cid in cid_to_cluster:
            continue
        cidx = len(clusters)
        stack = [cid]
        cid_to_cluster[cid] = cidx
        members = []
        while stack:
            cur = stack.pop()
            members.append((cur, occupied[cur]))
            cy, cx = divmod(cur, GRID_W)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < GRID_W and 0 <= nx < GRID_W and 0 <= ny and 0 <= nx:
                        nid = ny * GRID_W + nx
                        if nid in occupied and nid not in cid_to_cluster:
                            cid_to_cluster[nid] = cidx
                            stack.append(nid)
        clusters.append(members)
    return clusters, cid_to_cluster


def build_aggregate(out_path: Path | None = None, with_ban: bool = True) -> dict:
    t_start = time.time()
    der = cache_dir() / "derived"
    data_root = Path(__file__).resolve().parent / "data"
    mapmeta = _load_json(data_root / "mapmeta.json")
    agentmeta = _load_json(data_root / "agentmeta.json")

    # ---------------------------------------------------------------- games --
    games = {}
    with open(der / "games.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            games[r["game_id"]] = r
    valid_gids = {gid for gid, g in games.items() if g["session_valid"] == "True"}
    map_ids = sorted({g["map"] for g in games.values()})
    maps_order = [m["id"] for m in mapmeta if m["id"] in map_ids]
    map_idx = {mid: i for i, mid in enumerate(maps_order)}
    maps_out = []
    for mid in maps_order:
        m = next(x for x in mapmeta if x["id"] == mid)
        maps_out.append({
            "id": mid, "name": m["name"], "img": m["img"], "size": m["size"],
            "tf": m["tf"], "callouts": m["callouts"],
            "games": sum(1 for g in games.values() if g["map"] == mid and g["game_id"] in valid_gids),
        })

    # ---------------------------------------------------------------- teams --
    teams_meta = {}
    try:
        with open(meta_dir() / "teams.csv", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["title"] == "val":
                    teams_meta[r["team_id"]] = r
    except FileNotFoundError:
        pass

    team_events = defaultdict(set)
    team_games = Counter()
    for gid, g in games.items():
        if gid not in valid_gids:
            continue
        for tid in (g["team1_id"], g["team2_id"]):
            team_events[tid].add(g["event"])
            team_games[tid] += 1
    team_names = {}
    for tid in team_games:
        if tid in teams_meta and teams_meta[tid].get("name"):
            team_names[tid] = teams_meta[tid]["name"]
    # fall back to the most recent name seen in games rows
    for g in sorted(games.values(), key=lambda x: x["started_at"]):
        if g["game_id"] not in valid_gids:
            continue
        team_names.setdefault(g["team1_id"], g["team1_name"])
        team_names.setdefault(g["team2_id"], g["team2_name"])

    # ------------------------------------------------------- rosters / names --
    roster_name = {}          # player_id -> most recent name
    roster_team = {}          # player_id -> latest team id
    comp_by_game = defaultdict(lambda: defaultdict(set))  # game -> team -> agents
    roster_rows = []
    with open(meta_dir() / "rosters.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["title"] != "val":
                continue
            if r["game_id"] not in valid_gids:
                continue
            roster_rows.append(r)
            if r.get("player_name"):
                roster_name[r["player_id"]] = r["player_name"]
            roster_team[r["player_id"]] = r["team_id"]
            if r.get("character_name"):
                comp_by_game[r["game_id"]][r["team_id"]].add(r["character_name"])

    # ------------------------------------------------------- round index/den --
    round_key = {}       # (game_id, round) -> int
    round_info = []      # [rid, gid, map_idx, team1, team2, side1, side2, winner]
    for p in sorted(der.glob("rounds_*.csv.gz")):
        with gzip.open(p, "rt", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                gid = r["game_id"]
                if gid not in valid_gids:
                    continue
                g = games[gid]
                mi = map_idx[g["map"]]
                t1, t2 = r["team1_id"], r["team2_id"]
                s1 = SIDE_LETTER.get(r["team1_side"], "a")
                s2 = SIDE_LETTER.get(r["team2_side"], "d")
                win = r["winner_team_id"]
                rk = len(round_info)
                round_key[(gid, int(r["round"]))] = rk
                round_info.append([rk, gid, mi, t1, t2, s1, s2, win])

    # rounds + wins per (team, map, side) and team totals
    rounds_den = defaultdict(lambda: [0, 0])
    for r in round_info:
        rk, gid, mi, t1, t2, s1, s2, win = r
        for tid, sd in ((t1, s1), (t2, s2)):
            cell = rounds_den[f"{tid}|{mi}|{sd}"]
            cell[0] += 1
            if win == tid:
                cell[1] += 1
    team_rounds = defaultdict(lambda: [0, 0])
    for r in round_info:
        rk, gid, mi, t1, t2, s1, s2, win = r
        for tid in (t1, t2):
            team_rounds[tid][0] += 1
            if win == tid:
                team_rounds[tid][1] += 1

    # ------------------------------------------------------------- utilities --
    util_counts = Counter()
    for p in sorted(der.glob("casts_*.csv.gz")):
        with gzip.open(p, "rt", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["game_id"] not in valid_gids:
                    continue
                util_counts[(r["agent"], r["ability"])] += 1

    agent_names = {a["id"]: a["name"] for a in agentmeta}
    # ability name / description lookup from valorant-api metadata
    api_ability = {}
    for a in agentmeta:
        for ab in a["abilities"]:
            api_ability[(a["id"], ab["key"])] = ab

    utils_sorted = sorted(util_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    utils = []
    util_idx = {}
    for (agent, ab), n in utils_sorted:
        cat_agent, cat = classify(ab)
        ameta = api_ability.get((agent, _norm(ab)))
        name = ameta["name"] if ameta and ameta.get("name") else _display_fallback(ab)
        desc = _clean_desc(ameta["desc"]) if ameta and ameta.get("desc") else ABILITY_DESC.get(ab, "")
        ui = len(utils)
        util_idx[(agent, ab)] = ui
        utils.append({
            "id": f"{agent}:{ab}", "a": agent, "aName": agent_names.get(agent, agent.title()),
            "ab": ab, "name": name, "cat": cat, "desc": desc, "n": n,
        })
    # agents that appear (ordered by utility casts)
    agent_casts = Counter()
    for (agent, ab), n in util_counts.items():
        agent_casts[agent] += n
    agents_out = []
    agent_idx = {}
    for agent, n in agent_casts.most_common():
        am = next((x for x in agentmeta if x["id"] == agent), None)
        ai = len(agents_out)
        agent_idx[agent] = ai
        agents_out.append({"id": agent, "name": agent_names.get(agent, agent.title()),
                           "icon": am["icon"] if am else "", "casts": n,
                           "utils": [i for i, u in enumerate(utils) if u["a"] == agent]})

    # ------------------------------------------------------------ casts pass 1
    # group: team|map|side|util -> dict(n, r set, w set, s set, ph, cells Counter,
    #                                    players Counter)
    groups = {}
    player_counts = Counter()
    cast_quality = Counter()

    def gkey(ti, mi, sd, ui):
        return f"{ti}|{mi}|{sd}|{ui}"

    with_gid_idx = {gid: i for i, gid in enumerate(games)}

    # We iterate casts twice: first to build grids & sets, second for cluster stats.
    # To keep memory bounded we store only what is necessary.
    phase_seq = []
    for p in sorted(der.glob("casts_*.csv.gz")):
        with gzip.open(p, "rt", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                gid = r["game_id"]
                if gid not in valid_gids:
                    continue
                g = games[gid]
                mi = map_idx[g["map"]]
                ui = util_idx.get((r["agent"], r["ability"]))
                if ui is None:
                    continue
                sd = SIDE_LETTER.get(r["side"], "a")
                k = gkey(r["team_id"], mi, sd, ui)
                G = groups.get(k)
                if G is None:
                    G = {"n": 0, "r": set(), "w": 0, "s": set(), "ph": [0] * 6,
                         "cells": Counter(), "players": Counter()}
                    groups[k] = G
                G["n"] += 1
                rk = round_key.get((gid, int(r["round"])))
                if rk is not None:
                    G["r"].add(rk)
                    if r["team_won"] == "1" and rk not in G.setdefault("_wset", set()):
                        G["_wset"].add(rk)
                G["s"].add(r["series_id"])
                G["ph"][phase_of(float(r["elapsed_ms"]), CAST_PHASE_BOUNDS)] += 1
                cid = cell_of(float(r["x"]), float(r["y"]))
                if cid >= 0:
                    G["cells"][cid] += 1
                G["players"][r["player_id"]] += 1
                player_counts[r["player_id"]] += 1
                cast_quality[r["quality"]] += 1

    print(f"[aggregate] groups {len(groups)} built in {time.time() - t_start:.1f}s")

    # ------------------------------------------------------------ clusters --
    for k, G in groups.items():
        G["w"] = len(G.get("_wset", ()))
        clusters, cid_to_cluster = _cluster_cells(G["cells"])
        G["_clusters"] = clusters
        G["_cid"] = cid_to_cluster
        G["_cl_stats"] = [{"n": 0, "sx": 0.0, "sy": 0.0, "dx": 0.0, "dy": 0.0,
                           "times": [], "r": set(), "players": Counter()} for _ in clusters]

    # ------------------------------------------------------------ casts pass 2
    for p in sorted(der.glob("casts_*.csv.gz")):
        with gzip.open(p, "rt", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                gid = r["game_id"]
                if gid not in valid_gids:
                    continue
                g = games[gid]
                mi = map_idx[g["map"]]
                ui = util_idx.get((r["agent"], r["ability"]))
                if ui is None:
                    continue
                sd = SIDE_LETTER.get(r["side"], "a")
                k = gkey(r["team_id"], mi, sd, ui)
                G = groups.get(k)
                if G is None:
                    continue
                x, y = float(r["x"]), float(r["y"])
                cid = cell_of(x, y)
                c = G["_cid"].get(cid)
                if c is None:
                    continue
                cs = G["_cl_stats"][c]
                cs["n"] += 1
                cs["sx"] += x
                cs["sy"] += y
                cs["dx"] += float(r["dirx"])
                cs["dy"] += float(r["diry"])
                cs["times"].append(float(r["elapsed_ms"]))
                rk = round_key.get((gid, int(r["round"])))
                if rk is not None:
                    cs["r"].add(rk)
                cs["players"][r["player_id"]] += 1

    print(f"[aggregate] cluster pass done in {time.time() - t_start:.1f}s")

    # ---------------------------------------------------------- finalize heat --
    player_idx = {}
    players_out = []
    for pid, n in player_counts.most_common():
        player_idx[pid] = len(players_out)
        players_out.append({"id": pid, "name": roster_name.get(pid, pid),
                            "team": roster_team.get(pid, "")})

    heat = {}
    for k, G in groups.items():
        clusters = G["_clusters"]
        stats = G["_cl_stats"]
        cand = [i for i in range(len(clusters)) if stats[i]["n"] >= MIN_HOTSPOT_CASTS]
        if not cand and stats:
            cand = [max(range(len(stats)), key=lambda i: stats[i]["n"])] if any(s["n"] for s in stats) else []
        order = sorted(cand, key=lambda i: -stats[i]["n"])[:MAX_HOTSPOTS]
        hs = []
        for i in order:
            s = stats[i]
            if s["n"] == 0:
                continue
            members = clusters[i]
            wsum = sum(n for _, n in members)
            ccx = sum((cid % GRID_W) * n for cid, n in members) / wsum
            ccy = sum((cid // GRID_W) * n for cid, n in members) / wsum
            cidx = int(cy_round(ccy)) * GRID_W + int(cy_round(ccx))
            tmed = int(round(statistics.median(s["times"]) / 1000.0)) if s["times"] else 0
            hs.append([
                cidx, s["n"], len(s["r"]), tmed,
                int(round(s["dx"] / s["n"] * 100)), int(round(s["dy"] / s["n"] * 100)),
            ])
        ptop = [[player_idx[pid], n] for pid, n in G["players"].most_common(MAX_PLAYERS_PER_GROUP)
                if pid in player_idx]
        cells_flat = []
        for cid, n in sorted(G["cells"].items()):
            cells_flat.extend([cid, n])
        heat[k] = {
            "n": G["n"], "r": len(G["r"]), "w": G["w"], "s": len(G["s"]),
            "ph": G["ph"], "c": cells_flat, "h": hs, "p": ptop,
        }

    # free big temporaries
    for G in groups.values():
        G.pop("_clusters", None); G.pop("_cid", None); G.pop("_cl_stats", None); G.pop("_wset", None)

    # ------------------------------------------------------------ operator --
    op_team = defaultdict(lambda: {
        "k": 0, "ok": 0, "ph": [0] * 5, "holders": Counter(), "agents": Counter(),
        "maps": defaultdict(lambda: {"k": 0, "ok": 0}),
    })
    op_heat = defaultdict(lambda: {"n": 0, "c": Counter(), "ph": [0] * 5})
    op_total_kills = 0
    op_total_k = 0
    kill_weapon = Counter()

    # rounds held / won by team-map-side & team
    held_rounds = defaultdict(set)   # team -> set(round key)
    held_win = defaultdict(int)
    held_ms = defaultdict(lambda: {"rh": set(), "rw": set()})   # team|map|side
    holders_rounds = defaultdict(Counter)  # team -> player -> rounds
    holder_agents = defaultdict(Counter)
    op_poss_rows = 0
    for p in sorted(der.glob("op_poss_*.csv.gz")):
        with gzip.open(p, "rt", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                gid = r["game_id"]
                if gid not in valid_gids:
                    continue
                rk = round_key.get((gid, int(r["round"])))
                if rk is None:
                    continue
                op_poss_rows += 1
                tid = r["team_id"]
                g = games[gid]
                mi = map_idx[g["map"]]
                info = round_info[rk]
                s1 = info[5]; side = s1 if tid == info[3] else info[6]
                k3 = f"{tid}|{mi}|{side}"
                held_rounds[tid].add(rk)
                held_ms[k3]["rh"].add(rk)
                held_ms[k3].setdefault("rwset", set())
                if info[7] == tid:
                    held_ms[k3]["rwset"].add(rk)
                holders_rounds[tid][r["player_id"]] += 1
                holder_agents[tid][r["agent"]] += 1

    # per-round held dedupe per team (already set). Now kills.
    for p in sorted(der.glob("kills_*.csv.gz")):
        with gzip.open(p, "rt", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                gid = r["game_id"]
                if gid not in valid_gids:
                    continue
                g = games[gid]
                mi = map_idx[g["map"]]
                tid = r["team_id"]
                sd = SIDE_LETTER.get(r["side"], "a")
                weapon = r["weapon"]
                kill_weapon[weapon] += 1
                op_total_kills += 1
                T = op_team[tid]
                T["k"] += 1
                T["maps"][mi]["k"] += 1
                if weapon == "operator":
                    op_total_k += 1
                    T["ok"] += 1
                    T["maps"][mi]["ok"] += 1
                    T["ph"][phase_of(float(r["elapsed_ms"]), OP_PHASE_BOUNDS)] += 1
                    T["holders"][r["player_id"]] += 1
                    T["agents"][r["agent"]] += 1
                    hkey = f"{tid}|{mi}|{sd}"
                    H = op_heat[hkey]
                    H["n"] += 1
                    H["ph"][phase_of(float(r["elapsed_ms"]), OP_PHASE_BOUNDS)] += 1
                    cid = cell_of(float(r["x"]), float(r["y"]))
                    if cid >= 0:
                        H["c"][cid] += 1

    # ------------------------------------------------------------- ban stats --
    ban = {}
    if with_ban:
        # rounds by team/side totals and with-agent counts
        tot = defaultdict(lambda: [0, 0])                   # ti|side -> [r, w]
        withag = defaultdict(lambda: defaultdict(lambda: [0, 0]))  # ti|side -> agent -> [r,w]
        for info in round_info:
            rk, gid, mi, t1, t2, s1, s2, win = info
            comp = comp_by_game.get(gid, {})
            for tid, sd in ((t1, s1), (t2, s2)):
                key = f"{tid}|{sd}"
                tot[key][0] += 1
                if win == tid:
                    tot[key][1] += 1
                for ag in comp.get(tid, ()):
                    wa = withag[key][ag]
                    wa[0] += 1
                    if win == tid:
                        wa[1] += 1
        for key, agents in withag.items():
            tr, tw = tot[key]
            out = {}
            for ag, (wr, ww) in agents.items():
                if ag not in agent_idx:
                    continue
                if wr < 3:
                    continue
                out[agent_idx[ag]] = [wr, ww, tr - wr, tw - ww]
            if out:
                ban[key] = out

    # ------------------------------------------------------------ assemble --
    # team list ordered by casts desc
    team_casts = Counter()
    for k, H in heat.items():
        team_casts[k.split("|")[0]] += H["n"]
    team_order = sorted(team_games.keys(), key=lambda t: (-team_casts.get(t, 0), team_names.get(t, t)))
    team_out = []
    team_idx = {}
    for i, tid in enumerate(team_order):
        team_idx[tid] = i
        team_out.append({
            "id": tid, "name": team_names.get(tid, tid),
            "c9": 1 if team_names.get(tid) in ("Cloud9", "Cloud9 GC") else 0,
            "games": team_games[tid],
            "rounds": team_rounds[tid][0], "wins": team_rounds[tid][1],
            "casts": team_casts.get(tid, 0),
            "events": sorted(team_events[tid]),
            "series": len({games[g]["series_id"] for g in valid_gids
                           if games[g]["team1_id"] == tid or games[g]["team2_id"] == tid}),
        })

    # remap keys from team_id to team index for compactness
    def remap_heat():
        out = {}
        for k, H in heat.items():
            tid, mi, sd, ui = k.split("|")
            out[f"{team_idx[tid]}|{mi}|{sd}|{ui}"] = H
        return out

    heat_out = remap_heat()

    def remap_den():
        out = {}
        for k, (rr, ww) in rounds_den.items():
            tid, mi, sd = k.split("|")
            out[f"{team_idx[tid]}|{mi}|{sd}"] = [rr, ww]
        return out

    den_out = remap_den()

    op_team_out = {}
    for tid, T in op_team.items():
        if tid not in team_idx:
            continue
        # rounds held (team total) from held_rounds
        rh = len(held_rounds.get(tid, ()))
        op_team_out[str(team_idx[tid])] = {
            "k": T["k"], "ok": T["ok"], "ph": T["ph"],
            "hold": [[player_idx.get(pid, -1), n] for pid, n in
                     holders_rounds[tid].most_common(8) if pid in player_idx],
            "ag": [[agent_idx.get(a, -1), n] for a, n in holder_agents[tid].most_common(6)
                   if a in agent_idx],
            "killHolders": [[player_idx.get(pid, -1), n] for pid, n in T["holders"].most_common(6)
                            if pid in player_idx],
            "killAgents": [[agent_idx.get(a, -1), n] for a, n in T["agents"].most_common(6)
                           if a in agent_idx],
            "rh": rh,
            "maps": {str(mi): {"k": v["k"], "ok": v["ok"]} for mi, v in T["maps"].items()},
        }

    op_heat_out = {}
    for k3, H in op_heat.items():
        tid, mi, sd = k3.split("|")
        if tid not in team_idx:
            continue
        hm = held_ms.get(k3, {"rh": set(), "rwset": set()})
        cells_flat = []
        for cid, n in sorted(H["c"].items()):
            cells_flat.extend([cid, n])
        op_heat_out[f"{team_idx[tid]}|{mi}|{sd}"] = {
            "n": H["n"], "ph": H["ph"], "c": cells_flat,
            "rh": len(hm.get("rh", ())), "rw": len(hm.get("rwset", ())),
        }

    # add held-round counts for (team,map,side) even when no operator kills there
    for k3, hm in held_ms.items():
        tid, mi, sd = k3.split("|")
        if tid not in team_idx:
            continue
        kk = f"{team_idx[tid]}|{mi}|{sd}"
        if kk not in op_heat_out:
            op_heat_out[kk] = {"n": 0, "ph": [0] * 5, "c": [], "rh": len(hm["rh"]), "rw": len(hm.get("rwset", ()))}
        else:
            op_heat_out[kk]["rh"] = len(hm["rh"])
            op_heat_out[kk]["rw"] = len(hm.get("rwset", ()))

    # team-level held rounds & wins
    for tid in team_order:
        rset = held_rounds.get(tid, set())
        T = op_team_out.get(str(team_idx[tid]))
        if T is None:
            continue
        wins = 0
        for rk in rset:
            if round_info[rk][7] == tid:
                wins += 1
        T["rw"] = wins

    # ban remap team_id -> team idx
    ban_out = {}
    for key, agents in ban.items():
        tid, sd = key.split("|")
        ban_out[f"{team_idx[tid]}|{sd}"] = {str(a): v for a, v in agents.items()}

    # ------------------------------------------------------------------ meta --
    total_series = len({g["series_id"] for g in games.values()})
    valid_series = len({games[g]["series_id"] for g in valid_gids})
    starts = [g["started_at"] for g in games.values() if g["started_at"]]
    meta = {
        "generated": time.strftime("%Y-%m-%d"),
        "window": {"from": min(starts)[:10] if starts else "", "to": max(starts)[:10] if starts else ""},
        "dataset": {
            "series_total": total_series, "series_valid": valid_series,
            "games_total": len(games), "games_valid": len(valid_gids),
            "rounds_valid": len(round_info),
            "casts": int(sum(u["n"] for u in utils)),
            "kills": op_total_kills, "operator_kills": op_total_k,
            "op_possessions": op_poss_rows,
            "teams": len(team_out), "maps": len(maps_out),
            "events": len({g["event"] for g in games.values() if g["game_id"] in valid_gids}),
            "patches": len({g["patch"] for g in games.values() if g["game_id"] in valid_gids}),
            "players": len(players_out), "utilities": len(utils), "agents": len(agents_out),
            "grid_cell_units": CELL,
            "hotspot_clusters": sum(len(h["h"]) for h in heat_out.values()),
            "groups": len(heat_out),
        },
        "quality": dict(cast_quality),
        "cast_phases": list(CAST_PHASE_LABELS),
        "op_phases": list(OP_PHASE_LABELS),
        "category_order": CATEGORY_ORDER,
        "weapons": kill_weapon.most_common(20),
        "notes": [
            "Casts use the GRID ability-position supplement (interpolated caster position/aim at cast).",
            "Landing positions are NOT provided by GRID; hotspots are cast positions, not detonation points.",
            "Only sessions GRID marks valid are aggregated.",
        ],
    }

    payload = {
        "meta": meta, "maps": maps_out, "teams": team_out,
        "agents": agents_out, "utils": utils, "players": players_out,
        "rounds_den": den_out, "heat": heat_out, "op": {
            "team": op_team_out, "heat": op_heat_out,
        }, "ban": ban_out,
        "grid": {"cell": CELL, "offset": OFFSET, "w": GRID_W},
    }
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, separators=(",", ":"), ensure_ascii=False)
        print(f"[aggregate] wrote {out_path} ({out_path.stat().st_size / 1e6:.1f} MB raw) in {time.time() - t_start:.1f}s")
    return payload


def tid_plant_team(r: dict, g: dict) -> str:
    """Attacking team of a round (the plant is always made by the attack side)."""
    return r["team1_id"] if r["team1_side"] == "attacker" else r["team2_id"]


def cy_round(v: float) -> int:
    return int(math.floor(v + 0.5))


def _display_fallback(ab: str) -> str:
    return " ".join(w.capitalize() for w in ab.replace("_", "-").split("-"))


if __name__ == "__main__":
    p = Path(__file__).resolve().parent.parent / "demo" / "data.json"
    build_aggregate(p)
