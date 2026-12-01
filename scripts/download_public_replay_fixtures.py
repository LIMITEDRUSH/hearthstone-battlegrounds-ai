"""Download published Hearthstone test recordings from pinned GitHub trees.

No account, Firestone replay service, or third-party archive crawler is used.
The manifest preserves file hashes and repository paths. Some source logs
contain player identifiers, so keep the originals in the local data archive.
"""

import argparse
import concurrent.futures
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


SOURCES = {
    "Zero-to-Heroes/coliseum": ("49e73716e0047403673a95ef88abb5f4ab12db70", [
        "replay.xml", "replays/replay-battlegrounds.xml",
    ]),
    "Zero-to-Heroes/hs-game-converter-csharp-port": (
        "6586ae1bb07443ecc47d2683d114a65bdfed1b00", ["HearthstoneReplayTests/TestData/perf_bg.txt"]),
    "Zero-to-Heroes/firestone": ("0a30f066eb77a417637d95cec86444456f607ba1", ["test-tools/bg.log"]),
    "beeblebrox/battlestream": ("79a8926c0d73310707c577b440bd65d85e8ec7d5", [
        "internal/gamestate/testdata/" + name for name in (
            "power_log_2026_03_07.txt", "power_log_2026_03_08.txt", "power_log_2026_03_08b.txt",
            "power_log_2026_05_08.txt", "power_log_game.txt", "duos_punish_leavers.txt",
            "duos_with_teammate_id.txt", "dragonenboardtui.png", "dragonendboard.png",
        )
    ]),
    "BattlegroundsHelp/bgtracker": ("2dd836f165657de06620c1ae7feed3ffdf53a5fb", ["tests/fixture.log"]),
    "twanvl/hearthstone-battlegrounds-simulator": ("b02bc5ce8934c1a5aa1e39e04e4ac78d642fbb65", [
        "examples/run1.txt", "examples/benchmark-boards.txt", "examples/variance-benchmark-boards.txt",
    ]),
}


def fetch(url):
    return urlopen(Request(url, headers={"User-Agent": "Hearthstone-public-fixture-archive/1.0"}), timeout=60)


def source_records():
    for repo, (revision, paths) in SOURCES.items():
        url = f"https://api.github.com/repos/{repo}/git/trees/{revision}?recursive=1"
        with fetch(url) as response:
            tree = {entry["path"]: entry for entry in json.load(response)["tree"]}
        for path in paths:
            item = tree[path]
            yield {
                "repository": repo, "commit": revision, "repository_path": path,
                "url": f"https://raw.githubusercontent.com/{repo}/{revision}/{quote(path)}",
                "path": f"github/{repo}/{revision}/{path}", "expected_bytes": item["size"],
                "git_blob_sha1": item["sha"],
            }


def fingerprint(path):
    length = path.stat().st_size
    blob = hashlib.sha1(f"blob {length}\0".encode())
    content = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1 << 20), b""):
            blob.update(chunk)
            content.update(chunk)
    return blob.hexdigest(), content.hexdigest()


def verified_download(root, item):
    path = root / item["path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.stat().st_size == item["expected_bytes"]:
        git_hash, sha256 = fingerprint(path)
        if git_hash == item["git_blob_sha1"]:
            return dict(item, status="verified", sha256=sha256)
    for attempt in range(3):
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
                temp = Path(output.name)
                with fetch(item["url"]) as response:
                    for chunk in iter(lambda: response.read(1 << 20), b""):
                        output.write(chunk)
            if temp.stat().st_size != item["expected_bytes"]:
                raise ValueError("byte count differs from pinned repository tree")
            git_hash, sha256 = fingerprint(temp)
            if git_hash != item["git_blob_sha1"]:
                raise ValueError("Git object hash differs from pinned repository tree")
            temp.replace(path)
            return dict(item, status="verified", sha256=sha256)
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            error = str(exc)
            if isinstance(exc, HTTPError) and 400 <= exc.code < 500 and exc.code != 429:
                break
            if attempt < 2:
                time.sleep(2 ** (attempt + 1))
        finally:
            if "temp" in locals():
                temp.unlink(missing_ok=True)
    return dict(item, status="unavailable", reason=error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    records = list(source_records())
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = [executor.submit(verified_download, root, record) for record in records]
        results = []
        for future in concurrent.futures.as_completed(futures):
            entry = future.result()
            print(entry["status"], entry["repository_path"], flush=True)
            results.append(entry)
    results.sort(key=lambda entry: entry["path"])
    valid = [entry for entry in results if entry["status"] == "verified"]
    manifest = {
        "accessed_utc": datetime.now(timezone.utc).isoformat(),
        "verified_files": len(valid), "verified_bytes": sum(row["expected_bytes"] for row in valid),
        "files": results,
    }
    with tempfile.NamedTemporaryFile(dir=root, mode="w", encoding="utf-8", delete=False) as output:
        json.dump(manifest, output, indent=2)
        output.write("\n")
    Path(output.name).replace(root / "manifest.json")
    return int(len(valid) != len(results))


if __name__ == "__main__":
    raise SystemExit(main())
