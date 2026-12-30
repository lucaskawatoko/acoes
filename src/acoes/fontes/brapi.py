"""Fonte de dados online: API pública da brapi.dev."""

from __future__ import annotations

import time
from collections.abc import Mapping
from contextlib import suppress
from typing import Any, cast

import requests

from acoes import __version__
from acoes.config import BRAPI_BASE_URL, BRAPI_DASHBOARD_URL, token_brapi
from acoes.erros import ErroAutenticacao, ErroFonte, ErroResposta
from acoes.modelos import Coleta, Cotacao

TAMANHO_PAGINA = 1000
TIPOS_VALIDOS = ("stock", "fund", "bdr")
STATUS_TRANSITORIOS = frozenset({429, 500, 502, 503, 504})
ESPERA_MAXIMA = 5.0


def _texto(valor: object) -> str | None:
    if isinstance(valor, str):
        limpo = valor.strip()
        return limpo or None
    return None


def _numero(valor: object) -> float | None:
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    return None


def _cotacao_de_lista(item: Mapping[str, Any]) -> Cotacao | None:
    ticker = _texto(item.get("stock"))
    nome = _texto(item.get("name")) or ticker
    if nome is None:
        return None
    tipo = _texto(item.get("type"))
    return Cotacao(
        ticker=ticker,
        nome=nome,
        ultimo=_numero(item.get("close")),
        variacao_pct=_numero(item.get("change")),
        valor_mercado=_numero(item.get("market_cap")),
        volume=_numero(item.get("volume")),
        setor=_texto(item.get("sector")) or _texto(item.get("subsector")),
        tipo=tipo,
    )


def _cotacao_de_detalhe(item: Mapping[str, Any]) -> Cotacao | None:
    ticker = _texto(item.get("symbol"))
    if ticker is None:
        return None
    nome = _texto(item.get("longName")) or _texto(item.get("shortName")) or ticker
    return Cotacao(
        ticker=ticker,
        nome=nome,
        ultimo=_numero(item.get("regularMarketPrice")),
        maxima=_numero(item.get("regularMarketDayHigh")),
        minima=_numero(item.get("regularMarketDayLow")),
        abertura=_numero(item.get("regularMarketOpen")),
        fechamento_anterior=_numero(item.get("regularMarketPreviousClose")),
        variacao_pct=_numero(item.get("regularMarketChangePercent")),
        valor_mercado=_numero(item.get("marketCap")),
        volume=_numero(item.get("regularMarketVolume")),
        moeda=_texto(item.get("currency")) or "BRL",
        pl=_numero(item.get("priceEarnings")),
        lpa=_numero(item.get("earningsPerShare")),
        maxima_52s=_numero(item.get("fiftyTwoWeekHigh")),
        minima_52s=_numero(item.get("fiftyTwoWeekLow")),
    )


