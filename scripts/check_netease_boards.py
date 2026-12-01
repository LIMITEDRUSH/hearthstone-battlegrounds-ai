"""Check exported solo warbands against the local Stage A minion catalog."""

import argparse
from collections import Counter
import json
from pathlib import Path

import taverngym


def check(path):
    catalog = {row["id"]: row for row in json.loads(taverngym.catalog_json()) if row["kind"] == "minion"}
    rows_seen = set()
    sources = set()
    categories = Counter()
    missing = Counter()
    unimplemented = Counter()
    unique_minions = set()
    whole_boards_supported = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        key = (row["game"], row["turn"])
        if key in rows_seen or key[1] < 1:
            raise ValueError(f"Unexpected duplicate or invalid game turn: {key}")
        rows_seen.add(key)
        sources.add(key[0])
        board = row["minions"]
        if not 1 <= len(board) <= 7 or [m["position"] for m in board] != list(range(1, len(board) + 1)):
            raise ValueError(f"Invalid solo board positions: {key}")
        supported = True
        for minion in board:
            if minion["hp"] <= 0 or minion["atk"] < 0:
                raise ValueError(f"Invalid fight-entry health or attack: {key}")
            card = minion["card"]
            unique_minions.add(card)
            if card not in catalog:
                categories["missing"] += 1
                missing[card] += 1
                supported = False
            elif not catalog[card]["implemented"]:
                categories["listed_without_implementation"] += 1
                unimplemented[card] += 1
                supported = False
            else:
                categories["listed_with_implementation"] += 1
        whole_boards_supported += int(supported)
    if not rows_seen:
        raise ValueError("No boards to check")
    return {
        "engine_game_version": taverngym.game_version(),
        "games_with_boards": len(sources),
        "boards": len(rows_seen),
        "minion_occurrences": categories.total(),
        "unique_minion_ids": len(unique_minions),
        "exact_id_lookup_by_occurrence": dict(categories),
        "boards_with_all_minions_listed_and_marked_implemented": whole_boards_supported,
        "missing_card_ids_by_occurrence": dict(missing.most_common()),
        "listed_without_implementation_by_occurrence": dict(unimplemented.most_common()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boards", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = json.dumps(check(args.boards), indent=2, allow_nan=False)
    if args.output:
        args.output.write_text(report + "\n", encoding="utf-8")
    print(report)
