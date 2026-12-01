"""Check frozen policies on the separate local client-log bank and publish Stage B results."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import shutil

import numpy as np
import torch

from optimize_recorded_boards import (PARENT, ROOT, STAGE, compare, evaluate_games, load_model,
                                      load_recordings, sha, write_json)


EXTERNAL_SEED = 43_000_000


def external(run, policies):
    groups, rejected = load_recordings("client-log")
    bank = defaultdict(list)
    for entries in groups.values():
        for entry in entries:
            bank[entry["turn"]].append(entry)
    out = {}
    for arm, model in policies.items():
        p = run / f"client-holdout-{arm}.json"
        if not p.exists():
            places = evaluate_games(load_model(model), bank, EXTERNAL_SEED, 128)
            write_json(p, {"sha256": sha(model), "seed": EXTERNAL_SEED, "games": 128, "placements": places})
        saved = json.loads(p.read_bytes())
        if (saved["sha256"] != sha(model) or saved["seed"] != EXTERNAL_SEED
                or saved["games"] != 128 or len(saved["placements"]) != 128):
            raise ValueError("Client-log evaluation fingerprint mismatch")
        out[arm] = saved["placements"]
    return {"source_groups": len(groups), "source_rows": sum(map(len, groups.values())), "rejected": rejected,
            "seed": EXTERNAL_SEED, "placements": out}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=STAGE / "runs/real-boards-v1")
    parser.add_argument("--baseline-only", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "results/stage-b")
    args = parser.parse_args()
    torch.set_num_threads(3)
    if args.baseline_only:
        external(args.run, {"A1": PARENT})
        return
    core = json.loads((args.run / "summary.json").read_bytes())
    policies = {arm: Path(path) for arm, path in core["selected"].items()}
    for arm, path in policies.items():
        if sha(path) != core["policy_checksums"][arm]:
            raise ValueError(f"Frozen policy mismatch: {arm}")
    ext = external(args.run, policies)
    eplaces = ext.pop("placements")
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    raw = {arm: json.loads((args.run / f"holdout-{arm}.json").read_bytes())["placements"] for arm in policies}
    for arm, places in eplaces.items():
        raw[arm]["client"] = places
        core["holdout"][arm]["client"] = {"mean": np.mean(places), "top4": np.mean(np.array(places) <= 4),
                                          "first": np.mean(np.array(places) == 1)}
    for arm in ("A1", "control"):
        core["recorded_minus_comparator"][arm]["client"] = compare(eplaces["recorded"], eplaces[arm])
    write_json(output / "placements.json", raw)
    core["client_holdout"] = ext
    protocol = json.loads((args.run / "protocol.json").read_bytes())
    baseline_val = args.run / "validation-A1.json"
    if baseline_val.exists():
        core["baseline_validation"] = {k: np.mean(v) for k, v in json.loads(baseline_val.read_bytes()).items()}
    core["training"] = {}
    for arm in ("recorded", "control"):
        rows = [json.loads(l) for l in (args.run / arm / "metrics.jsonl").read_bytes().splitlines()]
        if [r["iteration"] for r in rows] != list(range(1, protocol["iterations"][-1] + 1)):
            raise ValueError(f"Missing or repeated updates: {arm}")
        core["training"][arm] = {k: sum(r[k] for r in rows)
                                 for k in ("decisions", "episodes", "updates", "skipped", "rejected", "dropped")}
        selected = int(policies[arm].stem.split("_")[-1])
        core["training"][arm]["selected_iteration"] = selected
        core["training"][arm]["decisions_at_selection"] = sum(r["decisions"] for r in rows if r["iteration"] <= selected)
        core["training"][arm]["validation"] = {
            str(it): {k: np.mean(v) for k, v in json.loads((args.run / arm / f"validation-{it}.json").read_bytes()).items()}
            for it in protocol["iterations"]}
        shutil.copyfile(args.run / arm / "metrics.jsonl", output / f"training-{arm}.jsonl")
        shutil.copyfile(args.run / arm / "config.json", output / f"config-{arm}.json")
    for arm, filename in (("recorded", "policy.pt"), ("control", "control.pt")):
        candidate = output / filename
        if candidate.exists() and sha(candidate) != sha(policies[arm]):
            raise FileExistsError(f"Output already contains another policy at {candidate}")
        shutil.copyfile(policies[arm], candidate)
        if sha(candidate) != core["policy_checksums"][arm]:
            raise ValueError(f"Exported policy checksum mismatch: {arm}")
    shutil.copyfile(args.run / "protocol.json", output / "protocol.json")
    write_json(output / "summary.json", core)
    print(json.dumps(core["holdout"], indent=2))


if __name__ == "__main__":
    main()