class BrapiFonte:
    """Coleta cotações pela API v2 da brapi.dev.

    A chave é opcional para a listagem de mercado; consultas por ticker e limites
    maiores podem exigir `BRAPI_TOKEN`.
    """

    nome = "brapi"

    def __init__(
        self,
        *,
        base_url: str = BRAPI_BASE_URL,
        token: str | None = None,
        timeout: float = 10.0,
        tentativas: int = 3,
        sessao: requests.Session | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token if token is not None else token_brapi()
        self.timeout = timeout
        self.tentativas = max(1, tentativas)
        self.sessao = sessao or requests.Session()
        self.sessao.headers.update({"User-Agent": f"acoes/{__version__}", "Accept": "application/json"})

    def _aguardar(self, tentativa: int, retry_after: str | None) -> None:
        espera = min(0.5 * 2 ** (tentativa - 1), ESPERA_MAXIMA)
        if retry_after:
            with suppress(ValueError):
                espera = min(max(float(retry_after), 0.0), ESPERA_MAXIMA)
        time.sleep(espera)

    def _detalhe_erro(self, resposta: requests.Response) -> str:
        try:
            corpo: object = resposta.json()
        except ValueError:
            texto = resposta.text.strip()
            return texto[:200] if texto else "sem detalhes"
        if isinstance(corpo, dict):
            for chave in ("message", "error", "detail"):
                valor = corpo.get(chave)
                if isinstance(valor, str) and valor.strip():
                    return valor.strip()
        return "sem detalhes"

    def _mensagem_autenticacao(self, resposta: requests.Response) -> str:
        detalhe = self._detalhe_erro(resposta)
        if detalhe != "sem detalhes":
            return f"{detalhe.rstrip('.')}. Defina a variável de ambiente BRAPI_TOKEN para autenticar."
        return (
            "A brapi exige autenticação para esta consulta. Crie uma chave gratuita em "
            f"{BRAPI_DASHBOARD_URL} e defina a variável de ambiente BRAPI_TOKEN."
        )

    def _get(self, caminho: str, params: dict[str, str | int]) -> dict[str, Any]:
        parametros: dict[str, str | int] = dict(params)
        if self.token:
            parametros["token"] = self.token
        url = f"{self.base_url}{caminho}"
        ultimo_erro = "erro desconhecido"
        for tentativa in range(1, self.tentativas + 1):
            try:
                resposta = self.sessao.get(url, params=parametros, timeout=self.timeout)
            except requests.RequestException as exc:
                ultimo_erro = f"falha de conexão ({exc})"
                if tentativa < self.tentativas:
                    self._aguardar(tentativa, None)
                    continue
                break
            if resposta.status_code in STATUS_TRANSITORIOS and tentativa < self.tentativas:
                self._aguardar(tentativa, resposta.headers.get("Retry-After"))
                continue
            if resposta.status_code in (401, 403):
                raise ErroAutenticacao(self._mensagem_autenticacao(resposta))
            if resposta.status_code >= 400:
                raise ErroFonte(f"A brapi respondeu HTTP {resposta.status_code}: {self._detalhe_erro(resposta)}")
            try:
                dados: object = resposta.json()
            except ValueError as exc:
                raise ErroResposta("A brapi retornou uma resposta que não é JSON válido.") from exc
            if not isinstance(dados, dict):
                raise ErroResposta("A brapi retornou um JSON em formato inesperado.")
            return cast(dict[str, Any], dados)
        raise ErroFonte(f"Não foi possível consultar a brapi após {self.tentativas} tentativa(s): {ultimo_erro}.")

    def coletar(self, *, limite: int = 50, tipo: str | None = None) -> Coleta:
        """Lista os ativos da B3, com paginação e limite opcional (0 = todos)."""
        if limite < 0:
            raise ValueError("limite deve ser maior ou igual a zero")
        if tipo is not None and tipo not in TIPOS_VALIDOS:
            raise ValueError(f"tipo inválido: {tipo!r}. Use um de: {', '.join(TIPOS_VALIDOS)}")
        tamanho = TAMANHO_PAGINA if limite == 0 else min(TAMANHO_PAGINA, limite)
        cotacoes: list[Cotacao] = []
        pagina = 1
        while True:
            parametros: dict[str, str | int] = {"limit": tamanho, "page": pagina}
            if tipo is not None:
                parametros["type"] = tipo
            dados = self._get("/quote/list", parametros)
            ativos = dados.get("stocks")
            if not isinstance(ativos, list):
                raise ErroResposta("A resposta da brapi não trouxe a lista 'stocks'.")
            for ativo in ativos:
                if not isinstance(ativo, dict):
                    continue
                cotacao = _cotacao_de_lista(ativo)
                if cotacao is None:
                    continue
                cotacoes.append(cotacao)
                if limite > 0 and len(cotacoes) >= limite:
                    break
            if limite > 0 and len(cotacoes) >= limite:
                break
            total_paginas = dados.get("totalPages")
            if not dados.get("hasNextPage") or (isinstance(total_paginas, int) and pagina >= total_paginas):
                break
            pagina += 1
        return Coleta(fonte=self.nome, comando="mercado", cotacoes=cotacoes)

    def cotacoes(self, tickers: list[str]) -> Coleta:
        """Consulta os detalhes de um ou mais tickers."""
        alvos = list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))
        if not alvos:
            raise ErroFonte("Informe ao menos um ticker para consultar.")
        dados = self._get(f"/quote/{','.join(alvos)}", {})
        resultados = dados.get("results")
        if not isinstance(resultados, list):
            raise ErroResposta("A resposta da brapi não trouxe a lista 'results'.")
        cotacoes = [
            cotacao
            for item in resultados
            if isinstance(item, dict) and (cotacao := _cotacao_de_detalhe(item)) is not None
        ]
        if not cotacoes:
            raise ErroResposta("A brapi não retornou cotações para os tickers informados.")
        return Coleta(fonte=self.nome, comando="cotacoes", cotacoes=cotacoes)
