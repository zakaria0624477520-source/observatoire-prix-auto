"""Run the existing Wandaloo model collector for selected brands."""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from collecte_wandaloo import ROOT
from lot_wandaloo import discover, fetch, save_json


class BrandLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.brands = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag != "a" or not attrs.get("title", "").endswith("Neuve Maroc"):
            return
        match = re.fullmatch(re.escape(ROOT) + r"([a-z0-9-]+)/", attrs.get("href", ""))
        if match:
            self.brands.add(match[1])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("seed", type=Path, help="Saved brand HTML")
    cli.add_argument("batch", type=Path)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true")
    mode.add_argument("--brands", nargs="+")
    mode.add_argument("--all", action="store_true")
    cli.add_argument("--seed-brand", default="toyota")
    args = cli.parse_args()
    parser = BrandLinks()
    parser.feed(args.seed.read_text(encoding="utf-8-sig"))
    parser.close()
    if not parser.brands:
        cli.error("No brand links found")
    if args.list:
        print(f"{len(parser.brands)} brands: {', '.join(sorted(parser.brands))}")
        return 0
    selected = sorted(parser.brands) if args.all else list(dict.fromkeys(args.brands))
    unknown = (set(selected) | {args.seed_brand}) - parser.brands
    if unknown:
        cli.error(f"Unknown brands: {', '.join(sorted(unknown))}")
    discover(args.seed, args.seed_brand)
    captures = args.batch / "_brands"
    captures.mkdir(parents=True, exist_ok=True)
    states = {brand: {"status": "pending"} for brand in selected}
    for brand in selected:
        print(f"\n{brand}", flush=True)
        page = captures / f"{brand}.html"
        state = states[brand]
        try:
            if not page.exists():
                if brand == args.seed_brand:
                    shutil.copy2(args.seed, page)
                else:
                    fetch(f"{ROOT}{brand}/", page)
            discover(page, brand)
            result = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("lot_wandaloo.py")),
                 str(page), brand, str(args.batch)]
            )
            log = json.loads((args.batch / brand / "_status.json").read_text(encoding="utf-8"))
            state.update(status="ok" if result.returncode == 0 else "review",
                         models=len(log), versions=sum(row.get("versions", 0) for row in log.values()))
            if any(row.get("error") in {"HTTP 403", "HTTP 429"} for row in log.values()):
                break
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            state.update(status="review", error=str(error))
            print(f"{brand} REVIEW {error}", flush=True)
            if str(error) in {"HTTP 403", "HTTP 429"}:
                break
        finally:
            save_json(args.batch / "_status_brands.json", states)
    totals = {key: sum(s["status"] == key for s in states.values())
              for key in ("ok", "review", "pending")}
    print(f"{totals['ok']} brands checked, {totals['review']} for review, "
          f"{totals['pending']} pending")
    return int(totals["ok"] != len(selected))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit("Interrupted. Repeat the command with the same batch folder to resume.")
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
