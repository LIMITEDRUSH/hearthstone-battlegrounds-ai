"""Paired, seat-balanced evaluation against seven TavernGym scripted opponents.

Without --checkpoint, run the two baselines. With a frozen community checkpoint,
also evaluate the greedy policy, using its saved action filters. Output pairs.jsonl
contains one row per distinct game seed and summary.json describes the comparison.
"""

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import random
import sys
import tempfile

import numpy as np


FULL_RULES = {"turn_action_caps": [50]}  # bgagent.rules_config("full") in the pinned trainer
SEATS = 8
BOOTSTRAP_REPEATS = 10_000


def action_group(action):
    # Index boundaries of the 245-action interface in TavernGym v1.0.0.
    for end, name in ((1, "end"), (2, "refresh"), (3, "freeze"), (4, "upgrade"),
                      (6, "hero_power"), (7, "dark_gift"), (8, "cancel"), (16, "buy"),
                      (23, "sell"), (30, "activate"), (46, "choose"), (126, "play"),
                      (196, "magnetize"), (245, "move")):
        if action < end:
            return name
    raise ValueError(f"Unexpected action index: {action}")


def wait_for_seat(game, seat):
    """Run the seven native opponents before every tested-seat decision in all arms."""
    for _ in range(10_000):  # same driver guard as TavernGym's batch environment
        if game.is_over():
            return False
        progressed = False
        for other in range(SEATS):
            if other != seat and game.needs_action(other):
                game.bot_play(other)
                progressed = True
        if game.needs_action(seat):
            return True
        if not progressed and not game.is_over():
            raise RuntimeError("Simulator stopped without a ready seat or a terminal placement")
    raise RuntimeError("Simulator driver guard reached")


class FrozenModel:
    def __init__(self, path, device):
        import torch
        from bgagent.filters import ActionFilter
        from bgagent.model import TavernNet
        from bgagent.policy import model_config_from
        from bgagent.rules import rules_config

        if rules_config("full") != FULL_RULES:
            raise ValueError("Installed trainer rule set differs from the fixed Stage A rules")
        self.torch = torch
        self.device = torch.device(device)
        self.filter_type = ActionFilter
        blob = path.read_bytes()
        self.sha256 = hashlib.sha256(blob).hexdigest()
        ck = torch.load(io.BytesIO(blob), map_location="cpu", weights_only=True)
        self.iteration = ck.get("iteration")
        self.validation = ck.get("validation")
        self.net = TavernNet(model_config_from(ck))
        self.net.load_state_dict(ck["model"])
        self.net.to(self.device).eval()
        self.filters = {k: getattr(self.net.cfg, k) for k in ("move_cap", "cancel_cap", "no_refreeze")}

    def actions(self, games, cases, indices, filter_state):
        feats, cards, masks = [], [], []
        for i in indices:
            seat = cases[i][1]
            f, c = games[i].observe(seat)
            feats.append(np.frombuffer(f, dtype="<f4"))
            cards.append(np.frombuffer(c, dtype="<i4"))
            masks.append(np.frombuffer(games[i].legal_mask(seat), dtype=np.uint8))
        feats = np.stack(feats)
        mask = filter_state.apply(feats, np.stack(masks).astype(bool), indices)
        tensors = [self.torch.from_numpy(x).to(self.device) for x in (feats, np.stack(cards), mask)]
        with self.torch.inference_mode(), self.torch.autocast(
                self.device.type, dtype=self.torch.bfloat16, enabled=self.device.type == "cuda"):
            logits, _, _ = self.net(*tensors)
            actions = logits.argmax(dim=1).cpu().numpy()
        if not mask[np.arange(len(indices)), actions].all():
            raise RuntimeError("Model selected an action outside its filtered legal mask")
        filter_state.record(indices, actions)
        return actions


def run_arm(taverngym, cases, arm, model=None):
    games = [taverngym.Game(seed, json.dumps(FULL_RULES)) for seed, _ in cases]
    rngs = [random.Random(seed ^ 0xA5A5A5A5) for seed, _ in cases]
    traces = [{} for _ in games]
    filters = model.filter_type.for_model(len(games), model.net) if arm == "model" else None
    active = list(range(len(games)))
    for _ in range(10_000):
        active = [i for i in active if wait_for_seat(games[i], cases[i][1])]
        if not active:
            break
        if arm == "model":
            actions = model.actions(games, cases, np.asarray(active), filters)
        for j, i in enumerate(active):
            game, seat = games[i], cases[i][1]
            if arm == "script":
                game.bot_play(seat)
            elif arm == "random":
                mask = np.frombuffer(game.legal_mask(seat), dtype=np.uint8)
                game.step(seat, int(rngs[i].choice(np.flatnonzero(mask))))
            else:
                action = int(actions[j])
                traces[i].setdefault(int(game.turn), []).append(action)
                game.step(seat, action)
    else:
        raise RuntimeError(f"Evaluation driver guard reached in {arm} arm")

    results = []
    for i, (seed, seat) in enumerate(cases):
        game = games[i]
        place = int(game.placements()[seat])
        if not 1 <= place <= SEATS:
            raise RuntimeError(f"Invalid placement {place} for {arm}, seed {seed}, seat {seat}")
        result = {"placement": place, "turns": int(game.turn),
                  "turn_limit_end": bool(game.turn_limit_end),
                  "truncated_combats": int(game.truncated_combats)}
        if arm == "model":
            result["actions_by_turn"] = traces[i]
            result["action_counts"] = dict(Counter(action_group(a) for seq in traces[i].values() for a in seq))
        results.append(result)
    return results


