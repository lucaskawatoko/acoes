from __future__ import annotations

from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
import requests
import responses

from acoes.erros import ErroAutenticacao, ErroFonte, ErroResposta
from acoes.fontes.brapi import BrapiFonte

BASE = "https://brapi.dev/api"
LISTA = f"{BASE}/quote/list"
COTACAO = f"{BASE}/quote/PETR4,VALE3"


@pytest.fixture
def sem_espera(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    esperas: list[float] = []
    monkeypatch.setattr("acoes.fontes.brapi.time.sleep", lambda segundos: esperas.append(segundos))
    return esperas


def _item_lista(**extra: Any) -> dict[str, Any]:
    item: dict[str, Any] = {
        "stock": "PETR4",
        "name": "Petrobras PN",
        "close": 42.11,
        "change": 1.15,
        "volume": 1_000_000,
        "market_cap": 500_000_000,
        "sector": "Energy Minerals",
        "subsector": None,
        "type": "stock",
        "subType": None,
    }
    item.update(extra)
    return item


def _item_detalhe(**extra: Any) -> dict[str, Any]:
    item: dict[str, Any] = {
        "symbol": "PETR4",
        "longName": "Petroleo Brasileiro SA Pfd",
        "shortName": "PETR4",
        "currency": "BRL",
        "regularMarketPrice": 42.11,
        "regularMarketDayHigh": 42.38,
        "regularMarketDayLow": 41.76,
        "regularMarketOpen": 41.9,
        "regularMarketPreviousClose": 41.63,
        "regularMarketChangePercent": 1.15,
        "marketCap": 570_743_927_379,
        "regularMarketVolume": 4_123_456,
        "priceEarnings": 6.4,
        "earningsPerShare": 6.58,
        "fiftyTwoWeekHigh": 47.2,
        "fiftyTwoWeekLow": 35.1,
    }
    item.update(extra)
    return item


def _params(chamada: responses.Call) -> dict[str, list[str]]:
    assert chamada.request.url is not None
    return parse_qs(urlparse(chamada.request.url).query)


@responses.activate
def test_coletar_mapeia_campos_e_envia_parametros() -> None:
    responses.get(LISTA, json={"stocks": [_item_lista()], "hasNextPage": False, "totalPages": 1})

    coleta = BrapiFonte(token="", tentativas=1).coletar(limite=10)

    assert coleta.fonte == "brapi"
    assert coleta.comando == "mercado"
    assert coleta.total == 1
    cotacao = coleta.cotacoes[0]
    assert cotacao.ticker == "PETR4"
    assert cotacao.nome == "Petrobras PN"
    assert cotacao.ultimo == 42.11
    assert cotacao.variacao_pct == 1.15
    assert cotacao.valor_mercado == 500_000_000
    assert cotacao.volume == 1_000_000
    assert cotacao.setor == "Energy Minerals"
    assert cotacao.tipo == "stock"
    assert cotacao.maxima is None

    assert _params(responses.calls[0]) == {"limit": ["10"], "page": ["1"]}
    assert responses.calls[0].request.headers["User-Agent"] == "acoes/1.0.0"
    assert responses.calls[0].request.headers["Accept"] == "application/json"


@responses.activate
def test_coletar_envia_tipo_e_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BRAPI_TOKEN", "token-do-ambiente")
    responses.get(LISTA, json={"stocks": [_item_lista()], "hasNextPage": False, "totalPages": 1})

    fonte = BrapiFonte(tentativas=1)
    fonte.coletar(limite=5, tipo="fund")

    assert fonte.token == "token-do-ambiente"
    assert _params(responses.calls[0]) == {
        "limit": ["5"],
        "page": ["1"],
        "type": ["fund"],
        "token": ["token-do-ambiente"],
    }


@responses.activate
def test_coletar_sem_token_nao_envia_parametro(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BRAPI_TOKEN", raising=False)
    responses.get(LISTA, json={"stocks": [_item_lista()], "hasNextPage": False, "totalPages": 1})

    BrapiFonte(tentativas=1).coletar(limite=1)

    assert "token" not in _params(responses.calls[0])


@responses.activate
def test_coletar_pagina_ate_atingir_o_limite() -> None:
    pagina_1 = {
        "stocks": [_item_lista(), _item_lista(stock="VALE3", name="Vale ON")],
        "hasNextPage": True,
        "totalPages": 2,
    }
    pagina_2 = {"stocks": [_item_lista(stock="ITUB4", name="Itaú PN")], "hasNextPage": True, "totalPages": 2}
    responses.get(LISTA, json=pagina_1)
    responses.get(LISTA, json=pagina_2)

    coleta = BrapiFonte(token="", tentativas=1).coletar(limite=3)

    assert [c.ticker for c in coleta.cotacoes] == ["PETR4", "VALE3", "ITUB4"]
    assert len(responses.calls) == 2
    assert [_params(c)["page"][0] for c in responses.calls] == ["1", "2"]
    assert all(_params(c)["limit"] == ["3"] for c in responses.calls)


@responses.activate
def test_coletar_limite_zero_busca_todas_as_paginas() -> None:
    responses.get(LISTA, json={"stocks": [_item_lista()], "hasNextPage": True, "totalPages": 2})
    responses.get(LISTA, json={"stocks": [_item_lista(stock="VALE3")], "hasNextPage": False, "totalPages": 2})

    coleta = BrapiFonte(token="", tentativas=1).coletar(limite=0)

    assert [c.ticker for c in coleta.cotacoes] == ["PETR4", "VALE3"]
    assert len(responses.calls) == 2
    assert _params(responses.calls[0])["limit"] == ["1000"]


@responses.activate
def test_coletar_descarta_itens_malformados_e_aceita_nome_padrao() -> None:
    itens = [
        None,
        "texto",
        {"stock": None, "name": None},
        {"stock": "ABCD", "name": None, "close": "10.5", "change": True},
        {"stock": "FIIX", "name": "FII X", "type": "fund", "subType": "fii", "sector": None, "subsector": "Logística"},
    ]
    responses.get(LISTA, json={"stocks": itens, "hasNextPage": False, "totalPages": 1})

    coleta = BrapiFonte(token="", tentativas=1).coletar(limite=10)

    assert [c.ticker for c in coleta.cotacoes] == ["ABCD", "FIIX"]
    assert coleta.cotacoes[0].nome == "ABCD"
    assert coleta.cotacoes[0].ultimo is None
    assert coleta.cotacoes[0].variacao_pct is None
    assert coleta.cotacoes[1].tipo == "fund"
    assert coleta.cotacoes[1].setor == "Logística"


def test_coletar_rejeita_parametros_invalidos() -> None:
    fonte = BrapiFonte(tentativas=1)

    with pytest.raises(ValueError, match="limite"):
        fonte.coletar(limite=-1)
    with pytest.raises(ValueError, match="tipo inválido"):
        fonte.coletar(tipo="cripto")


@responses.activate
def test_coletar_rejeita_resposta_sem_lista_de_ativos() -> None:
    responses.get(LISTA, json={"stocks": "nao-e-lista"})

    with pytest.raises(ErroResposta, match="stocks"):
        BrapiFonte(token="", tentativas=1).coletar()


@responses.activate
def test_cotacoes_mapeia_detalhes_e_normaliza_tickers() -> None:
    vale = {"symbol": "VALE3", "shortName": "VALE3"}
    responses.get(COTACAO, json={"results": [_item_detalhe(), vale, {"nome": "sem symbol"}]})

    coleta = BrapiFonte(token="", tentativas=1).cotacoes([" petr4 ", "VALE3", "petr4"])

    assert coleta.comando == "cotacoes"
    assert [c.ticker for c in coleta.cotacoes] == ["PETR4", "VALE3"]
    petr = coleta.cotacoes[0]
    assert petr.nome == "Petroleo Brasileiro SA Pfd"
    assert petr.maxima == 42.38
    assert petr.minima == 41.76
    assert petr.abertura == 41.9
    assert petr.fechamento_anterior == 41.63
    assert petr.pl == 6.4
    assert petr.lpa == 6.58
    assert petr.maxima_52s == 47.2
    assert petr.minima_52s == 35.1
    assert petr.moeda == "BRL"
    assert coleta.cotacoes[1].nome == "VALE3"


@responses.activate
def test_cotacoes_aceita_nome_longo_ausente_e_moeda_padrao() -> None:
    responses.get(
        f"{BASE}/quote/ITUB4",
        json={"results": [_item_detalhe(symbol="ITUB4", longName=None, shortName=None, currency=None)]},
    )

    cotacao = BrapiFonte(token="", tentativas=1).cotacoes(["ITUB4"]).cotacoes[0]

    assert cotacao.ticker == "ITUB4"
    assert cotacao.nome == "ITUB4"
    assert cotacao.moeda == "BRL"


@responses.activate
def test_cotacoes_rejeita_lista_vazia_ou_formato_inesperado() -> None:
    responses.get(f"{BASE}/quote/PETR4", json={"results": []})
    with pytest.raises(ErroResposta, match="tickers informados"):
        BrapiFonte(token="", tentativas=1).cotacoes(["PETR4"])

    responses.replace(responses.GET, f"{BASE}/quote/PETR4", json={"results": "x"})
    with pytest.raises(ErroResposta, match="results"):
        BrapiFonte(token="", tentativas=1).cotacoes(["PETR4"])


def test_cotacoes_sem_tickers_nao_chama_a_api() -> None:
    with pytest.raises(ErroFonte, match="ao menos um ticker"):
        BrapiFonte(token="", tentativas=1).cotacoes(["  "])


@responses.activate
def test_erro_de_autenticacao_orienta_sobre_token() -> None:
    corpo = {
        "error": True,
        "message": "Token de autenticação não fornecido. Crie uma chave grátis em https://brapi.dev.",
    }
    responses.get(LISTA, status=401, json=corpo)

    with pytest.raises(ErroAutenticacao, match="BRAPI_TOKEN") as excinfo:
        BrapiFonte(token="", tentativas=1).coletar(limite=1)

    assert "Token de autenticação não fornecido" in str(excinfo.value)
    assert len(responses.calls) == 1


@responses.activate
def test_erro_de_autenticacao_sem_detalhe_usa_mensagem_padrao() -> None:
    responses.get(LISTA, status=403, json={"foo": "bar"})

    with pytest.raises(ErroAutenticacao) as excinfo:
        BrapiFonte(token="", tentativas=1).coletar(limite=1)

    assert "Crie uma chave gratuita" in str(excinfo.value)
    assert "BRAPI_TOKEN" in str(excinfo.value)


@responses.activate
def test_erro_http_mostra_status_e_mensagem_da_api() -> None:
    responses.get(LISTA, status=404, json={"message": "Ativo não encontrado"})

    with pytest.raises(ErroFonte, match="HTTP 404: Ativo não encontrado"):
        BrapiFonte(token="", tentativas=1).coletar(limite=1)


@responses.activate
def test_erro_http_com_json_sem_mensagem_usa_sem_detalhes() -> None:
    responses.get(LISTA, status=400, json=[1, 2])

    with pytest.raises(ErroFonte, match="HTTP 400: sem detalhes"):
        BrapiFonte(token="", tentativas=1).coletar(limite=1)


@responses.activate
def test_erro_http_com_texto_simples_mostra_trecho() -> None:
    responses.get(LISTA, status=400, body="  service unavailable  ")

    with pytest.raises(ErroFonte, match="HTTP 400: service unavailable"):
        BrapiFonte(token="", tentativas=1).coletar(limite=1)


@responses.activate
def test_json_invalido_ou_inesperado_gera_erro_de_resposta() -> None:
    responses.get(LISTA, status=200, body="isso não é json")
    with pytest.raises(ErroResposta, match="JSON válido"):
        BrapiFonte(token="", tentativas=1).coletar(limite=1)

    responses.replace(responses.GET, LISTA, status=200, json=["nao-e-objeto"])
    with pytest.raises(ErroResposta, match="formato inesperado"):
        BrapiFonte(token="", tentativas=1).coletar(limite=1)


@responses.activate
def test_retenta_erro_transitorio_e_respeita_retry_after(sem_espera: list[float]) -> None:
    responses.get(LISTA, status=503)
    responses.get(LISTA, status=429, headers={"Retry-After": "0.25"})
    responses.get(LISTA, json={"stocks": [_item_lista()], "hasNextPage": False, "totalPages": 1})

    coleta = BrapiFonte(token="", tentativas=3).coletar(limite=1)

    assert coleta.total == 1
    assert len(responses.calls) == 3
    assert sem_espera == [0.5, 0.25]


@responses.activate
def test_retry_after_invalido_usa_espera_padrao(sem_espera: list[float]) -> None:
    responses.get(LISTA, status=429, headers={"Retry-After": "em breve"})
    responses.get(LISTA, json={"stocks": [_item_lista()], "hasNextPage": False, "totalPages": 1})

    BrapiFonte(token="", tentativas=2).coletar(limite=1)

    assert sem_espera == [0.5]


@responses.activate
def test_retenta_falha_de_conexao_ate_o_limite(sem_espera: list[float]) -> None:
    responses.get(LISTA, body=requests.ConnectionError("sem rede"))
    responses.get(LISTA, body=requests.ConnectionError("sem rede"))

    with pytest.raises(ErroFonte, match="após 2 tentativa") as excinfo:
        BrapiFonte(token="", timeout=1.0, tentativas=2).coletar(limite=1)

    assert "falha de conexão (sem rede)" in str(excinfo.value)
    assert len(responses.calls) == 2
    assert sem_espera == [0.5]


@responses.activate
def test_erro_transitorio_persistente_retorna_erro_http(sem_espera: list[float]) -> None:
    responses.get(LISTA, status=502)
    responses.get(LISTA, status=502)

    with pytest.raises(ErroFonte, match="HTTP 502"):
        BrapiFonte(token="", tentativas=2).coletar(limite=1)

    assert sem_espera == [0.5]


@responses.activate
def test_conexao_que_falha_na_primeira_recupera_na_segunda(sem_espera: list[float]) -> None:
    responses.get(LISTA, body=requests.ConnectionError("instável"))
    responses.get(LISTA, json={"stocks": [_item_lista()], "hasNextPage": False, "totalPages": 1})

    coleta = BrapiFonte(token="", tentativas=2).coletar(limite=1)

    assert coleta.total == 1
    assert sem_espera == [0.5]
