# 从网易炉石盒子读取真人对手阵容

[<kbd>English</kbd>](README.md) · 简体中文

本机盒子的录像保存在 Windows 的“文档”目录下的 `HSAng/replays`。这些文件带有 `HSAR` 文件头。本次读取的 65 份文件各有不同的内容指纹，均带版本字符串 `37.0.0.0`。其中 54 份标为酒馆战棋单排，11 份标为双排。原始录像保留在盒子的文档目录，项目中只存放提取的游戏数据。

52 份单排录像提供了 633 个非空对手阵容，共 3,183 个随从出现记录，涉及 450 个卡牌 ID。另两份单排录像没有可核实的战斗回合。识别到的 648 次单排战斗建场中，有 15 次建场时没有观测到对手随从，已从非空阵容文件中排除。19 个已导出阵容的酒馆等级未知。第 4 和第 8 回合各有 52 个阵容，第 12 回合有 37 个；各回合的样本量会随玩家出局而变化。

## 怎样读一条记录

[阵容数据](opponents.jsonl) 每行是本机玩家在一个回合实际遇到的一个对手。`game` 是录像内容散列的前 16 个十六进制字符，可用来按整局分组；`turn` 是酒馆战棋回合。每个随从记录站位、卡牌 ID、当时的攻击和剩余生命，以及读取到的金色标记和一部分关键词。酒馆等级无法观测时用 `null`。数据未包含玩家账号、昵称、对手手牌或完整隐藏计数。[逐文件读取结果](summary.json)

取数时先识别对手随从入场的事件，等待这批事件里的属性更新全部生效，再记录阵容。例如 `e749bc5618bd1474` 第 3 回合，孢林卵怪和血色幸存飞龙分别是 2/5 和 3/3，等到第一次攻击动作时已变成 4/7 和 5/5。第 4 回合的开战阵容从左到右是木乃伊工匠 5/2、两只 2/2 孢林卵怪和两只 0/2 畸变触手。游戏内的战斗事件采用 PowerHistory 消息，外层 HSAR 封装由本机样本验证。[事件字段参考](https://github.com/HearthSim/hsproto/blob/master/pegasus/pegasusgame/pegasusgame.proto)

两次分别实现的读取对同一批 633 个阵容逐条核对，3,183 个随从的位置、卡牌 ID、攻击和剩余生命全部一致。额外检查了一个边界情况：一局首回合建场时只有英雄，开战后英雄技能才召唤出随从，因此该随从不计入初始阵容。

## 和阶段 A 的关系

[卡牌覆盖报告](a1-card-coverage.json) 按出现次数统计录像中的卡牌 ID 在 A1 模拟器 `36.6.3.253932` 中是否存在，以及是否标记为已实现。同一个 ID 在两版中仍可能有不同的卡面、触发时点或结算规则。原始录像来自一台电脑的对手视角；尚未确认玩家分段，也未按国服整体人群做校准。用于训练或检验时，应按整局分配数据集，避免同一局相邻回合同时出现在训练集和测试集。

按卡牌 ID 核对，633 个阵容里有 614 个阵容的全部随从都被 A1 卡表标记为已实现；另 19 个含有该版未标记实现的摩拉克力斯（包括金色版，共出现 24 次）。此检查衡量卡牌覆盖，尚未验证这些场面的跨版本战斗结果。

## 在本机复查

在项目根目录的 PowerShell 中运行。读取脚本使用新的输出目录。

```powershell
$stageRoot = Join-Path $env:USERPROFILE '.local/share/heartstone-stage-a'
$py = Join-Path $stageRoot '.venv/Scripts/python.exe'
$clips = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'HSAng/replays'
$out = Join-Path $stageRoot ('runs/hsar-' + [guid]::NewGuid().ToString('N'))
& $py scripts/read_netease_hsar.py --source $clips --output $out
& $py scripts/check_netease_boards.py (Join-Path $out 'opponents.jsonl') --output (Join-Path $out 'a1-card-coverage.json')
```
