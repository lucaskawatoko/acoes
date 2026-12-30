from __future__ import annotations

import pytest

from acoes.erros import ErroFonte
from acoes.fontes.base import Fonte
from acoes.fontes.demo import DADOS_DEMO, DemoFonte


def test_demo_fonte_cumpre_o_protocolo() -> None:
    assert isinstance(DemoFonte(), Fonte)


def test_coletar_retorna_todos_os_ativos_por_padrao() -> None:
    coleta = DemoFonte().coletar()

    assert coleta.fonte == "demo"
    assert coleta.comando == "mercado"
    assert coleta.total == len(DADOS_DEMO)


def test_coletar_respeita_limite_e_tipo() -> None:
    fonte = DemoFonte()

    assert fonte.coletar(limite=3).total == 3
    assert [c.ticker for c in fonte.coletar(limite=0, tipo="fund").cotacoes] == ["MXRF11"]
    assert [c.ticker for c in fonte.coletar(tipo="bdr").cotacoes] == ["AAPL34"]
    assert fonte.coletar(tipo="stock").total == 10


def test_coletar_rejeita_limite_negativo() -> None:
    with pytest.raises(ValueError, match="limite"):
        DemoFonte().coletar(limite=-1)


def test_cotacoes_busca_por_ticker_sem_diferenciar_maiusculas_e_deduplica() -> None:
    coleta = DemoFonte().cotacoes(["petr4", "VALE3", "petr4"])

    assert coleta.comando == "cotacoes"
    assert [c.ticker for c in coleta.cotacoes] == ["PETR4", "VALE3"]
    assert coleta.cotacoes[0].maxima == 42.38
    assert coleta.cotacoes[0].pl == 6.4
    assert coleta.cotacoes[0].minima_52s == 35.1


def test_cotacoes_nao_altera_os_dados_originais() -> None:
    cotacao = DemoFonte().cotacoes(["PETR4"]).cotacoes[0]
    cotacao.nome = "Alterado"

    assert next(c for c in DADOS_DEMO if c.ticker == "PETR4").nome == "Petrobras PN"


def test_cotacoes_sem_tickers_ou_desconhecidos_gera_erro() -> None:
    fonte = DemoFonte()

    with pytest.raises(ErroFonte, match="ao menos um ticker"):
        fonte.cotacoes(["  "])

    with pytest.raises(ErroFonte, match="XXXX"):
        fonte.cotacoes(["XXXX"])
