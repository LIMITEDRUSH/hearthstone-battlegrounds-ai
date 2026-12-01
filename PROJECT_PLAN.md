# Stage A training and evaluation plan

English · [<kbd>简体中文</kbd>](PROJECT_PLAN.zh-CN.md)

Can a policy trained from scratch on one computer improve the average placement of a seat in an eight-player Battlegrounds lobby? A1 tests that question against seven TavernGym bots on patch 36.6.3. The deliverables are frozen weights, a reproducible training configuration and a paired evaluation. The completed run averaged 3.06 against the bot's 4.48 on 512 held-out seeds. [Results](results/stage-a/RESULTS.md) · [Run configuration](results/stage-a/training/stage_a.json)

## From one decision to a training example

| Machine learning concept | In a Battlegrounds match |
| --- | --- |
| Features | Gold, health, tavern tier, shop offers, hand, board and the last observed enemy warbands |
| Policy | An entity Transformer scores actions. A mask removes illegal actions and the learner samples from the remaining probabilities. |
| Training data | The simulator returns the next observation after each choice and a placement reward when the seat is eliminated or wins. Together these form a trajectory. |
| Value estimate | The network predicts the expected return of the current position. PPO uses subsequent rewards and value estimates to estimate an advantage for each decision. Clipping limits the incentive for large changes in action probability. |
| Validation and test | Fixed validation games select a checkpoint. Fresh test seeds measure its performance once the weights are frozen. |

Buying a minion for three gold changes the hand and the next set of legal actions. The learner may eventually place third. Many trajectories let it estimate which choices work in similar positions. [Simulator documentation](https://github.com/MCG-NJU/AutoTavern/blob/v1.0.0/docs/TAVERNGYM.md) · [PPO overview](https://spinningup.openai.com/en/latest/algorithms/ppo.html)

## Upstream components

- **TavernGym** supplies the Rust engine, Python bindings, scripted players, parallel games, a 245-action mask and saved states. This experiment pins release v1.0.0 for game build `36.6.3.253932`. [Pinned engine](https://github.com/MCG-NJU/AutoTavern/tree/fb61201a557ddd36a411cf44aac51ce4d9b606ce)
- **TavernBench** contains 960 decision questions. The paper evaluates a common subset of 368. Stage A measures complete games. [Upstream project and benchmark](https://github.com/MCG-NJU/AutoTavern)
- **TavernAgent** is the paper's agent. Its entity Transformer, PPO setup and opponent library calibrated against human games informed this project. The original policy weights, training pipeline and calibrated opponent library were unavailable for this experiment. [Paper](https://arxiv.org/html/2610.33845v1) · [Upstream notice](https://github.com/MCG-NJU/AutoTavern/blob/main/NOTICE)
- **bg-tavern-agent** is the independently developed community implementation used here. The setup script fetches its pinned trainer. The source survey found training and evaluation code and no released policy weights or separate license declaration at that commit. [Pinned trainer](https://github.com/oversized93/bg-tavern-agent/tree/e7a747f3b997ca88fa02670a591339ff91904f9d)

## Implementation sequence

1. **Verify the simulator.** Pin the engine, toolchain and trainer. Record a complete game with the seed, actions, placements and final state hash, then replay it. [Recorded game](results/replay.json)
2. **Measure the baseline.** Compare the built-in bot with random legal actions. Rotate the evaluated seat and save per-game results. [Baseline measurements](results/baseline/summary.json)
3. **Verify a PPO update.** Start with random weights, collect complete learner trajectories, check that each reward reaches the correct seat, then save and reload the updated network and optimizer.
4. **Profile the small model.** Run games on CPU and update the network on GPU. The small entity Transformer has width 192 and four layers. Measure sampling time, update time, memory and behavior on fixed validation seeds. The initial planning range was 5–10 million decisions. The published run used 2.64 million. [Model](https://github.com/oversized93/bg-tavern-agent/blob/e7a747f3b997ca88fa02670a591339ff91904f9d/bgagent/model.py) · [GPU profile](results/stage-a/profile_gpu_peak.json)
5. **Train and select.** Run 64 tables in parallel, each with four seats sharing one policy and four scripted bots. Collect at least 32,768 learner decisions per iteration. Placement rewards are linear from +1 for first to −1 for eighth. Select the lowest validation mean, breaking ties in favor of the earlier checkpoint. [Run settings](results/stage-a/training/stage_a.json)
6. **Freeze and test.** Record the selected weights' SHA-256, run the paired games and save all placements, the learning curve and example decisions. [Paired test records](results/stage-a/holdout/pairs.jsonl)

## Paired test protocol

The first formal test used a prespecified list of 512 seeds starting at 30000000, with 64 games in each of the eight test seats. Each policy plays the same seat from the same initial seed. Opponents use the engine's native `bot_play` routine. Once policies choose different actions, their trajectories can diverge. The community evaluator defaults to seat 0 and selects random legal actions when passed `None`, so the project evaluator explicitly implements the bot baseline and seat rotation. [Project evaluator](scripts/evaluate_stage_a.py) · [Upstream evaluator](https://github.com/oversized93/bg-tavern-agent/blob/e7a747f3b997ca88fa02670a591339ff91904f9d/bgagent/evaluation.py)

The primary outcome is model placement minus bot placement, paired by seed and seat. The acceptance criterion is an upper bound below zero in a two-sided 95% paired bootstrap interval. The report also gives top-four rate, win rate and sample size. This estimates performance of a particular frozen policy against specified opponents. Variation across training runs and live ladder performance require separate measurements.
