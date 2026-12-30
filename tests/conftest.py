from __future__ import annotations

import pytest
from typer.testing import CliRunner

from acoes.fontes.demo import DemoFonte
from acoes.modelos import Coleta


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner(env={"COLUMNS": "200", "NO_COLOR": "1", "TERM": "dumb"})


@pytest.fixture
def coleta_demo() -> Coleta:
    return DemoFonte().coletar(limite=5)
