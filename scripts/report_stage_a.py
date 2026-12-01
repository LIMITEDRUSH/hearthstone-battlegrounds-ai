"""Build English and Chinese Stage A reports and a shared validation curve."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from evaluate_stage_a import FULL_RULES, summarize
from train_stage_a import weights_hash


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_rows(path):
    return [json.loads(row) for row in path.read_text(encoding="utf-8").splitlines() if row]


def verify_evidence(summary, cases, expected, checkpoint, exploratory):
    import torch
    from bgagent.model import TavernNet
    from bgagent.policy import model_config_from

    if not exploratory and (summary["games"], summary["seed_start"]) != (512, 30_000_000):
        raise ValueError("Formal Stage A report requires the preregistered 512 seeds starting at 30000000")
    if summary["rules"] != FULL_RULES or summary["game_version"] != "36.6.3.253932":
        raise ValueError("Evaluation does not use the frozen Stage A rules and patch")
    for index, row in enumerate(cases):
        if (row["seed"], row["seat"]) != (summary["seed_start"] + index, index % 8):
            raise ValueError(f"Missing, duplicated, or incorrectly seated case at index {index}")
        if row["model_minus_script"] != row["model"]["placement"] - row["script"]["placement"]:
            raise ValueError(f"Incorrect placement difference in case {index}")
        if any(not 1 <= row[arm]["placement"] <= 8 for arm in ("model", "random", "script")):
            raise ValueError(f"Invalid placement in case {index}")
    measured = summarize(cases, ["script", "random", "model"])
    if any(summary[key] != value for key, value in measured.items()):
        raise ValueError("Published summary does not agree with the per-game results")
    with checkpoint.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != summary["model"]["sha256"]:
            raise ValueError("Checkpoint file differs from the model used in the paired test")
    ck = torch.load(checkpoint, map_location="cpu", weights_only=True)
    net = TavernNet(model_config_from(ck))
    net.load_state_dict(ck["model"])
    if ck["validation"] != expected or weights_hash(net) != expected["weights_sha256"]:
        raise ValueError("Actual model weights do not match the validation winner")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--test", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, help="frozen weights if moved since evaluation")
    parser.add_argument("--exploratory", action="store_true", help="report diagnostic samples separately from acceptance")
    args = parser.parse_args()
    summary = read_json(args.test / "summary.json")
    cases = read_rows(args.test / "pairs.jsonl")
    train = [row for row in read_rows(args.run / "metrics.jsonl") if "decisions" in row]
    valid = [read_json(path) for path in sorted(args.run.glob("validation_*.json"))]
    spec = read_json(args.run / "stage_a.json")
    selected = summary["model"]["iteration"]
    if len(cases) != summary["games"] or selected not in {v["iteration"] for v in valid}:
        raise ValueError("Incomplete test or frozen checkpoint missing from validation history")
    expected = min(valid, key=lambda item: (item["avg_placement"], item["iteration"]))
    if summary["model"].get("checkpoint_validation") != expected:
        raise ValueError("Tested checkpoint does not match the validation winner of this run")
    checkpoint = args.checkpoint or Path(summary["model"]["checkpoint"])
    verify_evidence(summary, cases, expected, checkpoint, args.exploratory)
    totals = {}
    cumulative = 0
    for point in train:
        cumulative += point["decisions"]
        totals[point["iteration"]] = cumulative

    args.output.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.2, 4), layout="constrained")
    ax.plot([totals[p["iteration"]] / 1e6 for p in valid],
            [p["avg_placement"] for p in valid], marker="o", label="Greedy validation")
    best = next(p for p in valid if p["iteration"] == selected)
    ax.scatter(totals[selected] / 1e6, best["avg_placement"], s=80,
               facecolors="none", edgecolors="#b94700", label="Selected checkpoint", zorder=3)
    ax.set(xlabel="Training decisions (millions)", ylabel="Mean placement (1 = best)",
           ylim=(8.2, 0.8), title="Stage A · model vs seven scripted opponents")
    ax.grid(axis="y", alpha=.25)
    ax.legend()
    fig.savefig(args.output / "validation.png", dpi=150)
    plt.close(fig)

    cmp = summary["paired"]
    bounds = cmp["bootstrap_95ci"]
    interval = f"[{bounds[0]:+.3f}, {bounds[1]:+.3f}]" if bounds else "样本不足，无法估计"
    verdict = {"model_beats_script": "达到预设标准", "criterion_not_met": "未达到预设标准",
               "insufficient_evidence": "证据不足"}[cmp["verdict"]]
    if args.exploratory:
        verdict = "诊断样本"
    first, last = train[0], train[-1]
    rows = [
        "# 酒馆战棋阶段 A 训练结果", "", "[<kbd>English</kbd>](RESULTS.md) · 简体中文", "",
        f"**{verdict}。** 模型与脚本在 {len(cases)} 个独立配对种子上的平均名次差"
        f"为 **{cmp['mean_model_minus_script']:+.3f}**，95% 配对自助法区间为 "
        f"{interval}。差值采用模型名次减脚本名次，数值越低越好。", "",
        "| 待测席位策略 | 平均名次 | 前四率 | 第一率 | 局数 |", "| --- | ---: | ---: | ---: | ---: |",
    ]
    for key, label in (("model", "冻结模型"), ("script", "内置脚本"), ("random", "随机合法动作")):
        policy = summary["by_policy"][key]
        rows.append(f"| {label} | {policy['mean_placement']:.3f} | {policy['top4_rate']:.1%} "
                    f"| {policy['first_rate']:.1%} | {policy['games']} |")
    rows += [
        "", "## 训练与模型选择", "",
        f"- 补丁 {summary['game_version']}，社区源码提交 `{spec['community_commit']}`，"
        f"预设 `{spec['preset']}`，训练种子 {spec['config']['seed']}。",
        f"- 共训练 {last['iteration']} 次更新，收集 {cumulative:,} 次学习席位的决策。"
        f"选中第 {selected} 次更新，当时已采集 {totals[selected]:,} 次决策。"
        f"验证集为固定的 {best['games']} 局，该检查点平均名次 {best['avg_placement']:.3f}。",
        f"- 度量日志从 {first['time']} 至 {last['time']}（本机时间）。累计采样 "
        f"{sum(x['rollout_s'] for x in train):.1f} 秒、梯度更新 {sum(x['update_s'] for x in train):.1f} 秒。"
        "两者的合计未计入验证、写盘、启动和中断时间。",
        f"- 训练记录中有 {sum(x['rejected'] for x in train)} 次学习席位动作被环境拒绝，"
        f"丢弃轨迹 {sum(x['dropped'] for x in train)} 条，跳过优化器更新 "
        f"{int(sum(x['skipped'] for x in train))} 次。发生拒绝时，上游日志只保存计数。",
        f"- 最终测试检查点文件 SHA-256 为 `{summary['model']['sha256']}`。", "",
        "![独立验证集上的平均名次变化](validation.png)", "",
    ]
    if all("board_t4" in row and "gold_left_t4" in row for row in (first, last)):
        rows += ["## 模型的打法发生了什么变化", "",
                 f"观察学习席位在第 4 回合主动结束招募时的局面。第 {first['iteration']} 批训练对局中，"
                 f"场上平均有 {first['board_t4']:.2f} 个随从，平均剩 {first['gold_left_t4']:.2f} 金币。"
                 f"到第 {last['iteration']} 批，场上平均有 {last['board_t4']:.2f} 个随从，"
                 f"平均剩 {last['gold_left_t4']:.2f} 金币。训练后的策略更常把前期金币花出去、建立场面。"
                 "这些数值来自两批训练轨迹，单次买怪对最终名次的贡献仍需单独实验。", ""]
    rows += ["## 两局实际决策记录", ""]
    for label, case in (("最好名次中的一局", min(cases, key=lambda x: x["model"]["placement"])),
                        ("最差名次中的一局", max(cases, key=lambda x: x["model"]["placement"]))):
        play = case["model"]
        counts = play["action_counts"]
        rows.append(f"- {label}使用种子 {case['seed']}、席位 {case['seat']}。模型排第 "
                    f"{play['placement']}，同条件脚本排第 {case['script']['placement']}。模型共买入 "
                    f"{counts.get('buy', 0)} 次、刷新 {counts.get('refresh', 0)} 次、升本 "
                    f"{counts.get('upgrade', 0)} 次。逐回合动作可以在 pairs.jsonl 按种子查阅。")
    seats = Counter(row["seat"] for row in cases)
    rows += ["", "## 实验范围", "",
             f"八席样本数（席位 0 至 7）为 {[seats[i] for i in range(8)]}。每个种子比较同一待测座位，"
             "其余七席使用内置脚本。测试采用冻结的贪心策略，所有预定样本均纳入统计。"
             "结论适用于该模型、该补丁及脚本对手。重新初始化再训练的波动与对真人的表现需要另外测量。", ""]
    (args.output / "RESULTS.zh-CN.md").write_text("\n".join(rows), encoding="utf-8")

    outcome = {"model_beats_script": "A1 passed the prespecified test.",
               "criterion_not_met": "A1 fell short of the prespecified criterion.",
               "insufficient_evidence": "The available games provide insufficient evidence."}[cmp["verdict"]]
    if args.exploratory:
        outcome = "Exploratory evaluation."
    english = [
        "# Stage A · Training and evaluating A1", "", "English · [<kbd>简体中文</kbd>](RESULTS.zh-CN.md)", "",
        f"**{outcome}** Across {len(cases)} paired seeds, the mean placement difference "
        f"(frozen policy minus scripted bot) was **{cmp['mean_model_minus_script']:+.3f}**. "
        + (f"The paired 95% bootstrap interval was {interval}." if bounds else
           "The sample was too small for a bootstrap interval.") + " Lower placement is better.", "",
        "| Policy in the test seat | Mean placement | Top four | First place | Games |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for key, label in (("model", "Frozen policy"), ("script", "Built-in bot"), ("random", "Random legal actions")):
        policy = summary["by_policy"][key]
        english.append(f"| {label} | {policy['mean_placement']:.3f} | {policy['top4_rate']:.1%} "
                       f"| {policy['first_rate']:.1%} | {policy['games']} |")
    english += [
        "", "## Training and selection", "",
        f"The run used patch {summary['game_version']}, the {spec['preset']} preset, seed {spec['config']['seed']} "
        f"and trainer commit `{spec['community_commit']}`. It collected {cumulative:,} learner decisions "
        f"in {last['iteration']} iterations. Iteration {selected} won selection after {totals[selected]:,} "
        f"decisions, averaging {best['avg_placement']:.3f} on {best['games']} fixed validation games.", "",
        f"The training log spans {first['time']} to {last['time']} local time. Sampling took "
        f"{sum(x['rollout_s'] for x in train):.1f} seconds and gradient updates took "
        f"{sum(x['update_s'] for x in train):.1f} seconds. Validation, startup and disk writes are excluded. "
        f"The simulator rejected {sum(x['rejected'] for x in train)} learner actions. The trainer dropped "
        f"{sum(x['dropped'] for x in train)} trajectories and skipped {int(sum(x['skipped'] for x in train))} optimizer updates.", "",
        f"Frozen checkpoint SHA-256: `{summary['model']['sha256']}`.", "",
        "![Mean placement on fixed validation games over the course of training](validation.png)", "",
    ]
    if all("board_t4" in row and "gold_left_t4" in row for row in (first, last)):
        english += ["## What changed in play?", "",
                    f"At the end of recruitment on turn four, learners in the first batch averaged "
                    f"{first['board_t4']:.2f} minions on board and {first['gold_left_t4']:.2f} unspent gold. "
                    f"In the last batch they averaged {last['board_t4']:.2f} minions and {last['gold_left_t4']:.2f} "
                    "unspent gold. The later policy spent more of its early gold and built a larger board.", ""]
    english += ["## Two games from the paired test", ""]
    for label, pick in (("Best finish", min), ("Worst finish", max)):
        case = pick(cases, key=lambda x: x["model"]["placement"])
        play = case["model"]
        counts = play["action_counts"]
        english.append(f"- **{label}.** Seed {case['seed']}, seat {case['seat']}. The model placed "
                       f"{play['placement']} and the bot placed {case['script']['placement']}. The model bought "
                       f"{counts.get('buy', 0)} times, refreshed {counts.get('refresh', 0)} times and "
                       f"upgraded {counts.get('upgrade', 0)} times.")
    english += ["", "## Scope", "",
                f"Sample counts for seats 0 through 7 were {[seats[i] for i in range(8)]}. "
                "Each seed tests the same seat against seven bots, with the model taking its highest-scoring "
                "legal action. The estimate applies to these weights, opponents and patch. Independent training "
                "runs and live games would be needed to measure variability across runs and ladder performance.", ""]
    (args.output / "RESULTS.md").write_text("\n".join(english), encoding="utf-8")


if __name__ == "__main__":
    main()
