from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from acoes.armazenamento import BancoDados
from acoes.cli import app
from acoes.erros import ErroFonte


def _saida(resultado: object) -> str:
    return getattr(resultado, "stdout", "") + getattr(resultado, "stderr", "")


def test_version(runner: CliRunner) -> None:
    resultado = runner.invoke(app, ["--version"])

    assert resultado.exit_code == 0
    assert resultado.stdout.strip() == "acoes 1.0.0"


def test_help_lista_comandos(runner: CliRunner) -> None:
    resultado = runner.invoke(app, ["--help"])

    assert resultado.exit_code == 0
    for comando in ("coletar", "cotacao", "historico", "resumo"):
        assert comando in resultado.stdout


def test_sem_argumentos_mostra_ajuda(runner: CliRunner) -> None:
    resultado = runner.invoke(app, [])

    assert "Usage" in _saida(resultado)


def test_coletar_demo_mostra_tabela_e_salva_no_historico(runner: CliRunner, tmp_path: Path) -> None:
    banco = tmp_path / "dados" / "acoes.db"

    resultado = runner.invoke(app, ["coletar", "--fonte", "demo", "--limite", "3", "--banco", str(banco)])

    assert resultado.exit_code == 0
    assert "PETR4" in resultado.stdout
    assert "Cotações ·" in resultado.stdout
    assert "Coletando cotações via" in resultado.stderr
    assert "Coleta #1 salva em" in resultado.stderr

    banco_dados = BancoDados(banco)
    assert banco_dados.total_coletas() == 1
    ultima = banco_dados.ultima()
    assert ultima is not None
    assert ultima.total == 3
    assert ultima.fonte == "demo"
    assert ultima.comando == "mercado"


def test_coletar_com_nao_salvar_nao_cria_banco(runner: CliRunner, tmp_path: Path) -> None:
    banco = tmp_path / "nao-criar.db"

    resultado = runner.invoke(
        app, ["coletar", "--fonte", "demo", "--limite", "2", "--nao-salvar", "--banco", str(banco)]
    )

    assert resultado.exit_code == 0
    assert not banco.exists()
    assert "Coleta #" not in resultado.stderr


def test_coletar_silencioso_exporta_csv_sem_imprimir(runner: CliRunner, tmp_path: Path) -> None:
    saida = tmp_path / "export" / "dados.csv"

    resultado = runner.invoke(
        app,
        [
            "coletar",
            "--fonte",
            "demo",
            "--limite",
            "2",
            "--nao-salvar",
            "--saida",
            str(saida),
            "--silencioso",
        ],
    )

    assert resultado.exit_code == 0
    assert resultado.stdout == ""
    assert resultado.stderr == ""
    linhas = saida.read_text(encoding="utf-8").splitlines()
    assert linhas[0].startswith("coletado_em,fonte,ticker,nome,")
    assert len(linhas) == 3
    assert "PETR4" in linhas[1]


def test_coletar_formato_csv_no_stdout(runner: CliRunner, tmp_path: Path) -> None:
    banco = tmp_path / "acoes.db"

    resultado = runner.invoke(
        app,
        ["coletar", "--fonte", "demo", "--limite", "2", "--formato", "csv", "--banco", str(banco)],
    )

    assert resultado.exit_code == 0
    linhas = list(csv.DictReader(io.StringIO(resultado.stdout)))
    assert [linha["ticker"] for linha in linhas] == ["PETR4", "VALE3"]
    assert "Coletando cotações via" not in resultado.stdout
    assert "Coletando cotações via" in resultado.stderr
    assert banco.exists()


def test_coletar_formato_json_no_stdout(runner: CliRunner, tmp_path: Path) -> None:
    banco = tmp_path / "acoes.db"

    resultado = runner.invoke(
        app,
        ["coletar", "--fonte", "demo", "--limite", "2", "--formato", "json", "--nao-salvar", "--banco", str(banco)],
    )

    assert resultado.exit_code == 0
    dados = json.loads(resultado.stdout)
    assert dados["fonte"] == "demo"
    assert [c["ticker"] for c in dados["cotacoes"]] == ["PETR4", "VALE3"]
    assert not banco.exists()


def test_coletar_exporta_json_pela_extensao(runner: CliRunner, tmp_path: Path) -> None:
    saida = tmp_path / "dados.json"

    resultado = runner.invoke(
        app,
        ["coletar", "--fonte", "demo", "--limite", "2", "--nao-salvar", "--saida", str(saida), "--silencioso"],
    )

    assert resultado.exit_code == 0
    dados = json.loads(saida.read_text(encoding="utf-8"))
    assert len(dados["cotacoes"]) == 2