def summarize(rows, arms):
    """Bootstrap whole paired seed results; each case has a unique seed and one seat."""
    stats = {}
    for arm in arms:
        p = np.array([row[arm]["placement"] for row in rows])
        stats[arm] = {"mean_placement": float(p.mean()), "top4_rate": float((p <= 4).mean()),
                      "first_rate": float((p == 1).mean()), "games": len(p),
                      "turn_limit_games": sum(row[arm]["turn_limit_end"] for row in rows),
                      "truncated_combats": sum(row[arm]["truncated_combats"] for row in rows)}
    if "model" not in arms:
        return {"by_policy": stats}
    d = np.asarray([row["model_minus_script"] for row in rows], dtype=float)
    ci = None
    verdict = "insufficient_evidence"
    if len(d) > 1:
        rng = np.random.default_rng(9841)
        means = np.empty(BOOTSTRAP_REPEATS)
        for start in range(0, len(means), 100):
            indices = rng.integers(len(d), size=(100, len(d)))
            means[start:start + 100] = d[indices].mean(axis=1)
        ci = np.quantile(means, [0.025, 0.975]).tolist()
        if ci[1] < 0:
            verdict = "model_beats_script"
        elif ci[0] >= 0:
            verdict = "criterion_not_met"
    return {"by_policy": stats, "paired": {"mean_model_minus_script": float(d.mean()),
            "bootstrap_95ci": ci, "bootstrap_repeats": BOOTSTRAP_REPEATS, "verdict": verdict}}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--games", type=int, default=512, help="distinct paired seeds")
    ap.add_argument("--seed", type=int, default=30_000_000, help="first explicit game seed")
    ap.add_argument("--batch-size", type=int, default=32, help="parallel boards per policy forward pass")
    ap.add_argument("--output", type=Path, required=True, help="new or empty results directory")
    ap.add_argument("--checkpoint", type=Path, help="frozen bgagent weights or full checkpoint")
    ap.add_argument("--trainer-root", type=Path, help="community checkout, if bgagent is not installed")
    ap.add_argument("--device", default="cpu", help="PyTorch device for model inference")
    args = ap.parse_args()
    if args.games < 1 or args.batch_size < 1 or args.seed < 0 or args.seed + args.games > 2**64:
        ap.error("games and batch-size must be positive; each seed must fit unsigned 64 bits")
    if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
        ap.error("--output must name a new or empty directory")
    if args.trainer_root is not None:
        sys.path.insert(0, str(args.trainer_root.resolve()))
    import taverngym

    if taverngym.game_version() != "36.6.3.253932":
        ap.error(f"Stage A expects game version 36.6.3.253932; loaded {taverngym.game_version()}")
    model = FrozenModel(args.checkpoint, args.device) if args.checkpoint else None
    arms = ["script", "random"] + (["model"] if model else [])
    cases = [(args.seed + i, i % SEATS) for i in range(args.games)]
    rows = []
    for start in range(0, len(cases), args.batch_size):
        batch = cases[start:start + args.batch_size]
        pairs = [{"seed": seed, "seat": seat} for seed, seat in batch]
        for arm in arms:
            for row, result in zip(pairs, run_arm(taverngym, batch, arm, model), strict=True):
                row[arm] = result
        if model:
            for row in pairs:
                row["model_minus_script"] = row["model"]["placement"] - row["script"]["placement"]
        rows.extend(pairs)
        print(f"Evaluated {len(rows)}/{len(cases)} paired seeds", file=sys.stderr, flush=True)

    summary = {"seed_start": args.seed, "games": args.games, "seat_assignment": "case index modulo 8",
               "rules": FULL_RULES, "engine_version": str(taverngym.version()),
               "game_version": str(taverngym.game_version()), "engine_build": taverngym.build_info(),
               "batch_size": args.batch_size, **summarize(rows, arms)}
    if model:
        precision = "bfloat16 autocast" if model.device.type == "cuda" else "float32"
        summary["model"] = {"checkpoint": str(args.checkpoint.resolve()), "sha256": model.sha256,
                            "iteration": model.iteration, "device": str(model.device),
                            "inference": f"greedy, {precision}", "action_filters": model.filters,
                            "checkpoint_validation": model.validation}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Publish both files together. A racing writer's nonempty directory cannot be replaced.
    with tempfile.TemporaryDirectory(dir=args.output.parent) as staging:
        complete = Path(staging) / "complete"
        complete.mkdir()
        (complete / "pairs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        manifest = json.dumps(summary, indent=2, allow_nan=False) + "\n"
        (complete / "summary.json").write_text(manifest, encoding="utf-8")
        if args.output.is_dir():
            args.output.rmdir()  # succeeds only for an explicitly requested empty directory
        complete.rename(args.output)
    print(manifest, end="")


if __name__ == "__main__":
    main()
