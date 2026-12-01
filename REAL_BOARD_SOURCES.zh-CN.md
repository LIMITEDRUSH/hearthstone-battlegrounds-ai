# 酒馆战棋真人阵容从哪里来

[<kbd>English</kbd>](REAL_BOARD_SOURCES.md) · 简体中文

后续下载已完成。实际落盘的原件、可读取的阵容、重复记录和版本覆盖见 [真人数据下载结果](results/real-board-downloads/README.zh-CN.md)。

核查日期为 2026-11-30。我们的 A1 模拟器固定在单排补丁 `36.6.3.253932`。最有用的一条记录是「某局第几回合，玩家实际遇到了怎样的对手」：从左到右有哪些随从、各自当时的攻击和生命、金色与关键词，以及采样发生在开战效果前还是后。整局录像能给出多条这样的记录。一张吃鸡截图只回答最后一轮场面长什么样。[A1 项目规划](PROJECT_PLAN.zh-CN.md) · [目标构建号对应的卡表提交](https://github.com/HearthSim/hsdata/commit/27fbd2323aec20cab1c6ecc7d5f55cf12729f956)

## 已实际读到的对局与战斗数据

| 来源 | 实际确认的内容 | 适合回答的问题与局限 |
| --- | --- | --- |
| **网易炉石盒子，本机 HSAR** | 65 份内容不同的录像里有 54 局单排。52 局可提取 633 个非空对手阵容、3,183 次随从出现。含回合、站位、卡牌 ID、实战攻血、金色和部分关键词。 | 最适合从头复核开战前场面，也包含普通名次。来自一台电脑，文件标记为 `37.0.0.0`。19 个阵容缺酒馆等级。更多国服样本可来自其他玩家自愿分享的盒子录像。[读取方法和结果](results/netease-box/README.zh-CN.md) · [已提取阵容](results/netease-box/opponents.jsonl) |
| **Nomi，历史单排复盘** | 一个公开玩家主页列出 52 局，按 UTC 筛到 10 月 1–12 日有 **47 局**。抽读 10 月 2 日第三名和 10 月 5 日第八名，分别有 13/13 和 10/10 个回合保留非空对手阵容。数组保留卡牌 ID、攻血和金色。 | 目前最贴近 A1、可立即查看的来源，能看到输了的局。单局 JSON 没有构建号、双方精确积分、动态关键词或附魔。同一个录制者也不能代表全分段。随后核到站点声明 `ai-train=no,use=reference`，本次归档保留来源与政策证据，未为训练项目下载该站对局。[该玩家的历史](https://nomi.gg/player/?id=qtxvsz6ewsph) · [第三名复盘](https://nomi.gg/game/?id=83da8mkgzuqe) · [第八名原始 JSON](https://nomi.gg/v1/games/ukteaew78su6) · [站点采集声明](https://nomi.gg/robots.txt) · [软件许可](https://github.com/RainWritesCode/NomisKitchenHDT/blob/main/LICENSE) |
| **Firestone Perfect Games** | 公开滚动索引查到 1,000 个不同的回放 ID。这次索引标记的客户端构建号均为 `255790`。实际下载并解析其中 1 局 XML，读到 12 个非空对手阵容，共 60 个随从。 | 每条录像都可从录制者视角观察遇到的对手。索引偏向获胜玩家，录制者积分不能当作其对手积分。其服务条款对下载和抓取设有书面许可要求，本次未从该在线索引批量下载。[公开索引](https://static.zerotoheroes.com/api/bgs/bgs-perfect-games.json) · [服务条款](https://github.com/Zero-to-Heroes/firestone/blob/master/tos.md) · [实测回放](https://replays.firestoneapp.com/?reviewId=ba5c81f4-9f14-4c89-af77-84f2f5bb3ae2) · [该局原始 XML 压缩包](https://xml.firestoneapp.com/hearthstone/replay/2026/11/30/ba5c81f4-9f14-4c89-af77-84f2f5bb3ae2.xml.zip) |
| **BattleBytes** | 展示页列出 40 个冠军终局，其中找到 37 个不同的详细回放链接。打开一局 JSON，有 15 个回合、对手逐槽阵容，还能看到录制者的商店、手牌和招募决策。 | 可同时研究「如何运营」和「每轮遇到什么」。这批标注为 `37.0.2`，页面的 542 局是汇总统计的分母。站点说明约八成样本对局的录制者积分在 5,300–6,500 段。[展示页](https://battlebytes.net/boards/) · [实测逐回合 JSON](https://battlebytes.net/data/replays/e2497009e45e1d30.json) · [抽样说明](https://battlebytes.net/methodology/) |
| **Tavern Ledger** | 仓库的压缩文件里有 503 场去重战斗，58 场单排、445 场双排。58 场单排中，19 场记录构建号 `253216`，39 场为 `254477`。另有 8 组成对的真实日志和解析结果，其中有完整的 14 回合单排第二名对局。 | 适合核对战斗结算。战斗库记录的时点是开战效果触发后的首次攻击前；将它当作开战效果前阵容再模拟，可能把开战加成算两次。散装战斗已剥掉整局标识，不能用 503 行还原 503 局。[固定版本战斗库](https://github.com/KBroneZ/tavern-ledger/blob/70ad9fb90f8fba32b3ea9bfe658701870715b419/crates/combat-sim/tests/corpus/corpus.jsonl.gz) · [成对日志](https://github.com/KBroneZ/tavern-ledger/tree/70ad9fb90f8fba32b3ea9bfe658701870715b419/crates/bg-parser/tests/data/real) · [作者的采样时点说明](https://tavernledger.net/accuracy/) |
| **Tavern Lens** | 公开测试目录源自 2 局真实日志，构建号均为 `251952`。一局记录到第 12 回合，一局到第 5 回合。抽查到两份结构化战斗输入，含双方站位、攻血、酒馆等级、效果和附魔。 | 适合测试读入器是否还原同一张牌、同一站位和同一组属性。样本量不足以估计天梯强度。[固定版本测试目录](https://github.com/PeytonNowlin/Tavern-Lens/tree/d0c86c655e27630a112365e6678674b818a88cf3/Tests/TavernEngineTests/Golden) · [第 11 回合双方阵容](https://raw.githubusercontent.com/PeytonNowlin/Tavern-Lens/d0c86c655e27630a112365e6678674b818a88cf3/Tests/TavernEngineTests/Golden/Combat/full-game-turn-11.input.json) |

举个能自己复查的例子。打开 BattleBytes 的 JSON，找到第 4 回合的 `fight.opp.board`。该对手酒馆二本，五只随从从左到右分别为 `BG29_611` 4/4、`BG36_345` 3/3、`BG25_011` 2/4、`BG36_342` 4/6、`BG33_430` 6/9。有了这样的记录，才有机会在兼容的模拟器中重建一场「第 4 回合遇到真人场面」的战斗。对手的隐藏手牌和未记录效果仍要标为未知。[查看这局原始数据](https://battlebytes.net/data/replays/e2497009e45e1d30.json)

## 追溯 A1 对应的历史补丁

**Nomi 给了我们日期命中的实战，独立项目 aferna6-cell/Replay 则明确标注了补丁。** 在 Nomi 那场 10 月 5 日的第八名对局中，第 10 回合对手首位是 104/11 的非金色 Dead Bellringer（`BG36_511`）。这能验证单局记录确有实际攻血，无法单凭这个随从判定版本。那 47 个候选有对局页面，本次只抽查了其中几局的完整性。[第八名复盘](https://nomi.gg/game/?id=ukteaew78su6)

在 aferna6-cell/Replay，作者明确记载，标为 `v3.14_patch_36_6_3` 的行为克隆数据共 1,032 局，按整局切成 877 局训练和 155 局留出。公开记录可核对实验标签、数量及留出 ID 集合的哈希。作者另行说明 Firestone 录像目录排除在提交之外，本次没有在其公开仓库或发布包里找到这 1,032 局的逐局录像或逐回合阵容。研究合作可以只索取匿名阵容、构建号和整局分组标记，并确认可用于训练的范围。[1,032 局的原始实验记录](https://github.com/aferna6-cell/Replay/pull/114) · [数据管线的公开范围](https://github.com/aferna6-cell/Replay/pull/98) · [已有的来源询问](https://github.com/aferna6-cell/Replay/issues/107)

**日期能缩小搜索范围。** 暴雪在 10 月 1 日发布 36.6.3，在 10 月 13 日发布 37.0。10 月 1–12 日留存的网易盒子、Firestone 分享录像和玩家备份值得优先查，最后以回放头、游戏模式及热修复记录确认。查了 Firestone 当前索引网址在这段时间的 Wayback 索引，未取到旧快照。公开历史视频另有一条标题标明 36.6.3 的实战，可供逐帧人工核对，作者标注和发布日期本身不足以确认构建号。[36.6.3 补丁公告](https://hearthstone.blizzard.com/en-us/news/24303864/3663-patch-notes) · [37.0 公告](https://hearthstone.blizzard.com/en-us/news/24301454/370-patch-notes) · [补丁期间的实战视频](https://www.youtube.com/watch?v=w3ZBYQbFyQo)

**Firestone 旧分享可以活得比滚动索引更久。** Gallo13th/HSBRSIM 保存了两个历史动作文件，分别对应 500 局、149,166 条动作，以及 1,000 局、308,944 条动作。实际打开两份压缩文件，样本含回放 ID、回合、商店、己方手牌或场上卡牌 ID，动作行缺逐只随从的实时攻血。抽取的两条旧分享仍可打开，分别在 10 月 30 日和 10 月 24 日，对应构建号 `255790` 和 `254477`。作者还报告从前一批重建了 10,811 个己方或对手场面，但公开目录只验证到统计和动作文件，对应的阵容 JSONL 地址返回 404。另在 1,000 局包中按文件顺序间隔抽了 5 个 ID，元数据显示均在 10 月 23–26 日。两批各取一局尝试直接下载历史 XML 和详细赛后统计均返回 403，故只确认这些历史分享的存在、日期和动作文件。这些是 Firestone 的衍生记录，合并时要按回放去重。[采集说明](https://github.com/Gallo13th/HSBRSIM/blob/328d0e0959055a6e80e25f92aad972981259b10c/docs/FIRESTONE_REPLAY_INGEST.md) · [500 局动作目录](https://github.com/Gallo13th/HSBRSIM/tree/328d0e0959055a6e80e25f92aad972981259b10c/data/firestone_replays) · [1,000 局动作字段](https://github.com/Gallo13th/HSBRSIM/blob/328d0e0959055a6e80e25f92aad972981259b10c/data/firestone_bc/SCHEMA.md) · [10 月 24 日的分享](https://replays.firestoneapp.com/?reviewId=01cbd2eb-fa26-4282-8d51-01f16ad9978e)

## 其他能补到什么

| 来源 | 能取得的数据及用途 |
| --- | --- |
| **本机 Hearthstone Deck Tracker（HDT）** | `%APPDATA%/HearthstoneDeckTracker/BgsLastGames.xml` 有 11 月 23–30 日的 50 局，43 局单排。其中 42 局有己方终局阵容，共 290 个随从实例，含实际站位、攻血、名次与录制者积分。单排入场积分范围 7,464–8,112。可检查该分段的终局强度，文件不含逐回合对手阵容或可核验的构建号。[HDT 存储实现](https://github.com/HearthSim/Hearthstone-Deck-Tracker/blob/42cbc5cc833a25f0b0277b284ac5277994351c3f/Hearthstone%20Deck%20Tracker/Utility/Battlegrounds/BattlegroundsLastGames.cs) |
| **玩家自存的客户端 Power.log 与跟踪器导出** | 游戏原生日志能重建视角内的场面。普通玩家连续分享一段时间的胜局和败局，能补上「精彩对局」站点遗漏的中下游样本。Replay Watcher 支持归档本机日志。Tavern Ledger 支持个人导出。多个工具同时记录一局的情况要去重。[日志归档工具](https://hsbg.cards/plugin/replay-watcher) · [Tavern Ledger 导出说明](https://tavernledger.net/privacy/) · [开源场面记录工具](https://github.com/Dimus99/hsbg-overlay) |
| **GitHub 上的历史终局快照** | aferna6-cell/Replay 的一份 Firestone 衍生 JSON 确认含 19 个流派、57 个终局示例条目，有积分、站位、攻血与关键词。元数据为 9 月 1 日。可检查某个流派实际成型后长什么样，无法还原前几回合，也不能按 57 场独立对局计数。[已核对的原始 JSON](https://github.com/aferna6-cell/Replay/blob/07d748c37a517235921dee035bec451c6e40bb4f/data/stats/firestone_final_boards.json) |
| **国服攻略平台、录像与赛事直播存档** | 网易盒子分享截图、旅法师营地的小趣插件帖、虎牙或 B 站完整录像都能提供真实场面的线索。推荐阵容图要追溯到实战出处；录像要看得清该回合的站位和攻血，遮挡字段留空。整场直播较易保留早期、中期和败局，精选截图常偏向吃鸡场面。[盒子实战截图及出处](https://www.bilibili.com/read/cv40187368/) · [小趣插件作者介绍](https://www.iyingdi.com/tz/post/5589370) · [10 月上旬国服录像线索](https://www.huya.com/video/play/1128481298.html) |
| **国服官方榜、HSReplay Tier7、HSBG.cards** | 国服官方榜实测得到排名、战网昵称和积分。Tier7 的汇总数据可用于对照流派、分段和升级节奏，HSReplay 帮助中心说明其网站没有战棋个人对局回放。HSBG.cards 的自愿上报可含玩家终局，但公开产品主要给统计，网站对自动采集另有条款。[国服官方榜](https://hs.blizzard.cn/community/leaderboards/) · [本次榜单字段样本](results/netease-box/official-leaderboard-sample.json) · [HSReplay 说明](https://help.hearthsim.net/en/articles/8954837-are-replays-for-available-for-battlegrounds) · [Tier7](https://hsreplay.net/battlegrounds/tier7/) · [HSBG.cards 条款](https://hsbg.cards/terms#stats) |
| **AutoTavern 与通用数据仓库** | 论文说明了校准方法，开源仓库提供模拟器与 960 道决策题。没有找到作者用于训练和考试的真人校准对手库。在 GitHub、Hugging Face、Kaggle、Zenodo、OSF、DataCite 检索，本次也没有验证到可直接下载的大规模 `253932` 单排逐回合对手库。普通炉石构筑套牌、卡面图片和模拟器生成日志解决的是其他任务。[论文附录 C](https://arxiv.org/html/2610.33845v1#A3) · [官方开源范围](https://github.com/MCG-NJU/AutoTavern) · [Hugging Face](https://huggingface.co/datasets?search=hearthstone) · [Kaggle](https://www.kaggle.com/datasets?search=hearthstone+battlegrounds) · [Zenodo](https://zenodo.org/search?q=%22Hearthstone%20Battlegrounds%22) |

## 怎样用于我们的 PPO 项目

1. **先用现有 633 个场面验证读取和战斗重建。** 例如，核对第 4 回合的站位与攻击、生命，再确认模拟器从同一时点开始结算。633 个场面中有 614 个的全部卡牌 ID 在 A1 中标为已实现，这只说明卡牌覆盖；某张牌跨版本改过数值或触发顺序，结算仍会不同。[本机卡牌覆盖核对](results/netease-box/a1-card-coverage.json)
2. **给旧版 A1 建正式对手库，优先取同补丁的普通单排。** Nomi 的 47 场同时间窗对局可作来源线索。站点明确排除 AI 训练采集。取得用于训练的数据可从上述 1,032 局的持有者和保存 10 月上旬自有录像的玩家入手，确认可用范围后核对原始构建号和采样时点。优先保留整局标记、回合、补丁、采样时点、阵容与可见效果；录制者积分另列。具体训练和再分发范围取决于来源授权，公开回放链接本身不能确定这两项。[原始数据的讨论](https://github.com/aferna6-cell/Replay/issues/107) · [Firestone 作者对数据复用的说明](https://github.com/Zero-to-Heroes/firestone/issues/1969#issuecomment-6763390985) · [BattleBytes 使用条款](https://battlebytes.net/terms/)
3. **让 PPO 打这些阵容，再用另外的整局录像检验。** 例如，模型自行决定第 4 回合买什么、怎么站位，然后与同补丁、第 4 回合的真人场面对战。阵容记录在这里提供对手，模型仍从模拟对战结果学习。按整局划分训练和评估，条件允许时再按录制者划分，并分别报告回合、积分段及普通局和冠军局的覆盖。只有终局的数据用于检查后期强度。若引入近期大批录像，另选与之匹配的模拟器版本，单独报告结果。[论文中的对手校准与独立考试](https://arxiv.org/html/2610.33845v1#A3) · [项目现有的脚本基线](results/stage-a/RESULTS.zh-CN.md)