def test_coletar_rejeita_extensao_desconhecida_de_saida(runner: CliRunner, tmp_path: Path) -> None:
    resultado = runner.invoke(
        app,
        ["coletar", "--fonte", "demo", "--limite", "1", "--nao-salvar", "--saida", str(tmp_path / "dados.txt")],
    )

    assert resultado.exit_code == 2
    assert "extensão .csv ou .json" in _saida(resultado)


def test_coletar_filtra_por_tipo_e_aceita_limite_zero(runner: CliRunner) -> None:
    resultado = runner.invoke(
        app,
        ["coletar", "--fonte", "demo", "--tipo", "fund", "--nao-salvar", "--formato", "json"],
    )
    assert resultado.exit_code == 0
    assert [c["ticker"] for c in json.loads(resultado.stdout)["cotacoes"]] == ["MXRF11"]

    tudo = runner.invoke(app, ["coletar", "--fonte", "demo", "--limite", "0", "--nao-salvar", "--formato", "json"])
    assert tudo.exit_code == 0
    assert len(json.loads(tudo.stdout)["cotacoes"]) == 12


def test_cotacao_mostra_detalhes_e_salva(runner: CliRunner, tmp_path: Path) -> None:
    banco = tmp_path / "acoes.db"

    resultado = runner.invoke(
        app,
        ["cotacao", "petr4", "VALE3", "--fonte", "demo", "--banco", str(banco)],
    )

    assert resultado.exit_code == 0
    assert "PETR4" in resultado.stdout
    assert "VALE3" in resultado.stdout
    assert "Cotações detalhadas ·" in resultado.stdout
    assert "52 sem." in resultado.stdout
    banco_dados = BancoDados(banco)
    ultima = banco_dados.ultima()
    assert ultima is not None
    assert ultima.comando == "cotacoes"
    assert ultima.total == 2


def test_cotacao_formato_json_e_ticker_desconhecido(runner: CliRunner) -> None:
    resultado = runner.invoke(
        app,
        ["cotacao", "petr4", "--fonte", "demo", "--nao-salvar", "--formato", "json"],
    )
    assert resultado.exit_code == 0
    dados = json.loads(resultado.stdout)
    assert dados["cotacoes"][0]["ticker"] == "PETR4"
    assert dados["cotacoes"][0]["maxima"] == 42.38

    desconhecido = runner.invoke(app, ["cotacao", "XXXX", "--fonte", "demo", "--nao-salvar"])
    assert desconhecido.exit_code == 1
    assert "Nenhum ticker encontrado" in _saida(desconhecido)


def test_cotacao_exige_ao_menos_um_ticker(runner: CliRunner) -> None:
    resultado = runner.invoke(app, ["cotacao", "--fonte", "demo"])

    assert resultado.exit_code == 2
    assert "Missing argument" in _saida(resultado)


def test_erro_da_fonte_mostra_painel_e_sai_com_codigo_1(runner: CliRunner, monkeypatch: pytest.MonkeyPatch) -> None:
    class FonteQuebrada:
        nome = "brapi"

        def coletar(self, **kwargs: object) -> None:
            raise ErroFonte("falha simulada")

        def cotacoes(self, tickers: list[str]) -> None:
            raise ErroFonte("falha simulada")

    monkeypatch.setattr("acoes.cli._criar_fonte", lambda *args, **kwargs: FonteQuebrada())

    resultado = runner.invoke(app, ["coletar", "--nao-salvar"])

    assert resultado.exit_code == 1
    assert "falha simulada" in resultado.stderr
    assert "Erro" in resultado.stderr


