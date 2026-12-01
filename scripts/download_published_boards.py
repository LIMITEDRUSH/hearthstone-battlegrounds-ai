"""Archive and validate the real-game data files published in four Git repositories."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


DEFAULT_ROOT = Path.home() / ".local/share/heartstone-stage-a/real-board-downloads/published"
LEDGER = "crates/bg-parser/tests/data/real/"
GOLDEN = "Tests/TavernEngineTests/Golden/"
SOURCES = {
    "tavern-ledger": ("KBroneZ/tavern-ledger", "70ad9fb90f8fba32b3ea9bfe658701870715b419", [
        "crates/combat-sim/tests/corpus/corpus.jsonl.gz",
        *[LEDGER + name + suffix for name in (
            "b253216_duos", "b253216_duos_gifts", "b253216_duos_rally", "b253216_solo",
            "b254477_duos", "b254477_solo", "b255790_duos", "b255790_p37_duos",
        ) for suffix in (".json", ".log")],
    ]),
    "tavern-lens": ("PeytonNowlin/Tavern-Lens", "d0c86c655e27630a112365e6678674b818a88cf3", [
        GOLDEN + name for name in (
            "full-game.json", "truncated-game.json", "builds-full-game.json", "builds-truncated-game.json",
            "Combat/full-game-turn-11.input.json", "Combat/truncated-game-turn-4.input.json",
            "Bookmarks/full-game-turn-11-recruit-advice.json", "Bookmarks/full-game-turn-6-combat.json",
            "Advisor/full-game-advice.json", "Advisor/full-game-turn-11-actual-opponent.advice.json",
            "Advisor/full-game-turn-11-actual-opponent.request.json",
        )
    ]),
    "hsbrsim": ("Gallo13th/HSBRSIM", "328d0e0959055a6e80e25f92aad972981259b10c", [
        "data/firestone_bc/bc_samples.jsonl.gz", "data/firestone_bc/bc_parse_stats.json",
        "data/firestone_bc/SCHEMA.md", "data/firestone_replays/firestone_recent_actions.jsonl.gz",
        "data/firestone_replays/README.md", "data/real_library/library_firestone_recent_stats.json",
        "data/human_bc/win_games.jsonl.gz",
        *["data/real_library/data/trajectories_real/" + name + ".json" for name in
          ("bg_20260529_214109_6269", "bg_20260529_222949_7253", "bg_20260529_230154_2751")],
    ]),
    "replay-final": ("aferna6-cell/Replay", "07d748c37a517235921dee035bec451c6e40bb4f", [
        "data/stats/firestone_final_boards.json", "data/stats/firestone_pace.json",
        "data/stats/firestone_comp_stats.json",
    ]),
}


def atomic_json(path, obj):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as out:
        json.dump(obj, out, ensure_ascii=False, indent=2)
        out.write("\n")
    os.replace(out.name, path)


def fetch(root, group, repo, rev, path, previous):
    rel = group + "/" + path
    dest = root / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://raw.githubusercontent.com/{repo}/{rev}/{path}"
    if dest.is_file() and rel in previous:
        actual = hashlib.sha256(dest.read_bytes()).hexdigest()
        if actual == previous[rel]["sha256"] and url == previous[rel]["url"]:
            return previous[rel]
    for attempt in range(3):
        tmp = None
        try:
            with urlopen(url, timeout=45) as source, tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as out:
                tmp = Path(out.name)
                shutil.copyfileobj(source, out)
                size = source.headers.get("Content-Length")
            if size is not None and tmp.stat().st_size != int(size):
                raise OSError(f"incomplete download {rel}")
            if not tmp.stat().st_size:
                raise OSError(f"empty download {rel}")
            if path.endswith(".json"):
                json.loads(tmp.read_bytes())
            if path.endswith(".gz"):
                with gzip.open(tmp, "rb") as stream:
                    for line in stream:
                        json.loads(line)
            sha = hashlib.sha256(tmp.read_bytes()).hexdigest()
            os.replace(tmp, dest)
            return {"path": rel, "url": url, "bytes": dest.stat().st_size, "sha256": sha}
        except (HTTPError, URLError, OSError) as err:
            if isinstance(err, HTTPError) and err.code < 500:
                raise
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)


def index_actions(base):
    paths = sorted(base.rglob("*.jsonl.gz"))
    all_ids = set()
    summary = {}
    end_turn_rows = {}
    for path in paths:
        counts, builds = Counter(), Counter()
        games, turns = set(), set()
        with gzip.open(path, "rb") as stream:
            for line in stream:
                row = json.loads(line)
                counts["actions"] += 1
                cards = row.get("board_cards") or []
                if cards:
                    counts["actions_with_own_board_ids"] += 1
                if len(cards) > 7:
                    counts["actions_with_more_than_seven_board_items"] += 1
                gid = row.get("game_id")
                if gid:
                    games.add(gid)
                    turns.add((gid, row.get("turn")))
                    if row.get("action_type") == "end_turn" and row.get("turn", 0) > 0:
                        key = (path.name, gid, row["turn"])
                        end_turn_rows[key] = {
                            "archive": path.name, "game_id": gid, "turn": row["turn"], "card_ids": cards,
                            "tier": row.get("tier"), "build": row.get("build_number"),
                        }
                if row.get("build_number") is not None:
                    builds[str(row["build_number"])] += 1
        summary[path.name] = {**counts, "distinct_game_ids": len(games), "distinct_game_turns": len(turns),
                              "action_counts_by_reported_build": builds}
        all_ids.update(games)
    valid = (row for row in end_turn_rows.values()
             if 1 <= len(row["card_ids"]) <= 7 and all(isinstance(c, str) and c.strip() for c in row["card_ids"]))
    written = write_json_lines(base.parent / "own-end-turn-card-ids.jsonl.gz", valid)
    return {"files": summary, "distinct_game_ids_in_identified_archives": len(all_ids),
            "distinct_end_turns": len(end_turn_rows), "nonempty_end_turn_rows_with_1_to_7_card_ids": written}


def write_json_lines(path, rows):
    """Replace the compressed file only after the gzip footer is written."""
    count = 0
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temp_path = Path(out.name)
        with gzip.GzipFile(filename="", fileobj=out, mode="wb", mtime=0) as compressed:
            for row in rows:
                compressed.write(json.dumps(row, separators=(",", ":")).encode() + b"\n")
                count += 1
    os.replace(temp_path, path)
    return count


def ledger_opponents(fights):
    for fight in fights:
        for rnd in fight["report"]["rounds"]:
            for seat in rnd["entries"]:
                if seat.get("side") == "opponent" and seat.get("board"):
                    yield {
                        "source": "tavern-ledger", "combat_id": fight["id"], "build": fight["build"],
                        "mode": fight["mode"], "turn": rnd["number"], "hero": seat.get("hero"),
                        "seat_in_source": seat.get("player_id"), "timing": "first_attack",
                        "minions": seat["board"],
                    }


def summarize(root):
    corpus = root / "tavern-ledger/crates/combat-sim/tests/corpus/corpus.jsonl.gz"
    with gzip.open(corpus, "rb") as src:
        fights = [json.loads(row) for row in src]
    if len(fights) != len({f["id"] for f in fights}):
        raise ValueError("duplicate battle IDs")
    boards = list(ledger_opponents(fights))
    write_json_lines(root / "ledger-opponent-boards.jsonl.gz", boards)
    fixture_json = sorted((root / "tavern-ledger" / LEDGER).glob("*.json"))
    fixture_games = [game for path in fixture_json for game in json.loads(path.read_bytes())]
    final = json.loads((root / "replay-final/data/stats/firestone_final_boards.json").read_bytes())
    return {
        "ledger": {"distinct_combats": len(fights), "combats_by_mode": Counter(f["mode"] for f in fights),
                   "combats_by_build": Counter(str(f["build"]) for f in fights),
                   "parser_log_json_pairs": len(fixture_json), "parser_game_records": len(fixture_games),
                   "nonempty_opponent_board_entries_by_mode": Counter(b["mode"] for b in boards),
                   "minion_entries": sum(len(b["minions"]) for b in boards)},
        "lens": {"recorded_source_games": 2, "combat_inputs": len(list((root / "tavern-lens" / GOLDEN / "Combat").glob("*.json")))},
        "hsbrsim": index_actions(root / "hsbrsim"),
        "replay_final": {"archetypes": len(final["boards"]),
                         "example_boards": sum(len(row["examples"]) for row in final["boards"])},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    root = parser.parse_args().root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    manifest = root / "manifest.json"
    previous = {v["path"]: v for v in json.loads(manifest.read_bytes())["files"]} if manifest.exists() else {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(fetch, root, group, repo, rev, path, previous)
                for group, (repo, rev, paths) in SOURCES.items() for path in paths]
        files = [job.result() for job in jobs]
    summary = summarize(root)
    derived = [{"path": p.name, "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
               for p in (root / "ledger-opponent-boards.jsonl.gz", root / "own-end-turn-card-ids.jsonl.gz")]
    atomic_json(manifest, {"files": files, "derived_files": derived, "counts": summary,
                           "total_download_bytes": sum(f["bytes"] for f in files)})
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
