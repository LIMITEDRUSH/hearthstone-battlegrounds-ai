"""Build a source-indexed view of observed opponent boards in the local archive."""

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

from download_published_boards import atomic_json, write_json_lines


def json_rows(path):
    with (gzip.open(path, "rb") if path.suffix == ".gz" else path.open("rb")) as src:
        for line in src:
            yield json.loads(line)


def get_field(obj, *names):
    return next((obj[key] for key in names if key in obj), None)


def make_row(source, path, loc, minions, **fields):
    if not minions:
        return None
    cards = []
    for i, m in enumerate(minions, 1):
        keywords = m.get("keywords")
        if source == "tavern-lens":
            flags = ("divineShield", "taunt", "venomous", "poisonous", "reborn", "stealth", "windfury")
            keywords = [flag for flag in flags if m.get(flag)]
        cards.append({
            "position": get_field(m, "position", "list_position") if source != "tavern-lens" else i,
            "card_id": get_field(m, "card_id", "card", "cardId"), "card_name": m.get("card_name"),
            "attack": get_field(m, "atk", "attack"), "health": get_field(m, "hp", "health"),
            "golden": m.get("golden"), "keywords": keywords,
        })
    return {"source": source, "source_file": path.as_posix(), "location": loc,
            **fields, "minions": cards}


def line_sources(root):
    bb = json.loads((root / "battlebytes/manifest.json").read_bytes())
    archives = {d.get("game", d["sha256"][:16]): d for d in json_rows(root / "local/hsar/files.jsonl")}
    sources = (
        ("netease-hsar", "local/hsar/opponents.jsonl", None),
        ("client-log", "local/native/opponents.jsonl", "solo"),
        ("battlebytes", "battlebytes/" + bb["snapshot"] + "/opponent.jsonl", "solo"),
        ("github-replays", "firestone/solo_first_attack.jsonl", "solo"),
        ("jawslouis", "independent-trackers/jawslouis/opponent.jsonl", "solo"),
        ("tavern-ledger-corpus", "published/ledger-opponent-boards.jsonl.gz", None),
    )
    for source, filename, mode in sources:
        path = Path(filename)
        for line, d in enumerate(json_rows(root / path), 1):
            archive = archives[d["game"]] if source == "netease-hsar" else {}
            row = make_row(source, path, {"line": line}, get_field(d, "minions", "opponent"),
                           game=get_field(d, "game", "source_record"), combat_id=d.get("combat_id"),
                           mode=d.get("mode", mode), turn=d["turn"], hero=d.get("hero"), tier=d.get("tier"),
                           build=get_field(d, "client_build", "build"), file_version=archive.get("archive_version"),
                           local_archive_origin=archive.get("storage_source"),
                           timing=get_field(d, "timing", "observation_phase") or "source_unspecified")
            if row:
                yield row


def ledger_signature(row):
    # A matching board can occur in unrelated games, so retain the row and label the match.
    return (str(row["build"]), row["mode"], row["turn"], row["hero"],
            json.dumps(row["minions"], sort_keys=True, separators=(",", ":")))


def fixture_sources(root, corpus_signatures):
    published = root / "published"
    for path in sorted((published / "tavern-ledger/crates/bg-parser/tests/data/real").glob("*.json")):
        for g, game in enumerate(json.loads(path.read_bytes())):
            mode = {"GT_BATTLEGROUNDS_DUO": "duos", "GT_BATTLEGROUNDS": "solo"}.get(game["game_type"])
            for r, rnd in enumerate(game["rounds"]):
                for e, seat in enumerate(rnd["entries"]):
                    if seat.get("side") != "opponent" or not seat.get("board"):
                        continue
                    row = make_row("tavern-ledger-fixtures", path.relative_to(root),
                                   {"game_index": g, "round_index": r, "entry_index": e}, seat["board"],
                                   game=f"{path.stem}/{g}", combat_id=None, mode=mode, turn=rnd["number"],
                                   hero=seat.get("hero"), tier=None, build=game["build"], file_version=None,
                                   timing="first_attack")
                    row["also_matches_corpus_board"] = ledger_signature(row) in corpus_signatures
                    yield row
    for path in sorted((published / "tavern-lens").rglob("*.input.json")):
        obj = json.loads(path.read_bytes())
        game_key = path.name.split("-turn-")[0]
        game = json.loads((path.parent.parent / (game_key + ".json")).read_bytes())["games"][0]
        side = obj["opponentBoard"]
        yield make_row("tavern-lens", path.relative_to(root), {"field": "opponentBoard.board"}, side["board"],
                       game=game_key, combat_id=None, mode="solo", turn=obj["gameState"]["currentTurn"],
                       hero=side["player"].get("cardId"), tier=side["player"].get("tavernTier"),
                       build=game["buildNumber"], file_version=None, timing="published_simulator_input")


def catalog(root):
    entries = []
    target = root / "catalog.json"
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path == target:
            continue
        with path.open("rb") as src:
            digest = hashlib.file_digest(src, "sha256").hexdigest()
        entries.append({"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size, "sha256": digest})
    atomic_json(target, {"files_excluding_catalog": len(entries), "bytes_excluding_catalog": sum(e["bytes"] for e in entries),
                         "source_manifests": sorted(p.relative_to(root).as_posix() for p in root.glob("*/manifest.json")),
                         "opponent_summary": "opponents-index-summary.json", "files": entries})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / ".local/share/heartstone-stage-a/real-board-downloads")
    root = parser.parse_args().root.resolve()
    rows = list(line_sources(root))
    signatures = {ledger_signature(row) for row in rows if row["source"] == "tavern-ledger-corpus"}
    rows.extend(fixture_sources(root, signatures))
    per_source = {}
    for source in sorted({r["source"] for r in rows}):
        cohort = [r for r in rows if r["source"] == source]
        per_source[source] = {"boards": len(cohort), "minion_entries": sum(len(r["minions"]) for r in cohort),
                              "modes": Counter(r["mode"] or "unknown" for r in cohort)}
    output = root / "opponents-index.jsonl.gz"
    write_json_lines(output, rows)
    atomic_json(root / "opponents-index-summary.json", {
        "unit": "one nonempty observed opposing seat board at source capture time; not unique games",
        "input_sources": per_source, "rows": len(rows), "minion_entries": sum(len(r["minions"]) for r in rows),
        "rows_matching_another_ledger_view": sum(r.get("also_matches_corpus_board", False) for r in rows),
        "rows_with_build_253932": sum(str(r["build"]) == "253932" for r in rows),
        "rows_with_card_id_and_stats_for_all_minions": sum(
            all(m["card_id"] and isinstance(m["attack"], int) and isinstance(m["health"], int)
                for m in r["minions"]) for r in rows),
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
    })
    catalog(root)


if __name__ == "__main__":
    main()
