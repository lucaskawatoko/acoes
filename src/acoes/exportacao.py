"""Exportação de coletas e históricos para CSV e JSON."""

from __future__ import annotations

import csv
import io
import json
import os
import tempfile
from collections.abc import Sequence
from pathlib import Path

from acoes.modelos import Coleta, RegistroHistorico

COLUNAS_COTACAO = (
    "coletado_em",
    "fonte",
    "ticker",
    "nome",
    "ultimo",
    "maxima",
    "minima",
    "abertura",
    "fechamento_anterior",
    "variacao_pct",
    "valor_mercado",
    "volume",
    "setor",
    "tipo",
    "moeda",
    "pl",
    "lpa",
    "maxima_52s",
    "minima_52s",
)

COLUNAS_HISTORICO = (
    "coletado_em",
    "fonte",
    "ticker",
    "nome",
    "ultimo",
    "variacao_pct",
    "valor_mercado",
    "volume",
)


def _linha_csv(dados: dict[str, object], colunas: Sequence[str]) -> dict[str, object]:
    return {coluna: ("" if dados.get(coluna) is None else dados.get(coluna)) for coluna in colunas}


def formatar_csv(coleta: Coleta) -> str:
    """Serializa uma coleta como CSV (cabeçalho + uma linha por ativo)."""
    buffer = io.StringIO()
    escritor = csv.DictWriter(buffer, fieldnames=list(COLUNAS_COTACAO), lineterminator="\n")
    escritor.writeheader()
    base: dict[str, object] = {"coletado_em": coleta.coletado_em.isoformat(), "fonte": coleta.fonte}
    for cotacao in coleta.cotacoes:
        dados = base | cotacao.model_dump()
        escritor.writerow(_linha_csv(dados, COLUNAS_COTACAO))
    return buffer.getvalue()


def formatar_json(coleta: Coleta) -> str:
    """Serializa uma coleta como JSON indentado."""
    return json.dumps(coleta.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"


def formatar_historico_csv(registros: Sequence[RegistroHistorico]) -> str:
    """Serializa registros históricos como CSV."""
    buffer = io.StringIO()
    escritor = csv.DictWriter(buffer, fieldnames=list(COLUNAS_HISTORICO), lineterminator="\n")
    escritor.writeheader()
    for registro in registros:
        dados: dict[str, object] = registro.model_dump()
        escritor.writerow(_linha_csv(dados, COLUNAS_HISTORICO))
    return buffer.getvalue()


def formatar_historico_json(registros: Sequence[RegistroHistorico]) -> str:
    """Serializa registros históricos como JSON indentado."""
    dados: list[dict[str, object]] = [registro.model_dump(mode="json") for registro in registros]
    return json.dumps(dados, ensure_ascii=False, indent=2) + "\n"


def escrever_atomico(destino: Path, conteudo: str) -> None:
    """Grava o conteúdo em `destino` de forma atômica.

    Escreve em um arquivo temporário no mesmo diretório e só então o renomeia
    por cima do destino, evitando arquivos pela metade em caso de falha.
    """
    destino = destino.expanduser()
    destino.parent.mkdir(parents=True, exist_ok=True)
    descritor, temporario = tempfile.mkstemp(prefix=f".{destino.name}.", suffix=".tmp", dir=destino.parent)
    try:
        with os.fdopen(descritor, "w", encoding="utf-8", newline="") as arquivo:
            arquivo.write(conteudo)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, destino)
    except BaseException:
        Path(temporario).unlink(missing_ok=True)
        raise
