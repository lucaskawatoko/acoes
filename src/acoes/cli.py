"""Interface de linha de comando do `acoes`."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel

from acoes import __version__
from acoes.apresentacao import (
    montar_resumo,
    painel_vazio,
    tabela_cotacoes,
    tabela_detalhes,
    tabela_historico,
)
from acoes.armazenamento import BancoDados
from acoes.config import caminho_banco_padrao
from acoes.erros import ErroAcoes, ErroFonte
from acoes.exportacao import (
    escrever_atomico,
    formatar_csv,
    formatar_historico_csv,
    formatar_historico_json,
    formatar_json,
)
from acoes.fontes import BrapiFonte, DemoFonte, Fonte
from acoes.modelos import Coleta, RegistroHistorico

app = typer.Typer(
    name="acoes",
    help="Monitor de cotações da B3 com histórico em SQLite, tabelas no terminal e exportação CSV/JSON.",
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode="rich",
)
console = Console()
console_erro = Console(stderr=True)


class Formato(StrEnum):
    """Formato da saída no terminal."""

    TABELA = "tabela"
    CSV = "csv"
    JSON = "json"


class FormatoArquivo(StrEnum):
    """Formato de um arquivo de exportação."""

    CSV = "csv"
    JSON = "json"


class FonteNome(StrEnum):
    """Fontes de dados disponíveis."""

    BRAPI = "brapi"
    DEMO = "demo"


class TipoAtivo(StrEnum):
    """Filtro de tipo de ativo (apenas para a brapi)."""

    TODOS = "todos"
    STOCK = "stock"
    FUND = "fund"
    BDR = "bdr"


def _versao_callback(valor: bool) -> None:
    if valor:
        typer.echo(f"acoes {__version__}")
        raise typer.Exit()


def _exibir_erro(mensagem: str, titulo: str = "Erro") -> None:
    console_erro.print(Panel(mensagem, title=titulo, title_align="left", border_style="red"))


@contextmanager
def _tratar_erros() -> Iterator[None]:
    try:
        yield
    except ErroAcoes as exc:
        _exibir_erro(str(exc))
        raise typer.Exit(code=1) from exc
    except OSError as exc:
        _exibir_erro(f"Falha ao acessar arquivo: {exc}")
        raise typer.Exit(code=1) from exc
    except KeyboardInterrupt as exc:
        console_erro.print("[yellow]Operação interrompida.[/yellow]")
        raise typer.Exit(code=130) from exc


def _criar_fonte(nome: FonteNome, *, timeout: float, tentativas: int) -> Fonte:
    if nome is FonteNome.DEMO:
        return DemoFonte()
    return BrapiFonte(timeout=timeout, tentativas=tentativas)


def _validar_saida(saida: Path | None) -> FormatoArquivo | None:
    if saida is None:
        return None
    sufixo = saida.suffix.lower()
    if sufixo == ".json":
        return FormatoArquivo.JSON
    if sufixo == ".csv":
        return FormatoArquivo.CSV
    raise typer.BadParameter("use um arquivo com extensão .csv ou .json", param_hint="--saida")


def _exportar_coleta(coleta: Coleta, saida: Path, formato: FormatoArquivo) -> None:
    conteudo = formatar_json(coleta) if formato is FormatoArquivo.JSON else formatar_csv(coleta)
    escrever_atomico(saida, conteudo)


def _exportar_historico(registros: list[RegistroHistorico], saida: Path, formato: FormatoArquivo) -> None:
    conteudo = (
        formatar_historico_json(registros) if formato is FormatoArquivo.JSON else formatar_historico_csv(registros)
    )
    escrever_atomico(saida, conteudo)


def _imprimir_coleta(coleta: Coleta, formato: Formato, *, silencioso: bool, detalhes: bool = False) -> None:
    if silencioso:
        return
    if formato is Formato.CSV:
        typer.echo(formatar_csv(coleta), nl=False)
        return
    if formato is Formato.JSON:
        typer.echo(formatar_json(coleta), nl=False)
        return
    console.print(tabela_detalhes(coleta) if detalhes else tabela_cotacoes(coleta))


@app.callback()
def principal(
    versao: Annotated[
        bool | None,
        typer.Option("--version", "-V", callback=_versao_callback, is_eager=True, help="Mostra a versão e sai."),
    ] = None,
) -> None:
    """Monitor de cotações da B3 com histórico em SQLite.

    Coleta cotações da brapi.dev (ou da fonte offline `demo`), guarda um histórico
    local em SQLite e exporta os dados para CSV ou JSON.
    """


@app.command("coletar")
def coletar(
    fonte: Annotated[
        FonteNome,
        typer.Option("--fonte", "-f", help="Fonte dos dados: brapi (online) ou demo (offline, para testes)."),
    ] = FonteNome.BRAPI,
    limite: Annotated[
        int,
        typer.Option("--limite", "-n", min=0, help="Número máximo de ativos (0 = todos)."),
    ] = 50,
    tipo: Annotated[
        TipoAtivo,
        typer.Option("--tipo", "-t", help="Filtra por tipo de ativo (apenas na fonte brapi)."),
    ] = TipoAtivo.TODOS,
    saida: Annotated[
        Path | None,
        typer.Option("--saida", "-o", help="Exporta a coleta para um arquivo .csv ou .json."),
    ] = None,
    formato: Annotated[
        Formato,
        typer.Option("--formato", help="Formato da saída no terminal: tabela, csv ou json."),
    ] = Formato.TABELA,
    banco: Annotated[
        Path | None,
        typer.Option("--banco", "-b", help="Caminho do banco SQLite (padrão: ~/.local/share/acoes/acoes.db)."),
    ] = None,
    nao_salvar: Annotated[
        bool,
        typer.Option("--nao-salvar", help="Não grava a coleta no histórico."),
    ] = False,
    silencioso: Annotated[
        bool,
        typer.Option("--silencioso", "-q", help="Não imprime nada no stdout."),
    ] = False,
    timeout: Annotated[
        float,
        typer.Option("--timeout", min=0.1, help="Tempo máximo por requisição, em segundos."),
    ] = 10.0,
    tentativas: Annotated[
        int,
        typer.Option("--tentativas", min=1, max=10, help="Tentativas em caso de erro transitório."),
    ] = 3,
) -> None:
    """Coleta cotações do mercado, mostra uma tabela e salva no histórico."""
    with _tratar_erros():
        formato_arquivo = _validar_saida(saida)
        if not silencioso:
            console_erro.print(f"[dim]Coletando cotações via [bold]{fonte.value}[/bold]…[/dim]")
        fonte_dados = _criar_fonte(fonte, timeout=timeout, tentativas=tentativas)
        coleta = fonte_dados.coletar(limite=limite, tipo=None if tipo is TipoAtivo.TODOS else tipo.value)
        if not coleta.cotacoes:
            raise ErroFonte("Nenhuma cotação foi retornada pela fonte.")
        if saida is not None and formato_arquivo is not None:
            _exportar_coleta(coleta, saida, formato_arquivo)
            if not silencioso:
                console_erro.print(f"[green]Arquivo escrito:[/green] {saida}")
        if not nao_salvar:
            banco_dados = BancoDados(banco or caminho_banco_padrao())
            coleta_id = banco_dados.salvar(coleta)
            if not silencioso:
                console_erro.print(f"[dim]Coleta #{coleta_id} salva em {banco_dados.caminho}[/dim]")
        _imprimir_coleta(coleta, formato, silencioso=silencioso)


@app.command("cotacao")
def cotacao(
    tickers: Annotated[list[str], typer.Argument(help="Um ou mais tickers B3 (ex.: PETR4 VALE3 ITUB4).")],
    fonte: Annotated[
        FonteNome,
        typer.Option("--fonte", "-f", help="Fonte dos dados: brapi (online) ou demo (offline, para testes)."),
    ] = FonteNome.BRAPI,
    saida: Annotated[
        Path | None,
        typer.Option("--saida", "-o", help="Exporta as cotações para um arquivo .csv ou .json."),
    ] = None,
    formato: Annotated[
        Formato,
        typer.Option("--formato", help="Formato da saída no terminal: tabela, csv ou json."),
    ] = Formato.TABELA,
    banco: Annotated[
        Path | None,
        typer.Option("--banco", "-b", help="Caminho do banco SQLite (padrão: ~/.local/share/acoes/acoes.db)."),
    ] = None,
    nao_salvar: Annotated[
        bool,
        typer.Option("--nao-salvar", help="Não grava a consulta no histórico."),
    ] = False,
    silencioso: Annotated[
        bool,
        typer.Option("--silencioso", "-q", help="Não imprime nada no stdout."),
    ] = False,
    timeout: Annotated[
        float,
        typer.Option("--timeout", min=0.1, help="Tempo máximo por requisição, em segundos."),
    ] = 10.0,
    tentativas: Annotated[
        int,
        typer.Option("--tentativas", min=1, max=10, help="Tentativas em caso de erro transitório."),
    ] = 3,
) -> None:
    """Consulta os detalhes de tickers específicos e salva no histórico."""
    with _tratar_erros():
        formato_arquivo = _validar_saida(saida)
        if not silencioso:
            console_erro.print(f"[dim]Consultando cotações via [bold]{fonte.value}[/bold]…[/dim]")
        fonte_dados = _criar_fonte(fonte, timeout=timeout, tentativas=tentativas)
        coleta = fonte_dados.cotacoes(tickers)
        if saida is not None and formato_arquivo is not None:
            _exportar_coleta(coleta, saida, formato_arquivo)
            if not silencioso:
                console_erro.print(f"[green]Arquivo escrito:[/green] {saida}")
        if not nao_salvar:
            banco_dados = BancoDados(banco or caminho_banco_padrao())
            coleta_id = banco_dados.salvar(coleta)
            if not silencioso:
                console_erro.print(f"[dim]Coleta #{coleta_id} salva em {banco_dados.caminho}[/dim]")
        _imprimir_coleta(coleta, formato, silencioso=silencioso, detalhes=True)


@app.command("historico")
def historico(
    alvo: Annotated[
        str | None,
        typer.Argument(help="Ticker ou parte do nome do ativo (opcional)."),
    ] = None,
    limite: Annotated[
        int,
        typer.Option("--limite", "-n", min=1, max=1000, help="Máximo de registros a mostrar."),
    ] = 20,
    formato: Annotated[
        Formato,
        typer.Option("--formato", help="Formato da saída no terminal: tabela, csv ou json."),
    ] = Formato.TABELA,
    saida: Annotated[
        Path | None,
        typer.Option("--saida", "-o", help="Exporta o histórico para um arquivo .csv ou .json."),
    ] = None,
    banco: Annotated[
        Path | None,
        typer.Option("--banco", "-b", help="Caminho do banco SQLite (padrão: ~/.local/share/acoes/acoes.db)."),
    ] = None,
    silencioso: Annotated[
        bool,
        typer.Option("--silencioso", "-q", help="Não imprime nada no stdout."),
    ] = False,
) -> None:
    """Mostra o histórico de cotações registradas no banco local."""
    with _tratar_erros():
        formato_arquivo = _validar_saida(saida)
        caminho_db = banco or caminho_banco_padrao()
        registros: list[RegistroHistorico] = []
        if caminho_db.exists():
            registros = BancoDados(caminho_db).historico(alvo, limite)
        if saida is not None and formato_arquivo is not None:
            _exportar_historico(registros, saida, formato_arquivo)
            if not silencioso:
                console_erro.print(f"[green]Arquivo escrito:[/green] {saida}")
        if silencioso:
            return
        if formato is Formato.CSV:
            typer.echo(formatar_historico_csv(registros), nl=False)
            return
        if formato is Formato.JSON:
            typer.echo(formatar_historico_json(registros), nl=False)
            return
        if not registros:
            filtro = f" para “{alvo.strip()}”" if alvo and alvo.strip() else ""
            console.print(
                painel_vazio(
                    "Histórico vazio",
                    f"Nenhuma coleta encontrada{filtro}. Rode `acoes coletar` para registrar cotações.",
                )
            )
            return
        console.print(tabela_historico(registros, alvo=alvo))


@app.command("resumo")
def resumo(
    banco: Annotated[
        Path | None,
        typer.Option("--banco", "-b", help="Caminho do banco SQLite (padrão: ~/.local/share/acoes/acoes.db)."),
    ] = None,
    top: Annotated[
        int,
        typer.Option("--top", min=1, max=20, help="Quantidade de ativos em cada ranking (altas e baixas)."),
    ] = 5,
) -> None:
    """Resume a última coleta, com contagem de altas/baixas e rankings."""
    with _tratar_erros():
        caminho_db = banco or caminho_banco_padrao()
        if not caminho_db.exists():
            console.print(
                painel_vazio(
                    "Nenhuma coleta ainda",
                    "Rode `acoes coletar` para registrar a primeira coleta e depois consulte o resumo.",
                )
            )
            return
        banco_dados = BancoDados(caminho_db)
        ultima = banco_dados.ultima()
        if ultima is None:
            console.print(
                painel_vazio(
                    "Nenhuma coleta ainda",
                    "Rode `acoes coletar` para registrar a primeira coleta e depois consulte o resumo.",
                )
            )
            return
        console.print(
            montar_resumo(
                ultima,
                total_coletas=banco_dados.total_coletas(),
                top=top,
                caminho_banco=str(banco_dados.caminho),
            )
        )
