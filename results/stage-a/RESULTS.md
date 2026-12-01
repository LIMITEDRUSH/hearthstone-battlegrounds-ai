# Stage A · Training and evaluating A1

English · [<kbd>简体中文</kbd>](RESULTS.zh-CN.md)

**A1 passed the prespecified test.** Across 512 paired seeds, the mean placement difference (frozen policy minus scripted bot) was **-1.422**. The paired 95% bootstrap interval was [-1.662, -1.178]. Lower placement is better.

| Policy in the test seat | Mean placement | Top four | First place | Games |
| --- | ---: | ---: | ---: | ---: |
| Frozen policy | 3.061 | 80.1% | 18.4% | 512 |
| Built-in bot | 4.482 | 49.8% | 11.1% | 512 |
| Random legal actions | 7.971 | 0.0% | 0.0% | 512 |

## Training and selection

The run used patch 36.6.3.253932, the small preset, seed 20261130 and trainer commit `e7a747f3b997ca88fa02670a591339ff91904f9d`. It collected 2,635,281 learner decisions in 80 iterations. Iteration 80 won selection after 2,635,281 decisions, averaging 3.328 on 64 fixed validation games.

The training log spans 2026-11-30 10:52:24 to 2026-11-30 11:04:13 local time. Sampling took 400.1 seconds and gradient updates took 236.2 seconds. Validation, startup and disk writes are excluded. The simulator rejected 2 learner actions. The trainer dropped 0 trajectories and skipped 0 optimizer updates.

Frozen checkpoint SHA-256: `7f5bb7fd1c1a5e8a34a6886ec08bd2b8fa4b22ed5c20f0001f5ff1895e5ad2f9`.

![Mean placement on fixed validation games over the course of training](validation.png)

## What changed in play?

At the end of recruitment on turn four, learners in the first batch averaged 0.35 minions on board and 2.70 unspent gold. In the last batch they averaged 4.27 minions and 0.23 unspent gold. The later policy spent more of its early gold and built a larger board.

## Two games from the paired test

- **Best finish.** Seed 30000001, seat 1. The model placed 1 and the bot placed 3. The model bought 8 times, refreshed 43 times and upgraded 5 times.
- **Worst finish.** Seed 30000009, seat 1. The model placed 8 and the bot placed 6. The model bought 16 times, refreshed 9 times and upgraded 1 times.

## Scope

Sample counts for seats 0 through 7 were [64, 64, 64, 64, 64, 64, 64, 64]. Each seed tests the same seat against seven bots, with the model taking its highest-scoring legal action. The estimate applies to these weights, opponents and patch. Independent training runs and live games would be needed to measure variability across runs and ladder performance.
