# Stage B · Fine-tuning PPO against recorded boards

English · [<kbd>简体中文</kbd>](RESULTS.zh-CN.md)

**A1 remains the baseline.** On the primary held-out NetEase replay boards, A1 averaged 6.027, the recorded-board candidate averaged 6.133 and the script-only continuation averaged 6.012. Results favored the recorded-board candidate slightly on the client-log and bot tests, but every paired interval included zero. [Candidate weights](policy.pt) · [Control weights](control.pt)

| Opponents | Simulations per policy | A1 mean / top four | Recorded-board candidate | Script-only control |
| --- | ---: | ---: | ---: | ---: |
| Held-out NetEase replays | 256 | 6.027 / 14.1% | 6.133 / 13.7% | 6.012 / 14.8% |
| Hearthstone client logs | 128 | 6.758 / 3.9% | 6.641 / 3.9% | 6.695 / 5.5% |
| Built-in bots | 256 | 3.195 / 75.4% | 3.066 / 78.9% | 3.102 / 78.9% |

Lower placement is better. The following differences subtract the comparator's placement from the candidate's. Intervals are 95% paired bootstrap intervals over simulation seeds, with 10,000 resamples. The three policies played 1,920 evaluation games in total. [Per-game placements](placements.json) · [Summary](summary.json)

| Opponents | Difference vs. A1 [95% CI] | Difference vs. script-only control [95% CI] |
| --- | ---: | ---: |
| Held-out NetEase replays | +0.105 [−0.113, +0.320] | +0.121 [−0.113, +0.359] |
| Client logs | −0.117 [−0.391, +0.148] | −0.055 [−0.312, +0.203] |
| Built-in bots | −0.129 [−0.391, +0.133] | −0.035 [−0.320, +0.246] |

## How a replay enters training

Four seats share the learner and make their own recruiting decisions. Two opponent seats receive boards drawn from replays of the same turn, preserving order, attack, health and golden status. The remaining two seats run built-in bots. PPO updates the learner from simulated placement rewards. The control starts from the same A1 weights and uses bots in all four opponent seats. [Training code](../../scripts/optimize_recorded_boards.py)

Of 852 nonempty solo opponent boards from NetEase, 25 lacked tavern tier and another 21 contained unsupported minions. All turns from the same source game stay in the same split.

| Purpose | Source | Original games | Usable boards |
| --- | --- | ---: | ---: |
| Training | NetEase HSAR | 49 | 568 |
| Checkpoint selection | NetEase HSAR | 10 | 107 |
| Primary holdout | NetEase HSAR | 11 | 131 |
| Additional holdout | Hearthstone Power.log | 7 game groups | 61 |

Both branches ran 48 iterations with at least 16,384 learner decisions per iteration. The learning rate fell from 0.00035 to 0.00012, with a penalty for drifting from A1. Checkpoints at iterations 12, 24, 36 and 48 each played the same 64 validation seeds. Both winners came from iteration 24. Validation means were 6.141 for the candidate, 6.219 for the control and 6.313 for A1. [Protocol and splits](protocol.json) · [Candidate configuration](config-recorded.json) · [Control configuration](config-control.json)

The selected checkpoints added 397,433 and 398,788 decisions respectively. Over all 48 iterations the totals were 796,474 and 796,980. Each branch logged one rejected action, zero discarded trajectories and zero skipped optimizer updates. [Candidate training log](training-recorded.jsonl) · [Control training log](training-control.jsonl)

## Did earlier tavern upgrades help?

On turn eight, the 49 recorded training boards averaged tier 4.76 and 6.59 minions. The candidate's learners in iteration 24 averaged tier 3.00 and 6.96 minions at the end of recruitment. To test the effect of spending on upgrades, we froze the candidate and used the lower median recorded tier as a target. The targets were tiers 2, 3, 4 and 5 on turns 2, 5, 6 and 8. Through turn eight the intervention selected Upgrade whenever it was affordable and the learner was behind schedule.

On 256 fresh paired seeds from the validation board pool, forcing upgrades worsened mean placement from 6.184 to 6.730. The difference was +0.547 [95% CI +0.324, +0.770]. This follow-up used validation boards after the main test. The published weights choose their own upgrades. [Diagnostic code](../../scripts/probe_recorded_leveling.py) · [All 512 diagnostic placements](leveling-probe.json)

## Interpretation and reproduction

Evaluation uses one greedy learner against seven opponents of the specified type. Recorded seats draw a board for each turn and use the nearest available turn outside the bank's coverage. Consecutive boards can come from different players. Hidden hands, enchantments and hero progression cannot be fully reconstructed. NetEase headers report `37.0.0.0`, client logs report build `255790`, and the simulator uses `36.6.3.253932`. The intervals describe resampling within these fixed opponent pools. They do not estimate variation across patches, player populations or independent training runs.

Run from the repository root after the [Windows setup](../../README.md). A fresh run directory starts both branches from A1. An existing run directory resumes its checkpoints.

```powershell
$stage = Join-Path $env:USERPROFILE '.local/share/heartstone-stage-a'
$python = Join-Path $stage '.venv/Scripts/python.exe'
$run = Join-Path $stage 'runs/real-boards-reproduction'
& $python scripts/optimize_recorded_boards.py --run $run
& $python scripts/report_recorded_boards.py --run $run --output (Join-Path $run 'delivery')
```
