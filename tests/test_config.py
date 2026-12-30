from __future__ import annotations

from pathlib import Path

import pytest

from acoes.config import caminho_banco_padrao, token_brapi


def test_caminho_banco_usa_acoes_db(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ACOES_DB", str(tmp_path / "meu.db"))

    assert caminho_banco_padrao() == tmp_path / "meu.db"


def test_caminho_banco_ignora_acoes_db_em_branco(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ACOES_DB", "   ")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)

    assert caminho_banco_padrao() == tmp_path / ".local" / "share" / "acoes" / "acoes.db"


def test_caminho_banco_respeita_xdg_data_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("ACOES_DB", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "dados"))

    assert caminho_banco_padrao() == tmp_path / "dados" / "acoes" / "acoes.db"


def test_token_brapi(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BRAPI_TOKEN", raising=False)
    assert token_brapi() is None

    monkeypatch.setenv("BRAPI_TOKEN", "  meu-token  ")
    assert token_brapi() == "meu-token"

    monkeypatch.setenv("BRAPI_TOKEN", "   ")
    assert token_brapi() is None
