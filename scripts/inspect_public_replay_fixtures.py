"""Index pinned public recordings and extract observed solo boards at first attack."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import tempfile
from xml.etree import ElementTree

from hearthstone.enums import BlockType, CardType, GameTag as T, GameType, Zone

from read_netease_hsar import minion


TAGS = {tag.name: tag.value for tag in (
    T.ZONE, T.CONTROLLER, T.CARDTYPE, T.ATK, T.HEALTH, T.DAMAGE, T.ZONE_POSITION,
    T.PREMIUM, T.DIVINE_SHIELD, T.TAUNT, T.REBORN, T.STEALTH, T.VENOMOUS, T.POISONOUS,
    T.WINDFURY, T.PLAYER_TECH_LEVEL, T.TURN,
)}
ENTITY_ID = re.compile(r"\bid=(\d+)\b")
ENTITY_TAG = re.compile(r"^(?:TAG_CHANGE |HIDE_ENTITY - )Entity=(.*?) tag=(\w+) value=(\S+)")
ENTITY_HEADER = re.compile(r"^(FULL_ENTITY|SHOW_ENTITY|CHANGE_ENTITY) - (?:Creating ID|Updating Entity)=(.*?) CardID=(\w*)")
INLINE_TAG = re.compile(r"^tag=(\w+) value=(\S+)")


class Game:
    def __init__(self):
        self.game_id = None
        self.players = set()
        self.mode = None
        self.build = None
        self.turn = 0
        self.entities = {}
        self.attack_turns = set()
        self.boards = []
        self.missing = Counter()

    def set_tag(self, entity, tag, value):
        if entity == self.game_id and tag == T.TURN:
            self.turn = value
        if entity in self.entities:
            self.entities[entity][1][tag] = value

    def entity(self, eid, card, reset):
        if eid is None:
            return
        if reset or eid not in self.entities:
            self.entities[eid] = ["", {}]
        if card:
            self.entities[eid][0] = card

    def first_attack(self):
        if self.mode != "GT_BATTLEGROUNDS" or self.turn < 2 or self.turn % 2:
            return
        turn = self.turn // 2
        if turn in self.attack_turns:
            return
        self.attack_turns.add(turn)
        if len(self.players) != 2:
            self.missing["ambiguous_controllers"] += 1
            return
        own, opponent = sorted(self.players)
        if not 1 <= own <= 8 or opponent != own + 8:
            self.missing["ambiguous_controllers"] += 1
            return
        sides = {own: [], opponent: []}
        try:
            for card, tags in self.entities.values():
                controller = tags.get(T.CONTROLLER)
                if (controller in sides and tags.get(T.ZONE) == Zone.PLAY and
                        tags.get(T.CARDTYPE) == CardType.MINION):
                    sides[controller].append(minion(card, tags))
            for board in sides.values():
                board.sort(key=lambda unit: unit["position"])
                if len(board) > 7 or [u["position"] for u in board] != list(range(1, len(board) + 1)):
                    raise ValueError("inconsistent_positions")
            if not sides[opponent]:
                raise ValueError("no_observed_opponent")
        except ValueError as exc:
            self.missing[str(exc)] += 1
            return
        self.boards.append({"turn": turn, "own": sides[own], "opponent": sides[opponent]})


def parse_xml(path):
    game = Game()
    for event, node in ElementTree.iterparse(path, events=("start", "end")):
        kind = node.tag
        if event == "start":
            if kind == "Game":
                game.mode = GameType(int(node.get("gameType"))).name
                game.build = node.get("buildNumber")
            elif kind == "GameEntity":
                game.game_id = int(node.get("id"))
            elif kind == "Player":
                game.players.add(int(node.get("playerID")))
            elif kind == "Block" and int(node.get("type")) == BlockType.ATTACK:
                game.first_attack()
            continue
        if kind in ("FullEntity", "ShowEntity", "ChangeEntity", "GameEntity"):
            eid = int(node.get("id") or node.get("entity"))
            game.entity(eid, node.get("cardID"), kind == "FullEntity")
            for tag in node.findall("Tag"):
                game.set_tag(eid, int(tag.get("tag")), int(tag.get("value")))
        elif kind == "TagChange":
            game.set_tag(int(node.get("entity")), int(node.get("tag")), int(node.get("value")))
        elif kind == "HideEntity":
            game.set_tag(int(node.get("entity")), T.ZONE, int(node.get("zone")))
        if kind != "Tag":
            node.clear()
    return game


def resolve_eid(text, game):
    if text == "GameEntity":
        return game.game_id
    if text.isdecimal():
        return int(text)
    match = ENTITY_ID.search(text)
    return int(match[1]) if match else None


def text_tag(game, eid, name, raw):
    if name not in TAGS or eid is None:
        return
    if raw.lstrip("-").isdigit():
        value = int(raw)
    elif name == "ZONE" and raw in Zone.__members__:
        value = Zone[raw].value
    elif name == "CARDTYPE" and raw in CardType.__members__:
        value = CardType[raw].value
    else:
        return
    game.set_tag(eid, TAGS[name], value)


def parse_power(path):
    game = Game()
    current = None
    marker = "GameState.DebugPrintPower() - "
    with path.open(encoding="utf-8-sig", errors="replace") as source:
        for line in source:
            if "GameState.DebugPrintGame() - GameType=" in line:
                game.mode = line.rstrip().split("GameType=")[-1].strip()
            if marker not in line:
                continue
            event = line.split(marker, 1)[1].strip()
            match = INLINE_TAG.match(event)
            if match:
                text_tag(game, current, match[1], match[2])
                continue
            current = None
            if event.startswith("GameEntity EntityID="):
                game.game_id = current = int(event.split("=", 1)[1].split()[0])
            elif event.startswith("Player EntityID="):
                game.players.add(int(re.search(r"PlayerID=(\d+)", event)[1]))
            elif event.startswith("BLOCK_START BlockType=ATTACK "):
                game.first_attack()
            else:
                match = ENTITY_HEADER.match(event)
                if match:
                    current = resolve_eid(match[2], game)
                    game.entity(current, match[3], match[1] == "FULL_ENTITY")
                else:
                    match = ENTITY_TAG.match(event)
                    if match:
                        text_tag(game, resolve_eid(match[1], game), match[2], match[3])
    return game


def summary_for(path):
    if path.suffix == ".xml":
        return "power_events", parse_xml(path)
    if path.name.startswith("duos_"):
        return "partial_parser_case", parse_power(path)
    if path.name.startswith("power_log") or path.name in ("bg.log", "perf_bg.txt"):
        return "power_events", parse_power(path)
    if path.name == "fixture.log":
        return "draft_log_extract", None
    if path.name == "run1.txt":
        return "annotated_video_match", None
    if path.suffix == ".png":
        return "screenshot", None
    return "benchmark_examples_only", None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    root = parser.parse_args().root
    rows = json.loads((root / "manifest.json").read_text(encoding="utf-8"))["files"]
    inventory = []
    with tempfile.NamedTemporaryFile(dir=root, mode="w", encoding="utf-8", delete=False) as out:
        for row in rows:
            if row["status"] != "verified":
                continue
            category, game = summary_for(root / row["path"])
            record = {"source_path": row["path"], "category": category}
            if game:
                key = row["sha256"][:16]
                record.update(source_record=key, mode=game.mode, build=game.build,
                              solo_turns_with_an_attack=len(game.attack_turns),
                              opponent_boards=len(game.boards), excluded=dict(game.missing))
                for board in game.boards:
                    board.update(source_record=key, build=game.build, game_type=game.mode,
                                 observation_phase="before_first_observed_attack")
                    out.write(json.dumps(board, separators=(",", ":")) + "\n")
            inventory.append(record)
    Path(out.name).replace(root / "solo_first_attack.jsonl")
    with tempfile.NamedTemporaryFile(dir=root, mode="w", encoding="utf-8", delete=False) as out:
        json.dump(inventory, out, indent=2)
        out.write("\n")
    Path(out.name).replace(root / "inventory.json")


if __name__ == "__main__":
    main()
