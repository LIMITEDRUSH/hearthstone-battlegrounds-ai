"""Archive BattleBytes' public winning boards and their linked game replays."""

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
import re
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser


SITE = "https://battlebytes.net"
AGENT = "HeartstoneResearch/1.0 (public replay archive)"
REPLAY = re.compile(r"/data/replays/([0-9a-f]+)\.json")


class BoardIndex(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = set()

    def handle_starttag(self, tag, attrs):
        path = dict(attrs).get("data-replay")
        if path and REPLAY.fullmatch(path):
            self.paths.add(path)


def fetch(path, robots=None):
    url = SITE + path
    if robots and not robots.can_fetch(AGENT, url):
        raise ValueError(f"robots.txt disallows {path}")
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=30) as response:
                return response.read()
        except HTTPError as error:
            if error.code not in (500, 502, 503, 504) or attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def store(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        tmp = Path(f.name)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def serialize(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def extract_board(replay, game, round_data, side):
    fight = round_data.get("fight") or {}
    enemy = fight.get("opp") or {}
    if side == "opponent":
        board, tier, hero = enemy.get("board"), enemy.get("tier"), enemy.get("hero")
    else:
        board, tier, hero = fight.get("ours"), round_data.get("tier"), replay.get("hero")
    if not isinstance(board, list):
        return None
    minions = []
    for position, (_, card, attack, health, golden, keywords) in enumerate(board, 1):
        if not isinstance(card, str) or not card or golden not in (0, 1):
            raise ValueError(f"unrecognized minion in {game}, turn {round_data['t']}")
        minions.append({"position": position, "card_id": card, "attack": attack,
                        "health": health, "golden": bool(golden), "keywords": keywords})
    return {"source": "battlebytes", "game": game, "turn": round_data["t"], "side": side,
            "hero": hero, "tier": tier, "minions": minions,
            "timing": "published fight opening board; exact relation to start-of-combat effects unverified"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    raw_robots = fetch("/robots.txt")
    robots = RobotFileParser()
    robots.parse(raw_robots.decode().splitlines())
    listing = fetch("/boards/", robots)
    raw_stats = fetch("/data/stats.json", robots)
    stats = json.loads(raw_stats)
    index = BoardIndex()
    index.feed(listing.decode())
    if not index.paths or not stats.get("boards"):
        raise ValueError("Empty board index or stats payload")
    published = stats["meta"]["generated"][:10]
    digest = hashlib.sha256(listing + raw_stats).hexdigest()[:16]
    snapshot = args.output / "snapshots" / f"{published}-{digest}"
    store(snapshot / "boards.html", listing)
    store(snapshot / "stats.json", raw_stats)
    store(snapshot / "robots.txt", raw_robots)
    rows = {"opponent": [], "own": []}
    games, totals, failures = [], Counter(), {}
    for path in sorted(index.paths):
        game = REPLAY.fullmatch(path).group(1)
        dest = args.output / "replays" / (game + ".json")
        try:
            if dest.exists():
                raw = dest.read_bytes()
            else:
                raw = fetch(path, robots)
                time.sleep(max(0.2, robots.crawl_delay(AGENT) or 0))
            replay = json.loads(raw)
            turns = [r["t"] for r in replay["rounds"]]
            if not turns or len(turns) != len(set(turns)):
                raise ValueError("invalid or duplicated turn numbers")
            game_rows = {side: [] for side in rows}
            for r in replay["rounds"]:
                for side in rows:
                    record = extract_board(replay, game, r, side)
                    if record is not None:
                        game_rows[side].append(record)
            if not dest.exists():
                store(dest, raw)
        except (OSError, ValueError, KeyError, TypeError) as error:
            failures[game] = str(error)
            if isinstance(error, HTTPError) and error.code in (401, 403, 429):
                break
            continue
        games.append({"game": game, "source": SITE + path, "raw": str(dest.relative_to(args.output).as_posix()),
                      "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "rounds": len(turns)})
        totals["rounds"] += len(turns)
        for side, records in game_rows.items():
            rows[side].extend(records)
            totals[f"{side}_observed_boards"] += len(records)
            totals[f"{side}_nonempty_boards"] += sum(bool(r["minions"]) for r in records)
            totals[f"{side}_minions"] += sum(len(r["minions"]) for r in records)
    for side, records in rows.items():
        store(snapshot / f"{side}.jsonl", "".join(serialize(r) + "\n" for r in records).encode())
    store(snapshot / "final_boards.jsonl", "".join(serialize(b) + "\n" for b in stats["boards"]).encode())
    missing = sorted(index.paths - {g["source"].removeprefix(SITE) for g in games})
    manifest = {
        "source": "BattleBytes winning boards", "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "snapshot": snapshot.relative_to(args.output).as_posix(), "listing": SITE + "/boards/",
        "stats": SITE + "/data/stats.json", "stats_meta": stats["meta"],
        "terms": SITE + "/terms/", "methodology": SITE + "/methodology/",
        "selection": "winning recorder solo boards; stats population may exceed displayed games",
        "version_scope": "patches in stats_meta describe the collection; replay JSON does not identify the exact build",
        "reuse": "Public downloads; no explicit model-training or redistribution license verified",
        "terminal_boards": len(stats["boards"]), "terminal_minions": sum(len(b["minions"]) for b in stats["boards"]),
        "linked_replays": len(index.paths), "saved_replays": len(games),
        **totals, "missing_public_paths": missing, "errors": failures, "games": games,
    }
    encoded = (json.dumps(manifest, indent=2) + "\n").encode()
    store(snapshot / "manifest.json", encoded)
    store(args.output / "manifest.json", encoded)
    print(f"{len(games)}/{len(index.paths)} public replays, {dict(totals)}, {snapshot}")
    if missing:
        raise SystemExit(f"{len(missing)} linked replays not archived; see manifest")


if __name__ == "__main__":
    main()
