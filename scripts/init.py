"""Cross-platform project initialization: directories, log files, local .env."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def touch(path: Path) -> None:
    if not path.exists():
        path.write_text("", encoding="utf-8")


def ensure_env() -> bool:
    example = ROOT / "bot" / ".env.example"
    env = ROOT / "bot" / ".env"
    if not example.exists():
        print("WARNING: bot/.env.example is missing; bot/.env not created")
        return False
    if not env.exists():
        shutil.copyfile(example, env)
        print("init: bot/.env created from bot/.env.example")
    else:
        print("init: bot/.env already exists")

    sheet_id_file = ROOT / "bot" / "secrets" / "spreadsheet_id.txt"
    if sheet_id_file.exists():
        sheet_id = sheet_id_file.read_text(encoding="utf-8").strip()
        if sheet_id:
            lines = env.read_text(encoding="utf-8").splitlines()
            changed = False
            for index, line in enumerate(lines):
                if line.startswith("GOOGLE_SPREADSHEET_ID="):
                    current = line.partition("=")[2].strip()
                    if not current:
                        lines[index] = f"GOOGLE_SPREADSHEET_ID={sheet_id}"
                        changed = True
            if changed:
                env.write_text("\n".join(lines) + "\n", encoding="utf-8")
                print("init: GOOGLE_SPREADSHEET_ID filled from bot/secrets/spreadsheet_id.txt")

    env_text = env.read_text(encoding="utf-8")
    token_line = next(
        (line for line in env_text.splitlines() if line.startswith("TELEGRAM_BOT_TOKEN=")),
        "",
    )
    if not token_line.partition("=")[2].strip():
        print("WARNING: TELEGRAM_BOT_TOKEN is empty in bot/.env; bot will not start until it is set")
    return True


def apply_posix_permissions() -> None:
    if os.name != "posix":
        return
    secret_files = (
        ROOT / "bot" / ".env",
        ROOT / "bot" / "secrets" / "service-account.json",
    )
    for path in secret_files:
        if path.exists():
            os.chmod(path, 0o600)
    if os.geteuid() != 0:
        return
    targets = (
        ROOT / "logs" / "tg",
        ROOT / "logs" / "tg" / "bot.log",
        ROOT / "bot" / ".env",
        ROOT / "bot" / "secrets",
        ROOT / "bot" / "secrets" / "service-account.json",
    )
    for path in targets:
        if path.exists():
            os.chown(path, 1000, 1000)
    print("init: logs/tg and bot secrets assigned to uid:gid 1000:1000")


def main() -> int:
    for rel in (
        "logs/web",
        "logs/tg",
        "bot/secrets",
    ):
        ensure_dir(ROOT / rel)

    for rel in (
        "logs/web/access.log",
        "logs/web/error.log",
        "logs/tg/bot.log",
    ):
        touch(ROOT / rel)

    key = ROOT / "bot" / "secrets" / "service-account.json"
    if not key.exists():
        print("WARNING: bot/secrets/service-account.json is missing; see kb/ops/google-service-account.md")

    ensure_env()
    apply_posix_permissions()
    print("init: directories and log files are ready")
    return 0


if __name__ == "__main__":
    sys.exit(main())
