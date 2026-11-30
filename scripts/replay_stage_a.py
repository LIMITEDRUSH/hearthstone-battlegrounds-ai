"""Record one all-scripted game, then independently replay just its seed and actions."""

import argparse
import hashlib
import json
from pathlib import Path

import taverngym
from bgagent.rules import rules_config


def state_digest(game):
    # Compare parsed state so ordering of JSON object keys is immaterial.
    state = json.loads(game.state_json())
    canonical = json.dumps(state, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def own_view(game, seat):
    me = json.loads(game.view(seat))["me"]
    return {key: me[key] for key in ("gold", "tier", "hand", "shop")}


def verify(record):
    game = taverngym.Game(seed=record["seed"], config_json=json.dumps(record["rules"]))
    for step, (seat, action) in enumerate(record["actions"]):
        if not game.needs_action(seat) or not game.legal_mask(seat)[action]:
            raise ValueError(f"Replay diverged at step {step}, seat {seat}, action {action}")
        game.step(seat, action)
    if not game.is_over() or list(game.placements()) != record["placements"]:
        raise ValueError("Replayed placements differ from the recorded game")
    if state_digest(game) != record["final_state_sha256"]:
        raise ValueError("Replayed final state differs from the recorded game")


def record_game(seed):
    rules = rules_config("full")
    game = taverngym.Game(seed=seed, config_json=json.dumps(rules))
    actions = []
    purchase = None
    while not game.is_over():
        decisions_before = len(actions)
        for seat in range(game.num_players):
            if not game.needs_action(seat):
                continue
            action = game.bot_action(seat)
            trace_buy = purchase is None and seat == 0 and 8 <= action < 16
            if trace_buy:
                before = own_view(game, seat)
                turn = game.turn
            game.step(seat, action)
            if trace_buy:
                after = own_view(game, seat)
                purchase = {
                    "decision": len(actions) + 1,
                    "seat": seat,
                    "turn": turn,
                    "action": taverngym.action_name(action),
                    "shop_card": before["shop"][action - 8],
                    "gold_before_after": [before["gold"], after["gold"]],
                    "hand_size_before_after": [len(before["hand"]), len(after["hand"])],
                }
            actions.append([seat, action])
        if len(actions) == decisions_before and not game.is_over():
            raise RuntimeError(f"Game stalled on turn {game.turn}")
    return {
        "game_version": taverngym.game_version(), "seed": seed, "rules": rules,
        "actions": actions, "placements": list(game.placements()),
        "example_purchase": purchase, "final_state_sha256": state_digest(game),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="record and verify a new replay")
    mode.add_argument("--verify", type=Path, help="verify an existing replay")
    parser.add_argument("--seed", type=int, default=4070)
    args = parser.parse_args()
    if args.verify:
        record = json.loads(args.verify.read_text(encoding="utf-8"))
    else:
        record = record_game(args.seed)
    verify(record)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Verified {len(record['actions'])} actions, placements {record['placements']}")


if __name__ == "__main__":
    main()
