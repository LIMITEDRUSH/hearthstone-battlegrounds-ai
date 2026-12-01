"""Pair a frozen PPO policy with and without early upgrades on validation recordings."""

import json
from collections import defaultdict
from statistics import median_low

import numpy as np
import torch

from optimize_recorded_boards import (ROOT, compare, evaluate_games, load_model,
                                      load_recordings, sha, write_json)


def main():
    out = ROOT / "results/stage-b"
    protocol = json.loads((out / "protocol.json").read_bytes())
    groups, _ = load_recordings("netease-hsar")
    subsets = {}
    for name in ("train", "validation"):
        turns = defaultdict(list)
        for game in protocol["splits"][name]["game_ids"]:
            for entry in groups[game]:
                turns[entry["turn"]].append(entry)
        subsets[name] = turns

    # The lower median is achievable by at least half the observed players that turn.
    curve, previous = [], 1
    for turn in range(2, 9):
        observed = subsets["train"][turn]
        tier = max(previous, median_low([row["tier"] for row in observed]))
        if tier > previous or turn == 8:
            curve.append((turn, tier))
        previous = tier

    seed, games = 44_000_000, 256
    checkpoint = out / "policy.pt"
    torch.set_num_threads(3)
    model = load_model(checkpoint)
    places = {arm: evaluate_games(model, subsets["validation"], seed, games, c)
              for arm, c in (("unassisted", ()), ("guided", curve))}
    stats = {arm: {"mean": float(np.mean(v)), "top4": float(np.mean(np.array(v) <= 4))}
             for arm, v in places.items()}
    diff = compare(places["guided"], places["unassisted"])
    result = {"split": "HSAR validation", "source_games": len(protocol["splits"]["validation"]["game_ids"]),
              "sha256": sha(checkpoint), "seed": seed, "games_per_arm": games, "tier_curve": curve,
              "intervention": "Force a legal Upgrade if below training median tier, through turn 8",
              "stats": stats, "guided_minus_unassisted": diff, "placements": places}
    write_json(out / "leveling-probe.json", result)
    print(curve, stats, diff)


if __name__ == "__main__":
    main()
