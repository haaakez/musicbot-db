"""Paths shared by entry points, independent of the current directory."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATABASE = ROOT / 'music_bot.db'
TOKEN_FILE = ROOT / 'token.txt'
BACKUPS = ROOT / 'backups'
