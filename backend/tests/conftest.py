import os
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def database_url_from_env_file() -> str:
    lines = ENV_FILE.read_text().splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line)["DATABASE_URL"]


os.environ["DATABASE_URL"] = os.environ.get("DATABASE_URL") or database_url_from_env_file()
os.environ["JWT_SECRET"] = "secreto-solo-para-pruebas-de-32-bytes"
