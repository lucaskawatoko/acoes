from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from acoes.exportacao import (
    COLUNAS_COTACAO,
    COLUNAS_HISTORICO,
    escrever_atomico,
    formatar_csv,
    formatar_historico_csv,
    formatar_historico_json,
    formatar_json,
)
from acoes.modelos import Coleta, Cotacao, RegistroHistorico

QUANDO = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)


def _coleta_exemplo() -> Coleta:
    return Coleta(
        coletado_em=QUANDO,
        fonte="demo",
        cotacoes=[
            Cotacao(
                ticker="PETR4",
                nome="Petrobras PN",
                ultimo=42.11,
                maxima=42.38,
                variacao_pct=1.15,
                valor_mercado=570_743_927_379.0,
                volume=4_123_456.0,
                setor="Energy Minerals",
                tipo="stock",
                pl=6.4,
                lpa=6.58,
            ),
            Cotacao(ticker="ITUB4", nome="Itaú Unibanco PN", ultimo=36.4, variacao_pct=0.41, tipo="stock"),
        ],
    )


def _registro(ticker: str = "PETR4", nome: str = "Petrobras PN") -> RegistroHistorico:
    return RegistroHistorico(
        coletado_em=QUANDO,
        fonte="demo",
        ticker=ticker,
        nome=nome,
        ultimo=42.11,
        variacao_pct=1.15,
        valor_mercado=570_743_927_379.0,
        volume=4_123_456.0,
    )


def test_formatar_csv_inclui_cabecalho_e_valores() -> None:
    texto = formatar_csv(_coleta_exemplo())

    linhas = texto.splitlines()
    assert linhas[0] == ",".join(COLUNAS_COTACAO)
    registros = list(csv.DictReader(io.StringIO(texto)))
    assert len(registros) == 2
    assert registros[0]["coletado_em"] == "2026-12-30T12:00:00+00:00"
    assert registros[0]["fonte"] == "demo"
    assert registros[0]["ticker"] == "PETR4"
    assert registros[0]["ultimo"] == "42.11"
    assert registros[0]["maxima"] == "42.38"
    assert registros[0]["setor"] == "Energy Minerals"
    assert registros[0]["pl"] == "6.4"
    assert registros[0]["minima"] == ""
    assert registros[1]["ticker"] == "ITUB4"
    assert registros[1]["nome"] == "Itaú Unibanco PN"


def test_formatar_csv_de_coleta_vazia_tem_apenas_cabecalho() -> None:
    vazia = Coleta(coletado_em=QUANDO, fonte="demo", cotacoes=[])

    assert formatar_csv(vazia).splitlines() == [",".join(COLUNAS_COTACAO)]


def test_formatar_json_preserva_estrutura_e_acentos() -> None:
    texto = formatar_json(_coleta_exemplo())

    assert "Itaú Unibanco PN" in texto
    dados = json.loads(texto)
    assert dados["coletado_em"] == "2026-12-30T12:00:00Z"
    assert dados["fonte"] == "demo"
    assert dados["comando"] == "mercado"
    assert len(dados["cotacoes"]) == 2
    assert dados["cotacoes"][0]["ticker"] == "PETR4"
    assert dados["cotacoes"][0]["minima"] is None
    assert dados["cotacoes"][1]["variacao_pct"] == 0.41


def test_formatar_historico_csv_e_json() -> None:
    registros = [_registro(), _registro(ticker="VALE3", nome="Vale ON")]

    csv_texto = formatar_historico_csv(registros)
    linhas = list(csv.DictReader(io.StringIO(csv_texto)))
    assert csv_texto.splitlines()[0] == ",".join(COLUNAS_HISTORICO)
    assert [linha["ticker"] for linha in linhas] == ["PETR4", "VALE3"]
    assert linhas[0]["ultimo"] == "42.11"

    lista = json.loads(formatar_historico_json(registros))
    assert [item["ticker"] for item in lista] == ["PETR4", "VALE3"]
    assert lista[0]["coletado_em"] == "2026-12-30T12:00:00Z"


def test_formatar_historico_vazio() -> None:
    assert formatar_historico_csv([]).splitlines() == [",".join(COLUNAS_HISTORICO)]
    assert formatar_historico_json([]) == "[]\n"


def test_escrever_atomico_cria_diretorios_e_nao_deixa_temporarios(tmp_path: Path) -> None:
    destino = tmp_path / "sub" / "dados.csv"

    escrever_atomico(destino, "a,b\n1,2\n")

    assert destino.read_text(encoding="utf-8") == "a,b\n1,2\n"
    assert [arquivo.name for arquivo in destino.parent.iterdir()] == ["dados.csv"]


def test_escrever_atomico_substitui_arquivo_existente(tmp_path: Path) -> None:
    destino = tmp_path / "dados.json"
    destino.write_text("conteudo antigo", encoding="utf-8")

    escrever_atomico(destino, '{"novo": true}\n')

    assert destino.read_text(encoding="utf-8") == '{"novo": true}\n'


def test_escrever_atomico_preserva_destino_se_falhar(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    destino = tmp_path / "dados.csv"
    destino.write_text("antigo\n", encoding="utf-8")

    def falhar(*args: object, **kwargs: object) -> None:
        raise OSError("disco cheio")

    monkeypatch.setattr("acoes.exportacao.os.replace", falhar)

    with pytest.raises(OSError, match="disco cheio"):
        escrever_atomico(destino, "novo\n")

    assert destino.read_text(encoding="utf-8") == "antigo\n"
    assert [arquivo.name for arquivo in tmp_path.iterdir()] == ["dados.csv"]
