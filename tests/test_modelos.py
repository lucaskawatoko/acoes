from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from acoes.modelos import Coleta, Cotacao, RegistroHistorico


def test_cotacao_normaliza_ticker_e_espacos() -> None:
    cotacao = Cotacao(ticker=" petr4 ", nome="  Petrobras PN  ")

    assert cotacao.ticker == "PETR4"
    assert cotacao.nome == "Petrobras PN"
    assert cotacao.moeda == "BRL"


def test_cotacao_sem_ticker_continua_valida() -> None:
    cotacao = Cotacao(nome="Ativo sem ticker")

    assert cotacao.ticker is None


def test_cotacao_exige_nome_valido() -> None:
    with pytest.raises(ValidationError):
        Cotacao(ticker="PETR4", nome="   ")


def test_coleta_calcula_total_e_usa_data_utc() -> None:
    coleta = Coleta(fonte="demo", cotacoes=[Cotacao(ticker="PETR4", nome="Petrobras PN")])

    assert coleta.total == 1
    assert coleta.comando == "mercado"
    assert coleta.coletado_em.tzinfo == UTC


def test_registro_historico_aceita_campos_opcionais() -> None:
    registro = RegistroHistorico(
        coletado_em=datetime(2026, 12, 30, 12, 0, tzinfo=UTC),
        fonte="demo",
        nome="Petrobras PN",
    )

    assert registro.ticker is None
    assert registro.ultimo is None
    assert registro.variacao_pct is None
