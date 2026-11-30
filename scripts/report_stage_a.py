"""Build the Chinese Stage A results report and validation curve from measured runs."""

import argparse
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_rows(path):
    return [json.loads(row) for row in path.read_text(encoding="utf-8").splitlines() if row]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--test", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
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
    lo, hi = cmp["bootstrap_95ci"]
    verdict = {"model_beats_script": "达到预设标准", "criterion_not_met": "未达到预设标准",
               "insufficient_evidence": "证据不足"}[cmp["verdict"]]
    first, last = train[0], train[-1]
    rows = [
        "# 酒馆战棋阶段 A 训练结果", "",
        f"**{verdict}。** 模型与脚本在 {len(cases)} 个独立配对种子上的平均名次差"
        f"为 **{cmp['mean_model_minus_script']:+.3f}**，95% 配对自助法区间为 "
        f"[{lo:+.3f}, {hi:+.3f}]。差值采用模型名次减脚本名次，数值越低越好。", "",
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
        f"- 最终测试检查点文件 SHA-256 为 `{summary['model']['sha256']}`。", "",
        "![独立验证集上的平均名次变化](validation.png)", "",
        "## 两局实际决策记录", "",
    ]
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
    (args.output / "RESULTS.md").write_text("\n".join(rows), encoding="utf-8")


if __name__ == "__main__":
    main()
