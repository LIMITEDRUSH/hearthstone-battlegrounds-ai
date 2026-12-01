# Reading opponent boards from NetEase Hearthstone Box

English · [<kbd>简体中文</kbd>](README.zh-CN.md)

The initial extraction covered 65 distinct HSAR replay files in the Windows Documents folder under `HSAng/replays`. All headers reported `37.0.0.0`. Of 54 solo and 11 duos recordings, 52 solo games yielded **633 nonempty opponent boards** with 3,183 minion entries and 450 distinct card IDs. The later archive expanded the set to 84 files. [Per-file results](summary.json) · [Expanded dataset](../real-board-downloads/README.md)

## What one record means

Each JSON line records the opponent seen by the local player on one turn. The `game` field is the first 16 hexadecimal characters of the replay content hash. Each minion has a position, card ID, observed attack and remaining health, golden flag and any captured keywords. Unknown tavern tier is `null`. The export contains gameplay fields and game identifiers. [Opponent boards](opponents.jsonl)

The parser waits for the opponents to enter and their setup attributes to settle. Timing matters. In game `e749bc5618bd1474`, the two minions on turn three were 2/5 and 3/3 at setup, then 4/7 and 5/5 by the first attack. In a different game, a hero power summoned the first minion after combat started. That minion belongs outside the empty starting board. Two independent reads agreed on the positions, card IDs, attacks and remaining health of all 3,183 entries. [PowerHistory message definitions](https://github.com/HearthSim/hsproto/blob/master/pegasus/pegasusgame/pegasusgame.proto)

Of 648 observed solo combat setups, 15 had an empty opponent board and 19 of the 633 exported boards lacked tavern tier. There were 52 boards each on turns four and eight, and 37 on turn twelve. Eliminations change the sample size by turn.

## Compatibility with A1

In 614 of the 633 boards, every card ID was marked as implemented in the A1 simulator (`36.6.3.253932`). The other 19 boards contained 24 instances of an unsupported minion, including its golden version. A matching card ID can have different effects or stats across patches. These recordings come from one computer, with unconfirmed player rating. Keep all turns from a given game in one split when training or evaluating. [Card coverage](a1-card-coverage.json)

## Reproduce the extraction

From the repository root, run PowerShell with a local NetEase replay directory and a new output directory.

```powershell
$stageRoot = Join-Path $env:USERPROFILE '.local/share/heartstone-stage-a'
$py = Join-Path $stageRoot '.venv/Scripts/python.exe'
$clips = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'HSAng/replays'
$out = Join-Path $stageRoot ('runs/hsar-' + [guid]::NewGuid().ToString('N'))
& $py scripts/read_netease_hsar.py --source $clips --output $out
& $py scripts/check_netease_boards.py (Join-Path $out 'opponents.jsonl') --output (Join-Path $out 'a1-card-coverage.json')
```