def test_erro_de_arquivo_e_interrupcao_sao_tratados(
    runner: CliRunner, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def falhar_escrita(*args: object, **kwargs: object) -> None:
        raise OSError("disco cheio")

    monkeypatch.setattr("acoes.cli.escrever_atomico", falhar_escrita)
    resultado = runner.invoke(
        app,
        ["coletar", "--fonte", "demo", "--limite", "1", "--nao-salvar", "--saida", str(tmp_path / "x.csv")],
    )
    assert resultado.exit_code == 1
    assert "Falha ao acessar arquivo" in resultado.stderr
    assert "disco cheio" in resultado.stderr

    def interromper(*args: object, **kwargs: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr("acoes.cli._criar_fonte", interromper)
    interrompido = runner.invoke(app, ["coletar", "--fonte", "demo", "--limite", "1", "--nao-salvar"])
    assert interrompido.exit_code == 130
    assert "Operação interrompida" in interrompido.stderr


def test_historico_vazio_nao_cria_banco(runner: CliRunner, tmp_path: Path) -> None:
    banco = tmp_path / "nao-existe.db"

    resultado = runner.invoke(app, ["historico", "--banco", str(banco)])
    assert resultado.exit_code == 0
    assert "Histórico vazio" in resultado.stdout
    assert "Nenhuma coleta encontrada" in resultado.stdout

    filtrado = runner.invoke(app, ["historico", "PETR4", "--banco", str(banco)])
    assert "para “PETR4”" in filtrado.stdout

    como_json = runner.invoke(app, ["historico", "--banco", str(banco), "--formato", "json"])
    assert como_json.exit_code == 0
    assert json.loads(como_json.stdout) == []

    como_csv = runner.invoke(app, ["historico", "--banco", str(banco), "--formato", "csv"])
    assert como_csv.stdout.splitlines() == ["coletado_em,fonte,ticker,nome,ultimo,variacao_pct,valor_mercado,volume"]

    assert not banco.exists()


def test_historico_mostra_registros_e_exporta(runner: CliRunner, tmp_path: Path) -> None:
    banco = tmp_path / "acoes.db"
    runner.invoke(app, ["coletar", "--fonte", "demo", "--limite", "3", "--banco", str(banco), "--silencioso"])
    runner.invoke(app, ["coletar", "--fonte", "demo", "--limite", "2", "--banco", str(banco), "--silencioso"])

    como_json = runner.invoke(app, ["historico", "--banco", str(banco), "--formato", "json"])
    assert como_json.exit_code == 0
    registros = json.loads(como_json.stdout)
    assert [r["ticker"] for r in registros] == ["PETR4", "VALE3", "PETR4", "VALE3", "ITUB4"]
    assert all(r["fonte"] == "demo" for r in registros)

    filtrado = runner.invoke(app, ["historico", "PETR4", "--banco", str(banco), "--formato", "json"])
    assert [r["ticker"] for r in json.loads(filtrado.stdout)] == ["PETR4", "PETR4"]

    tabela = runner.invoke(app, ["historico", "PETR4", "--banco", str(banco)])
    assert tabela.exit_code == 0
    assert "Histórico · PETR4" in tabela.stdout
    assert "2 registro(s)" in tabela.stdout

    todas = runner.invoke(app, ["historico", "--banco", str(banco)])
    assert "Histórico · todos os ativos" in todas.stdout
    assert "5 registro(s)" in todas.stdout

    saida = tmp_path / "historico.csv"
    exportado = runner.invoke(
        app,
        ["historico", "--banco", str(banco), "--saida", str(saida), "--silencioso"],
    )
    assert exportado.exit_code == 0
    assert len(saida.read_text(encoding="utf-8").splitlines()) == 6


def test_resumo_vazio_nao_cria_banco(runner: CliRunner, tmp_path: Path) -> None:
    banco = tmp_path / "nao-existe.db"

    resultado = runner.invoke(app, ["resumo", "--banco", str(banco)])

    assert resultado.exit_code == 0
    assert "Nenhuma coleta ainda" in resultado.stdout
    assert not banco.exists()


def test_resumo_mostra_ultima_coleta(runner: CliRunner, tmp_path: Path) -> None:
    banco = tmp_path / "acoes.db"
    runner.invoke(app, ["coletar", "--fonte", "demo", "--limite", "6", "--banco", str(banco), "--silencioso"])

    resultado = runner.invoke(app, ["resumo", "--banco", str(banco), "--top", "2"])

    assert resultado.exit_code == 0
    assert "Resumo do mercado" in resultado.stdout
    assert "Ativos: 6" in resultado.stdout
    assert "Altas: 3" in resultado.stdout
    assert "Baixas: 2" in resultado.stdout
    assert "Estáveis: 1" in resultado.stdout
    assert "Maiores altas" in resultado.stdout
    assert "BBAS3" in resultado.stdout
    assert "Maiores baixas" in resultado.stdout
    assert "WEGE3" in resultado.stdout
    assert "Coletas no histórico: 1" in resultado.stdout
    assert f"Banco: {banco}" in resultado.stdout
