"""Collect model pages from one saved Wandaloo brand page. Reuse a batch directory to resume."""
import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time

from collecte_wandaloo import ROOT, extract


class ModelLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.href = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.label = []

    def handle_data(self, data):
        if self.href:
            self.label.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            if " ".join("".join(self.label).split()).casefold() == "tarifs et versions":
                self.links.append(self.href)
            self.href = None


def discover(path, brand):
    parser = ModelLinks()
    parser.feed(path.read_text(encoding="utf-8-sig"))
    parser.close()
    pattern = re.escape(ROOT + brand + "/") + r"([a-z0-9-]+)/"
    models = {}
    for url in parser.links:
        match = re.fullmatch(pattern, url)
        if match:
            models[match[1]] = url
    if not models:
        raise ValueError("No model links found. Check brand slug and capture.")
    return models


def save_json(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8",
                                     delete=False) as stream:
        temp = Path(stream.name)
        json.dump(data, stream, ensure_ascii=False, indent=2)
    temp.replace(path)


def fetch(url, page):
    time.sleep(2)
    with tempfile.TemporaryDirectory(dir=page.parent) as folder:
        temp = Path(folder) / "page.html"
        result = subprocess.run(
            ["curl.exe", "-sS", "--max-time", "40", "-o", str(temp),
             "-w", "%{http_code}", url],
            capture_output=True, encoding="utf-8", errors="replace", timeout=50)
        if result.returncode:
            raise OSError(result.stderr.strip() or "Download failed")
        if result.stdout != "200":
            raise OSError(f"HTTP {result.stdout}")
        if not temp.stat().st_size:
            raise ValueError("Empty response")
        temp.replace(page)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", type=Path)
    cli.add_argument("brand")
    cli.add_argument("batch", type=Path, help="Reuse to resume, choose a new folder for a fresh survey")
    cli.add_argument("--list", action="store_true", help="Discover models offline")
    args = cli.parse_args()
    if not re.fullmatch("[a-z0-9-]+", args.brand):
        cli.error("Invalid brand slug")
    models = discover(args.capture, args.brand)
    print(len(models), "models:", ", ".join(models), flush=True)
    if args.list:
        return
    folder = args.batch / args.brand
    folder.mkdir(parents=True, exist_ok=True)
    state = {key: {"url": url, "status": "pending"} for key, url in models.items()}
    log = folder / "_status.json"
    version_ids = set()
    complete = 0
    for model, url in models.items():
        page = folder / (model + ".html")
        report = folder / (model + ".json")
        item = state[model]
        try:
            if not page.exists():
                fetch(url, page)
            # Our downloads use local file creation time as a capture-time estimate.
            stamp = datetime.fromtimestamp(page.stat().st_mtime, timezone.utc)
            data = extract(page, url, stamp.astimezone().date())
            data["file_mtime_utc"] = stamp.isoformat()
            data["date_basis"] = "local date of HTML modification"
            data["brand_slug"] = args.brand
            data["model_slug"] = model
            ids = {v["source_id"] for v in data["versions"]}
            if ids & version_ids:
                raise ValueError("Version ID repeated across models")
            save_json(report, data)
            version_ids.update(ids)
            complete += 1
            item.update(status="ok", versions=len(ids), sha256=data["sha256"])
            print(model, len(ids), "versions", flush=True)
        except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
            item.update(status="review", error=str(exc))
            print(model, "REVIEW", exc, flush=True)
            if str(exc) in ("HTTP 403", "HTTP 429"):
                break
        finally:
            save_json(log, state)
    reviews = sum(row["status"] == "review" for row in state.values())
    print(f"{complete} checked, {len(version_ids)} distinct version IDs, "
          f"{reviews} for review, {len(models)-complete-reviews} pending")
    if complete != len(models):
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit("Interrupted. Repeat the command to resume.")
    except (ValueError, OSError) as error:
        raise SystemExit(str(error))
