"""Formatação em pt-BR e renderização de tabelas e painéis no terminal."""

from __future__ import annotations

from datetime import datetime

from rich import box
from rich.columns import Columns
from rich.console import Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from acoes.modelos import Coleta, Cotacao, RegistroHistorico

ESTILO_ALTA = "bold green"
ESTILO_BAIXA = "bold red"
ESTILO_NEUTRO = "dim"
ESTILO_CABECALHO = "bold cyan"
ESTILO_BORDA = "dim"

_DIVISORES_COMPACTOS = (
    (1_000_000_000_000, "tri"),
    (1_000_000_000, "bi"),
    (1_000_000, "mi"),
    (1_000, "mil"),
)


def formatar_numero(valor: float, casas: int = 2) -> str:
    """Formata um número com separador de milhar `.` e decimal `,`."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def formatar_moeda(valor: float | None, casas: int = 2) -> str:
    """Formata um valor monetário em reais; `None` vira `—`."""
    if valor is None:
        return "—"
    return f"R$ {formatar_numero(valor, casas)}"


def _compacto(valor: float) -> str:
    for divisor, sufixo in _DIVISORES_COMPACTOS:
        if abs(valor) >= divisor:
            return f"{formatar_numero(valor / divisor, 1)} {sufixo}"
    return formatar_numero(valor, 0)


def formatar_moeda_compacta(valor: float | None) -> str:
    """Formata um valor monetário abreviado (ex.: `R$ 570,7 bi`)."""
    if valor is None:
        return "—"
    return f"R$ {_compacto(valor)}"


def formatar_numero_compacto(valor: float | None) -> str:
    """Formata um número abreviado (ex.: `4,1 bi`)."""
    if valor is None:
        return "—"
    return _compacto(valor)


def formatar_percentual(valor: float | None) -> Text:
    """Formata a variação percentual com sinal e cor por direção."""
    if valor is None:
        return Text("—", style=ESTILO_NEUTRO)
    if valor > 0:
        return Text(f"+{formatar_numero(valor)}%", style=ESTILO_ALTA)
    if valor < 0:
        return Text(f"{formatar_numero(valor)}%", style=ESTILO_BAIXA)
    return Text(f"{formatar_numero(valor)}%", style=ESTILO_NEUTRO)


def formatar_data_hora(valor: datetime) -> str:
    """Formata data e hora no fuso local como `dd/mm/aaaa hh:mm`."""
    if valor.tzinfo is None:
        return valor.strftime("%d/%m/%Y %H:%M")
    return valor.astimezone().strftime("%d/%m/%Y %H:%M")


def _faixa_52s(cotacao: Cotacao) -> str:
    minima = cotacao.minima_52s
    maxima = cotacao.maxima_52s
    if minima is None or maxima is None:
        return "—"
    return f"{formatar_numero(minima)}-{formatar_numero(maxima)}"


def _tabela_base(titulo: str) -> Table:
    return Table(
        title=titulo,
        title_style="bold",
        title_justify="left",
        header_style=ESTILO_CABECALHO,
        border_style=ESTILO_BORDA,
        box=box.SIMPLE_HEAVY,
        row_styles=["", "dim"],
        padding=(0, 1),
    )


def tabela_cotacoes(coleta: Coleta, titulo: str | None = None) -> Table:
    """Tabela resumida de um snapshot (visão de mercado)."""
    tabela = _tabela_base(titulo or f"Cotações · {formatar_data_hora(coleta.coletado_em)}")
    tabela.add_column("Ticker", no_wrap=True, style="bold")
    tabela.add_column("Nome", no_wrap=True, overflow="ellipsis", max_width=30)
    tabela.add_column("Último", justify="right", no_wrap=True)
    tabela.add_column("Var. %", justify="right", no_wrap=True)
    tabela.add_column("Valor de mercado", justify="right", no_wrap=True)
    tabela.add_column("Volume", justify="right", no_wrap=True)
    for cotacao in coleta.cotacoes:
        tabela.add_row(
            cotacao.ticker or "—",
            cotacao.nome,
            formatar_moeda(cotacao.ultimo),
            formatar_percentual(cotacao.variacao_pct),
            formatar_moeda_compacta(cotacao.valor_mercado),
            formatar_numero_compacto(cotacao.volume),
        )
    tabela.caption = f"fonte: {coleta.fonte} · {coleta.total} ativo(s)"
    tabela.caption_justify = "left"
    return tabela


def tabela_detalhes(coleta: Coleta, titulo: str | None = None) -> Table:
    """Tabela detalhada de tickers (visão de `cotacao`)."""
    tabela = _tabela_base(titulo or f"Cotações detalhadas · {formatar_data_hora(coleta.coletado_em)}")
    tabela.add_column("Ticker", no_wrap=True, style="bold")
    tabela.add_column("Nome", no_wrap=True, overflow="ellipsis", max_width=18)
    tabela.add_column("Último", justify="right", no_wrap=True)
    tabela.add_column("Var. %", justify="right", no_wrap=True)
    tabela.add_column("Máx.", justify="right", no_wrap=True)
    tabela.add_column("Mín.", justify="right", no_wrap=True)
    tabela.add_column("Valor mercado", justify="right", no_wrap=True)
    tabela.add_column("P/L", justify="right", no_wrap=True)
    tabela.add_column("52 sem. (R$)", justify="right", no_wrap=True)
    for cotacao in coleta.cotacoes:
        pl = formatar_numero(cotacao.pl, 1) if cotacao.pl is not None else "—"
        tabela.add_row(
            cotacao.ticker or "—",
            cotacao.nome,
            formatar_moeda(cotacao.ultimo),
            formatar_percentual(cotacao.variacao_pct),
            formatar_moeda(cotacao.maxima),
            formatar_moeda(cotacao.minima),
            formatar_moeda_compacta(cotacao.valor_mercado),
            pl,
            _faixa_52s(cotacao),
        )
    tabela.caption = f"fonte: {coleta.fonte} · {formatar_data_hora(coleta.coletado_em)}"
    tabela.caption_justify = "left"
    return tabela


def tabela_historico(registros: list[RegistroHistorico], alvo: str | None = None) -> Table:
    """Tabela com registros históricos, do mais recente para o mais antigo."""
    escopo = alvo.strip() if alvo and alvo.strip() else "todos os ativos"
    tabela = _tabela_base(f"Histórico · {escopo}")
    tabela.add_column("Data", no_wrap=True)
    tabela.add_column("Fonte", no_wrap=True, style="dim")
    tabela.add_column("Ticker", no_wrap=True, style="bold")
    tabela.add_column("Nome", no_wrap=True, overflow="ellipsis", max_width=28)
    tabela.add_column("Último", justify="right", no_wrap=True)
    tabela.add_column("Var. %", justify="right", no_wrap=True)
    tabela.add_column("Valor de mercado", justify="right", no_wrap=True)
    for registro in registros:
        tabela.add_row(
            formatar_data_hora(registro.coletado_em),
            registro.fonte,
            registro.ticker or "—",
            registro.nome,
            formatar_moeda(registro.ultimo),
            formatar_percentual(registro.variacao_pct),
            formatar_moeda_compacta(registro.valor_mercado),
        )
    tabela.caption = f"{len(registros)} registro(s)"
    tabela.caption_justify = "left"
    return tabela


def painel_vazio(titulo: str, mensagem: str) -> Panel:
    """Painel amigável para estados vazios."""
    return Panel(
        Text(mensagem, style="dim"),
        title=titulo,
        title_align="left",
        border_style=ESTILO_BORDA,
        box=box.ROUNDED,
        padding=(1, 2),
    )


def _tabela_ranking(titulo: str, cotacoes: list[Cotacao]) -> Table:
    tabela = Table(
        title=titulo,
        title_style="bold",
        title_justify="left",
        header_style=ESTILO_CABECALHO,
        border_style=ESTILO_BORDA,
        box=box.SIMPLE,
        padding=(0, 1),
    )
    tabela.add_column("Ticker", no_wrap=True, style="bold")
    tabela.add_column("Nome", no_wrap=True, overflow="ellipsis", max_width=20)
    tabela.add_column("Var. %", justify="right", no_wrap=True)
    for cotacao in cotacoes:
        tabela.add_row(cotacao.ticker or "—", cotacao.nome, formatar_percentual(cotacao.variacao_pct))
    return tabela


def montar_resumo(
    coleta: Coleta,
    *,
    total_coletas: int,
    top: int = 5,
    caminho_banco: str | None = None,
) -> Group:
    """Monta o painel de resumo de uma coleta com altas, baixas e rankings."""
    com_variacao = [c for c in coleta.cotacoes if c.variacao_pct is not None]
    altas = [c for c in com_variacao if (c.variacao_pct or 0.0) > 0]
    baixas = [c for c in com_variacao if (c.variacao_pct or 0.0) < 0]
    estaveis = len(com_variacao) - len(altas) - len(baixas)
    sem_variacao = coleta.total - len(com_variacao)
    maiores_altas = sorted(altas, key=lambda c: c.variacao_pct or 0.0, reverse=True)[:top]
    maiores_baixas = sorted(baixas, key=lambda c: c.variacao_pct or 0.0)[:top]

    linhas = [
        Text.from_markup(
            f"[bold]Ativos:[/bold] {coleta.total}   "
            f"[green]Altas:[/green] {len(altas)}   "
            f"[red]Baixas:[/red] {len(baixas)}   "
            f"[dim]Estáveis: {estaveis} · Sem variação: {sem_variacao}[/dim]"
        ),
        Text.from_markup(
            f"[dim]Fonte: {coleta.fonte} · Coleta: {formatar_data_hora(coleta.coletado_em)} · "
            f"Coletas no histórico: {total_coletas}[/dim]"
        ),
    ]
    if caminho_banco:
        linhas.append(Text.from_markup(f"[dim]Banco: {caminho_banco}[/dim]"))

    painel = Panel(
        Group(*linhas),
        title="Resumo do mercado",
        title_align="left",
        border_style=ESTILO_BORDA,
        box=box.ROUNDED,
        padding=(1, 2),
    )

    coluna_altas: Table | Text = (
        _tabela_ranking("Maiores altas", maiores_altas)
        if maiores_altas
        else Text("Nenhuma alta nesta coleta.", style="dim")
    )
    coluna_baixas: Table | Text = (
        _tabela_ranking("Maiores baixas", maiores_baixas)
        if maiores_baixas
        else Text("Nenhuma baixa nesta coleta.", style="dim")
    )
    return Group(painel, Columns([coluna_altas, coluna_baixas], padding=(0, 2), expand=True))
