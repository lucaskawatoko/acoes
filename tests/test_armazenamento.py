from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from acoes.armazenamento import BancoDados
from acoes.erros import ErroArmazenamento
from acoes.modelos import Coleta, Cotacao


def _cotacao(ticker: str, nome: str, ultimo: float = 10.0, variacao: float = 1.0) -> Cotacao:
    return Cotacao(
        ticker=ticker,
        nome=nome,
        ultimo=ultimo,
        maxima=11.0,
        minima=9.0,
        abertura=9.5,
        fechamento_anterior=9.9,
        variacao_pct=variacao,
        valor_mercado=1_000_000.0,
        volume=100.0,
        setor="Finance",
        tipo="stock",
        pl=5.5,
        lpa=1.1,
        maxima_52s=12.0,
        minima_52s=8.0,
    )


def _coleta(quando: datetime, cotacoes: list[Cotacao], *, fonte: str = "demo", comando: str = "mercado") -> Coleta:
    return Coleta(coletado_em=quando, fonte=fonte, comando=comando, cotacoes=cotacoes)


def test_banco_vazio(tmp_path: Path) -> None:
    banco = BancoDados(tmp_path / "vazio.db")

    assert banco.total_coletas() == 0
    assert banco.ultima() is None
    assert banco.historico() == []


def test_salvar_e_recuperar_ultima_coleta_com_todos_os_campos(tmp_path: Path) -> None:
    banco = BancoDados(tmp_path / "sub" / "dados.db")
    coleta = _coleta(
        datetime(2026, 12, 30, 12, 0, tzinfo=UTC),
        [_cotacao("PETR4", "Petrobras PN", 42.11, 1.15), _cotacao("VALE3", "Vale ON", 61.2, -0.84)],
        comando="cotacoes",
    )

    coleta_id = banco.salvar(coleta)

    assert coleta_id == 1
    assert banco.caminho.exists()
    assert banco.total_coletas() == 1
    assert banco.ultima() == coleta

    segunda = _coleta(datetime(2026, 12, 31, 9, 30, tzinfo=UTC), [_cotacao("ITUB4", "Itaú Unibanco PN")])
    assert banco.salvar(segunda) == 2
    assert banco.total_coletas() == 2
    assert banco.ultima() == segunda


def test_historico_ordena_do_mais_recente_para_o_mais_antigo(tmp_path: Path) -> None:
    banco = BancoDados(tmp_path / "dados.db")
    antiga = _coleta(
        datetime(2026, 1, 1, 10, 0, tzinfo=UTC),
        [_cotacao("PETR4", "Petrobras PN"), _cotacao("VALE3", "Vale ON")],
        fonte="antiga",
    )
    recente = _coleta(
        datetime(2026, 1, 2, 10, 0, tzinfo=UTC),
        [_cotacao("ITUB4", "Itaú Unibanco PN", 36.4, 0.41), _cotacao("PETR4", "Petrobras PN", 43.0, 1.2)],
    )
    banco.salvar(antiga)
    banco.salvar(recente)

    registros = banco.historico()

    assert len(registros) == 4
    assert [r.ticker for r in registros] == ["ITUB4", "PETR4", "PETR4", "VALE3"]
    assert registros[0].coletado_em == datetime(2026, 1, 2, 10, 0, tzinfo=UTC)
    assert registros[0].fonte == "demo"
    assert registros[0].nome == "Itaú Unibanco PN"
    assert registros[0].ultimo == 36.4
    assert registros[0].variacao_pct == 0.41
    assert registros[0].valor_mercado == 1_000_000.0
    assert registros[0].volume == 100.0
    assert registros[-1].coletado_em == datetime(2026, 1, 1, 10, 0, tzinfo=UTC)
    assert registros[-1].fonte == "antiga"


def test_historico_filtra_por_ticker_ou_nome_e_respeita_limite(tmp_path: Path) -> None:
    banco = BancoDados(tmp_path / "dados.db")
    banco.salvar(
        _coleta(
            datetime(2026, 1, 1, 10, 0, tzinfo=UTC),
            [_cotacao("PETR4", "Petrobras PN"), _cotacao("ITUB4", "Itaú Unibanco PN")],
        )
    )

    por_ticker = banco.historico(" petr4 ")
    assert [r.ticker for r in por_ticker] == ["PETR4"]

    por_nome = banco.historico("unibanco")
    assert [r.ticker for r in por_nome] == ["ITUB4"]

    assert banco.historico("inexistente") == []
    assert len(banco.historico(limite=1)) == 1


def test_erro_ao_abrir_caminho_que_e_diretorio(tmp_path: Path) -> None:
    diretorio = tmp_path / "pasta"
    diretorio.mkdir()

    with pytest.raises(ErroArmazenamento, match="Não foi possível abrir o banco"):
        BancoDados(diretorio).total_coletas()


def test_erro_em_arquivo_corrompido(tmp_path: Path) -> None:
    corrompido = tmp_path / "corrompido.db"
    corrompido.write_bytes(b"isto nao e um banco sqlite " * 20)

    with pytest.raises(ErroArmazenamento, match="Erro ao acessar o banco"):
        BancoDados(corrompido).total_coletas()
