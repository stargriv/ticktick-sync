from __future__ import annotations

import argparse
import sys

from .config import load_config, Config
from .sync import sync, clean


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sync Jira issues assigned to you into TickTick")
    parser.add_argument("sync", nargs="?", help="Run sync", default="sync")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without writing")
    parser.add_argument("--clean", action="store_true", help="Purge tasks in the target TickTick list and clear local state")
    args = parser.parse_args(argv)

    cfg: Config = load_config()
    cfg.dry_run = bool(args.dry_run)

    if args.clean:
        stats = clean(cfg)
        skipped = stats.get('skipped', 0)
        protected = stats.get('protected', 0)

        parts = [f"Cleaned: {stats['deleted']} Jira tasks"]
        if protected > 0:
            parts.append(f"protected {protected} with incomplete subtasks")
        if skipped > 0:
            parts.append(f"skipped {skipped} non-Jira tasks")

        if len(parts) > 1:
            print(f"{parts[0]} ({', '.join(parts[1:])})")
        else:
            print(parts[0])
        return 0

    stats = sync(cfg)
    errors = stats.get("errors", 0)
    print(f"Issues: {stats['total_issues']}, created: {stats['created']}, updated: {stats['updated']}, errors: {errors}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
