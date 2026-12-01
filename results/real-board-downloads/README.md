# 真人战棋数据下载结果

2026-11-30。原始文件、各来源清单和可直接读取的阵容均保存在本机 OneDrive 之外。在线来源贡献 2,038 行对手阵容，本机贡献 1,062 行。本次归档约 923 MB，包括本机已有录像的归档副本。文件清单记录相对路径、字节数和 SHA-256。[数据目录](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads>) · [文件清单](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads/catalog.json>)

仓库内可直接下载对手阵容索引及其分类计数，以及三份己方场面导出。HDT 导出保留 49 个非空终局的游戏分组、英雄、阵容与名次。原始录像、客户端日志和第三方回放存放于本机归档，下面指向本机的路径用于核查来源。[对手阵容索引](opponents-index.jsonl.gz) · [盒子己方招募结束场面](hsar-own-recruit-end.jsonl) · [HDT 己方终局阵容](hdt-final-boards.jsonl) · [己方回合结束卡牌列表](own-end-turn-card-ids.jsonl.gz)

## 从哪份文件开始

- **研究某一回合实际遇到的对手**，打开 `opponents-index.jsonl.gz`。每行是一个非空对手阵容，共 **3,100 行、16,148 次随从出现**。其中单排 2,032 行、双排 1,068 行；有 2,633 行的所有随从都具备卡牌 ID、攻击和生命。每行保留来源文件、原始位置、回合、站位、采样时点和可确定的构建号，未观察到的属性留空。部分来源还提供附魔、商店、手牌或战果，可按索引找回原件。[对手阵容](opponents-index.jsonl.gz) · [分类计数](opponents-index-summary.json)
- **研究玩家买卖和运营**，打开 HSBRSIM 作者在 GitHub 发布的两份动作压缩包。逐行核对并按共同的回放 ID 去重，两份合计 **1,500 局、458,110 条操作**。另提取出 **18,365 个有 1–7 个卡牌 ID 的己方回合结束场面**。这份派生文件没有随从实时攻血。原动作包中有 55,691 行的场上对象数超过 7，因此派生文件只纳入符合长度和非空卡牌 ID 条件的回合结束记录；通过这两项检查仍可能存在上游识别误差。另存的 1,242 条无整局 ID 的动作未计入 458,110。[1,000 局动作](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads/published/hsbrsim/data/firestone_bc/bc_samples.jsonl.gz>) · [500 局动作](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads/published/hsbrsim/data/firestone_replays/firestone_recent_actions.jsonl.gz>) · [己方回合结束卡牌列表](own-end-turn-card-ids.jsonl.gz)

## 按来源核对

| 来源 | 实际归档 | 对手索引行数 |
| --- | --- | ---: |
| 网易盒子与游戏安装目录的 HSAR | 84 份不同战斗流，含文档目录 65 份和游戏安装目录 19 份。72 份单排、12 份双排。其中 70 份单排和 12 份双排给出 852 个单排、143 个双排非空对手场面，另有 987 个己方招募结束场面。84 份文件头均标为 `37.0.0.0`。双排保留录制者每轮首先看到的对手。[本机清单](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads/local/manifest.json>) | 995 |
| 本机客户端原生日志 | 3 份日志共 288 MB。26 个 `CREATE_GAME` 段包含重连，按同源连续回合及控制者归为 7 个游戏组。恢复 67 个非空对手场面，构建号均为 `255790`。[原生日志的阵容导出](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads/local/native/opponents.jsonl>) | 67 |
| BattleBytes | 已取得冠军展示页全部 37 个有详细链接的回放，覆盖 525 回合。488 回合有双方开战数据，478 个对手场面非空。另存 40 个冠军终局。站点快照标为 37.0.2，单局没有构建号。[下载清单](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads/battlebytes/manifest.json>) · [网站抽样说明](https://battlebytes.net/methodology/) | 478 |
| Tavern Ledger | 去重战斗库有 503 场战斗，单排 58 场、双排 445 场，得到 870 个非空对手席位记录。另有 8 组成对日志和解析结果，含 139 个对手场面。测量时点在首次攻击前，部分开战效果已经结算。[原始战斗库](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads/published/tavern-ledger/crates/combat-sim/tests/corpus/corpus.jsonl.gz>) · [采样说明](https://tavernledger.net/accuracy/) | 1,009 |
| GitHub 发布的实战日志 | 从 6 个仓库取得 17 份原件，逐个核验 Git 对象哈希。7 份单排记录成功提取到首次攻击前场面。其余文件包括双排日志和节选，不能按文件数换算局数。[原件与哈希](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads/firestone/manifest.json>) · [提取结果](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads/firestone/solo_first_attack.jsonl>) | 82 |
| jawslouis 公开工作簿 | 2020 年的 467 个对手场面、539 个己方场面与 66 个终局。保留原始英文卡名、排列和攻血。缺卡牌 ID、构建号、可靠的整局 ID，无法标注的金色状态留空。[本地原表](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads/independent-trackers/jawslouis/Battlegrounds Statistics.xlsx>) · [作者发布页](https://github.com/jawslouis/Battlegrounds-Match-Data) | 467 |
| Tavern Lens | 2 局历史实录对应的测试数据。提取两份明确包含双方阵容的战斗输入，构建号 `251952`。[测试数据](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads/published/tavern-lens/Tests/TavernEngineTests/Golden>) | 2 |

HDT 的 50 局中有 49 个非空己方终局阵容，共 339 个随从。aferna6-cell/Replay 公开的历史快照另有 19 个流派的 57 个终局示例。两者都按终局另存。多份原始文件可能保留来源自带的玩家标记，存放在本机；对手索引仅提取阵容相关字段。[HDT 导出](hdt-final-boards.jsonl) · [历史终局示例](</C:/Users/Limit/.local/share/heartstone-stage-a/real-board-downloads/published/replay-final/data/stats/firestone_final_boards.json>)

## 如何理解总数与补丁

3,100 是有来源可回查的场面记录数。同一局多回合、双排不同对手席位都可各占一行。Tavern Ledger 两套视图有 **104 行**在构建号、模式、回合、英雄和索引保留的随从字段上相同，已在日志视图标记 `also_matches_corpus_board`；保留这些行便于按整局复查。跨记录器和缺整局 ID 的数据仍可能重叠。当前可核验为目标构建 `253932` 的对手索引行数为 **0**。卡牌 ID 可识别或对局日期接近都不足以补出构建号。

上轮调查列出的 Nomi 47 局、Firestone 滚动索引的 1,000 局，以及独立项目声称的 1,032 局目标补丁样本均未计入。进一步核实发现 Nomi 站点明确给出 `ai-train=no`，Firestone 对服务端下载与抓取要求事先书面同意，1,032 局对应的原始录像没有随实验记录发布。此次归档的 HSBRSIM 动作文件和 GitHub 日志均来自维护者直接发布的文件，未从受限回放服务批量取数；归档本身不代表各来源均授予训练或再分发许可。[Nomi 站点声明](https://nomi.gg/robots.txt) · [Firestone 服务条款](https://github.com/Zero-to-Heroes/firestone/blob/master/tos.md) · [目标补丁实验记录](https://github.com/aferna6-cell/Replay/pull/114)

重建索引可在项目根目录运行 `python scripts/index_downloaded_opponents.py`，需要 Python 3.11 或更高版本及上述本地数据目录。输入原件按各来源清单保留。[索引脚本](../../scripts/index_downloaded_opponents.py) · [已发布数据包下载脚本](../../scripts/download_published_boards.py)
