"""Train or resume a Stage A model. Use --help for the pinned local checkout and run options."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from contextlib import contextmanager
from dataclasses import asdict


UPSTREAM = "e7a747f3b997ca88fa02670a591339ff91904f9d"
DEFAULT_TRAINER = Path.home() / ".local/share/heartstone-stage-a/bg-tavern-agent"
VALIDATION_SEED = 25_000_000
DEFAULT_TRAIN_SEED = 20_261_130


def write_json(path, data):
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


@contextmanager
def run_lock(run):
    # An OS lock is released on process exit, including a crash.
    with (run / ".stage-a.lock").open("a+b") as stream:
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def weights_hash(model):
    import torch
    digest = hashlib.sha256()
    for name, value in model.state_dict().items():
        tensor = value.detach().cpu().contiguous()
        if tensor.is_floating_point() and not torch.isfinite(tensor).all():
            raise ValueError(f"Non-finite weights in {name}")
        digest.update(name.encode("utf-8"))
        digest.update(tensor.numpy().tobytes())
    return digest.hexdigest()


def repair_metrics(path, iteration):
    """An upstream metrics row can reach disk before its corresponding checkpoint."""
    if not path.exists():
        return
    committed = []
    with path.open("rb") as stream:
        for line in stream:
            if line.endswith(b"\n") and json.loads(line)["iteration"] <= iteration:
                committed.append(line)
    tmp = path.with_suffix(".repair.tmp")
    tmp.write_bytes(b"".join(committed))
    tmp.replace(path)


def validate(trainer, run, games, initial_hash):
    import torch
    from bgagent.evaluation import evaluate

    path = run / f"validation_{trainer.it:05d}.json"
    if path.exists():
        return
    trainer.model.eval()
    digest = weights_hash(trainer.model)
    if digest == initial_hash:
        raise RuntimeError("Trained parameters still match random initialization")
    # One initial game per slot fixes the entire set independently of each policy's game lengths.
    result = evaluate(trainer.model, games, n_parallel=games, threads=trainer.cfg.threads,
                      sample=False, device=trainer.device, seed=VALIDATION_SEED, rules="full")
    if result["games"] != games:
        raise RuntimeError(f"Validation returned {result['games']} of {games} placements")
    record = dict(result, iteration=trainer.it, seed=VALIDATION_SEED, weights_sha256=digest)
    best = run / "best.pt"
    key = (record["avg_placement"], trainer.it)
    previous = None
    if best.exists():
        previous = torch.load(best, map_location="cpu", weights_only=True)["validation"]
    if previous is None or key < (previous["avg_placement"], previous["iteration"]):
        tmp = run / "best.pt.tmp"
        torch.save({"model": trainer.model.state_dict(), "model_config": asdict(trainer.model.cfg),
                    "iteration": trainer.it, "validation": record}, tmp)
        tmp.replace(best)
    write_json(path, record)
    print(f"Validation at update {trainer.it}: mean placement {result['avg_placement']:.3f}"
          f" over {games} games", flush=True)


def report_progress(run, iteration):
    """Report PPO throughput separately from validation, checkpointing and setup."""
    rows = [json.loads(s) for s in (run / "metrics.jsonl").read_text().splitlines()]
    rows = [row for row in rows if "decisions" in row and row["iteration"] <= iteration]
    if [row["iteration"] for row in rows] != list(range(1, iteration + 1)):
        raise ValueError("PPO training metrics do not match the committed iteration history")
    decisions = sum(row["decisions"] for row in rows)
    seconds = sum(row["rollout_s"] + row["update_s"] for row in rows)
    validations = [json.loads(path.read_text()) for path in sorted(run.glob("validation_*.json"))]
    best = min(validations, key=lambda row: (row["avg_placement"], row["iteration"]))
    summary = {"iteration": iteration, "decisions": decisions, "rollout_and_update_seconds": seconds,
               "rollout_and_update_decisions_per_second": round(decisions / seconds, 1) if seconds else None,
               "optimizer_updates": sum(row["updates"] for row in rows),
               "skipped_optimizer_steps": sum(row["skipped"] for row in rows),
               "rejected_actions": sum(row["rejected"] for row in rows),
               "dropped_trajectories": sum(row["dropped"] for row in rows),
               "selection": best, "candidate": "best.pt"}
    write_json(run / "progress.json", summary)


def train(args):
    trainer_path = args.trainer.resolve()
    revision = subprocess.check_output(
        ["git", "-C", str(trainer_path), "rev-parse", "HEAD"], text=True).strip()
    if revision != UPSTREAM:
        raise ValueError(f"Expected bg-tavern-agent {UPSTREAM}, found {revision}")
    subprocess.run(["git", "-C", str(trainer_path), "diff", "--quiet", "HEAD", "--", "bgagent"],
                   check=True)
    sys.path.insert(0, str(trainer_path))
    import torch
    import taverngym
    from bgagent.ppo import TrainConfig, Trainer

    run = args.run.resolve()
    manifest_path = run / "stage_a.json"
    saved = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    if not saved and any(p.name != ".stage-a.lock" for p in run.iterdir()):
        raise ValueError(f"Choose an empty run directory or an existing Stage A run: {run}")
    preset = args.preset or saved.get("preset", "small")
    smoke = preset == "smoke"
    cfg = TrainConfig.preset(preset)
    cfg.device = args.device or saved.get("config", {}).get("device") or "cuda"
    cfg.seed = args.seed if args.seed is not None else saved.get("config", {}).get("seed", DEFAULT_TRAIN_SEED)
    if not 0 <= cfg.seed < VALIDATION_SEED:
        raise ValueError("Training seed must be in [0, 25000000)")
    cfg.opponents = "mixed"
    cfg.learner_seats = (0, 1, 2, 3)
    cfg.micro_batch = saved.get("config", {}).get("micro_batch", 128 if smoke else 512)
    if args.micro_batch is not None:
        cfg.micro_batch = args.micro_batch
    cfg.torch_threads = 2 if smoke else 4
    cfg.checkpoint_every = 1 if smoke else 5
    cfg.eval_every = 0  # We validate greedily on separate seeds and export the winning policy.
    cfg.lr_schedule_iters = 300
    cfg.iterations = 1 if smoke else 80
    interval, games = (1, 4) if smoke else (10, 64)
    target = args.iterations if args.iterations is not None else cfg.iterations
    if target < 1 or cfg.micro_batch < 1:
        raise ValueError("Iterations and micro-batch must be positive")
    if not taverngym.game_version().startswith("36.6.3"):
        raise ValueError(f"Expected TavernGym game 36.6.3, found {taverngym.game_version()}")
    spec = {"preset": preset, "community_commit": revision, "engine": taverngym.version(),
            "game": taverngym.game_version(), "config": asdict(cfg),
            "validation": {"seed": VALIDATION_SEED, "games": games, "interval": interval,
                           "selection": "minimum greedy mean placement, earliest iteration on tie"}}
    spec = json.loads(json.dumps(spec))
    if saved and saved != spec:
        raise ValueError("Immutable settings differ from the existing stage_a.json; use a new run")
    write_json(manifest_path, spec)
    latest = run / "latest.pt"
    iteration = 0
    if latest.exists():
        iteration = torch.load(latest, map_location="cpu", weights_only=False)["iteration"]
    repair_metrics(run / "metrics.jsonl", iteration)
    # Upstream saves parameters and optimizer, but not live games or RNG. New episodes on a
    # restart use a new training-only stream. The learning-rate schedule stays fixed.
    cfg.seed = (cfg.seed + iteration) % VALIDATION_SEED
    trainer = Trainer(cfg, run)
    try:
        initial_path = run / "initial_weights.json"
        if not initial_path.exists():
            if iteration:
                raise RuntimeError("Missing random initialization fingerprint for resumed run")
            write_json(initial_path, {"sha256": weights_hash(trainer.model)})
        initial_hash = json.loads(initial_path.read_text())["sha256"]
        while True:
            if trainer.it == 1 or (trainer.it and trainer.it % interval == 0):
                validate(trainer, run, games, initial_hash)
            if trainer.it:
                report_progress(run, trainer.it)
            if trainer.it >= target:
                break
            boundary = 1 if trainer.it == 0 else (trainer.it // interval + 1) * interval
            cfg.iterations = min(boundary, target)
            trainer.run()
        if trainer.device.type == "cuda" and trainer.it > iteration:
            write_json(run / "gpu_peak.json", {
                "gpu": torch.cuda.get_device_name(trainer.device),
                "iterations_at_start": iteration,
                "iterations_at_end": trainer.it,
                "peak_allocated_bytes": torch.cuda.max_memory_allocated(trainer.device),
                "peak_reserved_bytes": torch.cuda.max_memory_reserved(trainer.device),
            })
        print(f"Completed {trainer.it} updates. Checkpoint: {latest}. Frozen candidate: {run / 'best.pt'}",
              flush=True)
    finally:
        trainer.metrics.close()
        if trainer.tb:
            trainer.tb.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--trainer", type=Path, default=DEFAULT_TRAINER)
    parser.add_argument("--preset", choices=("smoke", "small"))
    parser.add_argument("--iterations", type=int, help="absolute update to stop at (default: smoke 1, small 80)")
    parser.add_argument("--device", choices=("cpu", "cuda"))
    parser.add_argument("--micro-batch", type=int, help="maximum gradient accumulation chunk")
    parser.add_argument("--seed", type=int, help="training seed only")
    args = parser.parse_args()
    args.run.mkdir(parents=True, exist_ok=True)
    with run_lock(args.run):
        train(args)


if __name__ == "__main__":
    main()
