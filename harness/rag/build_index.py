"""Build / refresh Obsidian vault index in Postgres pgvector."""

from __future__ import annotations

import argparse
import os
import sys

from dotenv import load_dotenv

load_dotenv()


def main() -> None:
    parser = argparse.ArgumentParser(description="Index Obsidian vault into pgvector")
    parser.add_argument(
        "--vault",
        default=os.getenv("HARNESS_OBSIDIAN_VAULT", ""),
        help="Vault root path",
    )
    parser.add_argument("--force", action="store_true", help="Reindex all files")
    args = parser.parse_args()
    if not args.vault:
        print("Set HARNESS_OBSIDIAN_VAULT or pass --vault", file=sys.stderr)
        sys.exit(1)
    from harness.rag.pg_store import sync_vault

    stats = sync_vault(args.vault, force=args.force)
    print(stats)


if __name__ == "__main__":
    main()