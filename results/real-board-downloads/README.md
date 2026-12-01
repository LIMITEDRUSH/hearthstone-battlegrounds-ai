# Recorded Battlegrounds boards

English · [<kbd>简体中文</kbd>](README.zh-CN.md)

The opponent index has **3,100 observed boards** and **16,148 minion entries**. Each row describes one nonempty opposing seat at a particular point in a real game. The index has 2,032 solo rows and 1,068 duos rows. In 2,633 rows, every minion has a card ID, attack and health. Source, turn and capture timing are recorded where available. [Download the compressed JSONL index](opponents-index.jsonl.gz) · [Counts and SHA-256](opponents-index-summary.json)

## Files in this repository

| File | What each record contains |
| --- | --- |
| [Opponent board index](opponents-index.jsonl.gz) | One visible opposing warband, with positions, observed stats and a reference to the source record |
| [NetEase friendly boards](hsar-own-recruit-end.jsonl) | The recorder's board at the end of recruitment, 987 rows |
| [HDT final boards](hdt-final-boards.jsonl) | One nonempty final board per game, with hero and placement, 49 games |
| [End-of-turn card IDs](own-end-turn-card-ids.jsonl.gz) | Up to seven friendly card IDs, 18,365 rows extracted from HSBRSIM action exports. Live attack and health are unavailable. |

The two underlying HSBRSIM action files contain 458,110 actions across 1,500 distinct replay IDs. An additional 1,242 actions lacked a game ID. The board extract requires one to seven cards with nonempty IDs. The upstream logs had 55,691 rows with more than seven board objects, so even filtered boards warrant checks against the original replay. [Published action schemas and files](https://github.com/Gallo13th/HSBRSIM/tree/328d0e0959055a6e80e25f92aad972981259b10c/data)

## Sources in the opponent index

| Source | Boards | Coverage and capture timing |
| --- | ---: | --- |
| NetEase HSAR | 995 | 84 distinct files, all marked `37.0.0.0`. Of 72 solo and 12 duos games, 70 solo games supplied 852 boards and 12 duos games supplied 143. Duos retains the first opposing seat seen each round. |
| Local client logs | 67 | Three logs contained 26 game-start segments including reconnects, grouped into seven games. Build `255790`. |
| BattleBytes | 478 | 37 detailed replays linked from 40 winning boards. Of 525 rounds, 488 contained setup data for both sides and 478 had a nonempty opposing board. The site snapshot was labeled 37.0.2. [Sampling method](https://battlebytes.net/methodology/) |
| Tavern Ledger | 1,009 | 870 nonempty opposing seats from 503 battles, plus 139 from eight log fixtures. Measurements are immediately before the first attack, when start-of-combat effects may already have resolved. [Capture method](https://tavernledger.net/accuracy/) |
| Public log fixtures on GitHub | 82 | 17 files from six repositories, verified against Git object hashes. Seven solo files yielded boards before the first attack. |
| jawslouis workbook | 467 | Historical 2020 observations with minion names, positions and stats. Card IDs, build IDs and reliable game identifiers are unavailable. [Published workbook](https://github.com/jawslouis/Battlegrounds-Match-Data) |
| Tavern Lens | 2 | Combat inputs from two historical games on build `251952`. [Published fixtures](https://github.com/PeytonNowlin/Tavern-Lens/tree/d0c86c655e27630a112365e6678674b818a88cf3/Tests/TavernEngineTests/Golden) |

## Interpreting counts and builds

Rows can come from successive turns of one game or different seats in duos. The two Tavern Ledger views match on the indexed board fields in 104 cases. Those rows retain both source references and carry an `also_matches_corpus_board` flag in the fixture view. Additional overlap between recorders is possible. **Zero indexed rows have a verified build of 253932**, the A1 target. [Index summary](opponents-index-summary.json) · [Stage B split and limitations](../stage-b/RESULTS.md)

Local recordings contributed 1,062 rows and online sources contributed 2,038. The roughly 923 MB raw archive, including replays, logs and original third-party files, is held locally. This repository distributes the listed extracts. The survey records source-specific terms and distinguishes inspected samples from archived data. [Source survey](../../REAL_BOARD_SOURCES.md)

Run `python scripts/index_downloaded_opponents.py` from the repository root with Python 3.11 or later and the local raw archive to rebuild the index. Stage B can read the compressed index shipped here directly. [Indexing script](../../scripts/index_downloaded_opponents.py) · [Published-file downloader](../../scripts/download_published_boards.py)
