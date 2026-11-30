# 酒馆战棋 AI · 阶段 A

用固定版本的 TavernGym 在本机生成八人单排对局，使用社区 PPO 从随机权重训练自己的策略，再检验它能否稳定超过内置脚本。游戏补丁为 36.6.3，训练与评估使用相同的每回合 50 动作上限。[项目规划](PROJECT_PLAN.md) · [官方模拟器](https://github.com/MCG-NJU/AutoTavern/tree/fb61201a557ddd36a411cf44aac51ce4d9b606ce) · [社区训练器](https://github.com/oversized93/bg-tavern-agent/tree/e7a747f3b997ca88fa02670a591339ff91904f9d)

## Windows 环境

在项目根目录使用 PowerShell 7.4 或以上版本。安装脚本使用 Git、uv 和 NVIDIA 驱动，在用户目录下建立隔离环境，固定两份上游源码与 Rust 编译器，并构建 TavernGym 的原生扩展。下载与编译仅在准备环境时需要。运行实验使用本地 CPU 和 GPU。

```powershell
pwsh -NoProfile -File scripts/setup_stage_a.ps1
$stageRoot = Join-Path $env:USERPROFILE '.local/share/heartstone-stage-a'
$py = Join-Path $stageRoot '.venv/Scripts/python.exe'
```

若 Git 的本地代理不可达且本机可直连，可给安装脚本添加 `-DirectNetwork`。环境默认放在 OneDrive 之外。每个新的独立训练使用各自的运行目录。

## 从一局游戏看到一次参数更新

```powershell
& $py scripts/replay_stage_a.py --output results/replay.json
& $py scripts/replay_stage_a.py --verify results/replay.json
& $py scripts/evaluate_stage_a.py --games 128 --seed 20000000 --output runs/baseline
& $py scripts/train_stage_a.py --preset smoke --run (Join-Path $stageRoot 'runs/smoke') --iterations 1 --device cuda
```

重放示例记录随机种子、各席位的动作、购买前后的金币和手牌，以及终局名次。验证时从种子重放动作，核对完整终局状态的 SHA-256。基线程序让同一席位分别使用引擎脚本和随机合法动作，其余七席使用引擎脚本。烟雾测试使用小网络检查采样、PPO 更新、保存与验证。

## 训练与验证

```powershell
$run = Join-Path $stageRoot 'runs/stage-a'
& $py scripts/train_stage_a.py --preset small --run $run --device cuda --iterations 80
```

`--iterations` 是本次运行要达到的总更新数。继续同一目录并提高这个值即可扩训。训练时每桌四个席位共享模型、四个席位使用脚本，前者共同提供训练数据。每个验证检查点使用独立于训练的固定种子，一席贪心策略对七席脚本。以验证平均名次最低者作为 `best.pt`，并列时取较早检查点。固定训练规则和学习率计划见 `stage_a.json`。重启恢复权重和优化器，以派生的训练种子开始新对局，尚在进行的轨迹会重新采集。

## 独立验收与报告

在选好模型后复制权重冻结它，并在新的输出目录中执行验收。示例的 512 个初始种子在八个受测座位上各使用 64 次。脚本、随机和模型各自打完同一清单的对局。测试集只用于评价已选定的模型。

```powershell
$delivery = Join-Path $stageRoot 'delivery'
# 每次新验收使用全新的交付目录，以保留此前冻结的权重和结果。
New-Item -ItemType Directory -Path $delivery -ErrorAction Stop | Out-Null
$frozen = Join-Path $delivery 'policy.pt'
Copy-Item -LiteralPath (Join-Path $run 'best.pt') -Destination $frozen -ErrorAction Stop
$test = Join-Path $delivery 'holdout'
& $py scripts/evaluate_stage_a.py --games 512 --seed 30000000 --batch-size 64 --checkpoint $frozen --device cuda --output $test
& $py scripts/report_stage_a.py --run $run --test $test --output $delivery
```

主指标为同一初始种子与座位下的“模型名次减脚本名次”。配对 95% 区间上界小于零，表示这份模型在该组脚本对局上通过验收。报告同时列出前四率、第一率、实际局数和逐局记录。模型选择与最终测试相互独立。重新训练可将新的训练目录和不同的训练种子传给训练入口。
