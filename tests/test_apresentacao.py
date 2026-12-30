from __future__ import annotations

import io
from datetime import UTC, datetime

from rich.console import Console

from acoes.apresentacao import (
    formatar_data_hora,
    formatar_moeda,
    formatar_moeda_compacta,
    formatar_numero,
    formatar_numero_compacto,
    formatar_percentual,
    montar_resumo,
    painel_vazio,
    tabela_cotacoes,
    tabela_detalhes,
    tabela_historico,
)
from acoes.fontes.demo import DemoFonte
from acoes.modelos import Coleta, Cotacao, RegistroHistorico


def _render(renderable: object) -> str:
    arquivo = io.StringIO()
    console = Console(file=arquivo, width=220, force_terminal=False, color_system=None)
    console.print(renderable)
    return arquivo.getvalue()


def test_formatar_numero_e_moeda() -> None:
    assert formatar_numero(1234.5) == "1.234,50"
    assert formatar_numero(1234.5, casas=1) == "1.234,5"
    assert formatar_numero(0.0, casas=0) == "0"
    assert formatar_moeda(42.11) == "R$ 42,11"
    assert formatar_moeda(None) == "—"


def test_formatar_valores_compactos() -> None:
    assert formatar_moeda_compacta(570_743_927_379) == "R$ 570,7 bi"
    assert formatar_moeda_compacta(1_200_000_000_000) == "R$ 1,2 tri"
    assert formatar_moeda_compacta(2_500_000) == "R$ 2,5 mi"
    assert formatar_moeda_compacta(1_500) == "R$ 1,5 mil"
    assert formatar_moeda_compacta(999) == "R$ 999"
    assert formatar_moeda_compacta(None) == "—"
    assert formatar_numero_compacto(4_123_456) == "4,1 mi"
    assert formatar_numero_compacto(None) == "—"


def test_formatar_percentual_com_sinal_e_estilo() -> None:
    alta = formatar_percentual(1.15)
    assert alta.plain == "+1,15%"
    assert alta.style == "bold green"

    baixa = formatar_percentual(-0.84)
    assert baixa.plain == "-0,84%"
    assert baixa.style == "bold red"

    estavel = formatar_percentual(0.0)
    assert estavel.plain == "0,00%"
    assert estavel.style == "dim"

    ausente = formatar_percentual(None)
    assert ausente.plain == "—"
    assert ausente.style == "dim"


def test_formatar_data_hora_ingenuo_e_com_fuso() -> None:
    assert formatar_data_hora(datetime(2026, 12, 30, 14, 5)) == "30/12/2026 14:05"

    com_fuso = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
    assert formatar_data_hora(com_fuso) == com_fuso.astimezone().strftime("%d/%m/%Y %H:%M")


def test_tabela_cotacoes_renderiza_dados_do_snapshot(coleta_demo: Coleta) -> None:
    texto = _render(tabela_cotacoes(coleta_demo))

    assert "Cotações ·" in texto
    assert "PETR4" in texto
    assert "Petrobras PN" in texto
    assert "R$ 42,11" in texto
    assert "+1,15%" in texto
    assert "R$ 570,7 bi" in texto
    assert "fonte: demo · 5 ativo(s)" in texto


def test_tabela_detalhes_mostra_maximas_minimas_pl_e_52_semanas(coleta_demo: Coleta) -> None:
    texto = _render(tabela_detalhes(coleta_demo))

    assert "Cotações detalhadas ·" in texto
    assert "52 sem. (R$)" in texto
    assert "Valor mercado" in texto
    assert "Máx." in texto
    assert "Mín." in texto
    assert "R$ 42,38" in texto
    assert "R$ 41,76" in texto
    assert "6,4" in texto
    assert "35,10-47,20" in texto


def test_tabela_detalhes_usa_traco_para_campos_ausentes() -> None:
    coleta = Coleta(
        fonte="demo",
        cotacoes=[
            Cotacao(ticker="SEM1", nome="Sem dados"),
            Cotacao(ticker="SEM2", nome="Só máxima 52s", maxima_52s=50.0),
        ],
    )

    texto = _render(tabela_detalhes(coleta))

    assert "SEM1" in texto
    assert "SEM2" in texto
    assert "—" in texto
    assert "50,00" not in texto


def test_tabela_historico_renderiza_registros() -> None:
    registros = [
        RegistroHistorico(
            coletado_em=datetime(2026, 12, 30, 12, 0, tzinfo=UTC),
            fonte="demo",
            ticker="PETR4",
            nome="Petrobras PN",
            ultimo=42.11,
            variacao_pct=1.15,
            valor_mercado=570_743_927_379.0,
        )
    ]

    texto = _render(tabela_historico(registros, alvo="PETR4"))
    assert "Histórico · PETR4" in texto
    assert "PETR4" in texto
    assert "R$ 42,11" in texto
    assert "1 registro(s)" in texto

    sem_alvo = _render(tabela_historico(registros))
    assert "Histórico · todos os ativos" in sem_alvo


def test_painel_vazio_mostra_titulo_e_mensagem() -> None:
    texto = _render(painel_vazio("Histórico vazio", "Nada por aqui."))

    assert "Histórico vazio" in texto
    assert "Nada por aqui." in texto


def test_montar_resumo_conta_altas_baixas_e_rankeia() -> None:
    coleta = DemoFonte().coletar(limite=12)

    texto = _render(montar_resumo(coleta, total_coletas=2, top=1, caminho_banco="/tmp/acoes.db"))

    assert "Resumo do mercado" in texto
    assert "Ativos: 12" in texto
    assert "Altas: 6" in texto
    assert "Baixas: 5" in texto
    assert "Estáveis: 1" in texto
    assert "Coletas no histórico: 2" in texto
    assert "Banco: /tmp/acoes.db" in texto
    assert "Maiores altas" in texto
    assert "BBAS3" in texto
    assert "Maiores baixas" in texto
    assert "MGLU3" in texto
    assert "WEGE3" not in texto


def test_montar_resumo_sem_altas_e_sem_baixas() -> None:
    coleta = Coleta(
        fonte="demo",
        cotacoes=[Cotacao(ticker="PARADO3", nome="Parado ON", variacao_pct=0.0)],
    )

    texto = _render(montar_resumo(coleta, total_coletas=0))

    assert "Altas: 0" in texto
    assert "Baixas: 0" in texto
    assert "Estáveis: 1" in texto
    assert "Nenhuma alta nesta coleta." in texto
    assert "Nenhuma baixa nesta coleta." in texto
    assert "Banco:" not in texto
