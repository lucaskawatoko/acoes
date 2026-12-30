"""Configuração e caminhos padrão do aplicativo."""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "acoes"
BRAPI_BASE_URL = "https://brapi.dev/api"
BRAPI_DASHBOARD_URL = "https://brapi.dev/dashboard"


def caminho_banco_padrao() -> Path:
    """Retorna o caminho padrão do banco SQLite.

    Respeita `ACOES_DB` quando definido; caso contrário usa o diretório de dados
    do usuário (`XDG_DATA_HOME` ou `~/.local/share`).
    """
    if valor := os.environ.get("ACOES_DB", "").strip():
        return Path(valor).expanduser()
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    base = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
    return base / APP_NAME / f"{APP_NAME}.db"


def token_brapi() -> str | None:
    """Retorna o token da brapi definido em `BRAPI_TOKEN`, se houver."""
    token = os.environ.get("BRAPI_TOKEN", "").strip()
    return token or None
