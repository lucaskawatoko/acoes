"""Persistência do histórico de coletas em SQLite."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from acoes.erros import ErroArmazenamento
from acoes.modelos import Coleta, Cotacao, RegistroHistorico

ESQUEMA = """
CREATE TABLE IF NOT EXISTS coletas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    coletado_em TEXT NOT NULL,
    fonte TEXT NOT NULL,
    comando TEXT NOT NULL,
    total INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS cotacoes (
    coleta_id INTEGER NOT NULL REFERENCES coletas (id) ON DELETE CASCADE,
    ordem INTEGER NOT NULL,
    ticker TEXT,
    nome TEXT NOT NULL,
    ultimo REAL,
    maxima REAL,
    minima REAL,
    abertura REAL,
    fechamento_anterior REAL,
    variacao_pct REAL,
    valor_mercado REAL,
    volume REAL,
    setor TEXT,
    tipo TEXT,
    moeda TEXT NOT NULL DEFAULT 'BRL',
    pl REAL,
    lpa REAL,
    maxima_52s REAL,
    minima_52s REAL,
    PRIMARY KEY (coleta_id, ordem)
);

CREATE INDEX IF NOT EXISTS idx_cotacoes_ticker ON cotacoes (ticker);
CREATE INDEX IF NOT EXISTS idx_cotacoes_nome ON cotacoes (nome);
"""

_SQL_INSERIR_COTACAO = """
INSERT INTO cotacoes (
    coleta_id, ordem, ticker, nome, ultimo, maxima, minima, abertura, fechamento_anterior,
    variacao_pct, valor_mercado, volume, setor, tipo, moeda, pl, lpa, maxima_52s, minima_52s
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


def _cotacao_de_linha(linha: sqlite3.Row) -> Cotacao:
    return Cotacao(
        ticker=linha["ticker"],
        nome=linha["nome"],
        ultimo=linha["ultimo"],
        maxima=linha["maxima"],
        minima=linha["minima"],
        abertura=linha["abertura"],
        fechamento_anterior=linha["fechamento_anterior"],
        variacao_pct=linha["variacao_pct"],
        valor_mercado=linha["valor_mercado"],
        volume=linha["volume"],
        setor=linha["setor"],
        tipo=linha["tipo"],
        moeda=linha["moeda"],
        pl=linha["pl"],
        lpa=linha["lpa"],
        maxima_52s=linha["maxima_52s"],
        minima_52s=linha["minima_52s"],
    )


def _registro_de_linha(linha: sqlite3.Row) -> RegistroHistorico:
    return RegistroHistorico(
        coletado_em=datetime.fromisoformat(linha["coletado_em"]),
        fonte=linha["fonte"],
        ticker=linha["ticker"],
        nome=linha["nome"],
        ultimo=linha["ultimo"],
        variacao_pct=linha["variacao_pct"],
        valor_mercado=linha["valor_mercado"],
        volume=linha["volume"],
    )


class BancoDados:
    """Banco SQLite que guarda coletas e suas cotações."""

    def __init__(self, caminho: Path | str) -> None:
        self.caminho = Path(caminho).expanduser()

    @contextmanager
    def _conectar(self) -> Iterator[sqlite3.Connection]:
        try:
            self.caminho.parent.mkdir(parents=True, exist_ok=True)
            conexao = sqlite3.connect(self.caminho)
        except (OSError, sqlite3.Error) as exc:
            raise ErroArmazenamento(f"Não foi possível abrir o banco {self.caminho}: {exc}") from exc
        conexao.row_factory = sqlite3.Row
        try:
            conexao.execute("PRAGMA foreign_keys = ON")
            conexao.executescript(ESQUEMA)
            yield conexao
            conexao.commit()
        except sqlite3.Error as exc:
            conexao.rollback()
            raise ErroArmazenamento(f"Erro ao acessar o banco {self.caminho}: {exc}") from exc
        finally:
            conexao.close()

    def salvar(self, coleta: Coleta) -> int:
        """Grava uma coleta e suas cotações em uma única transação."""
        with self._conectar() as conexao:
            cursor = conexao.execute(
                "INSERT INTO coletas (coletado_em, fonte, comando, total) VALUES (?, ?, ?, ?)",
                (coleta.coletado_em.isoformat(), coleta.fonte, coleta.comando, coleta.total),
            )
            coleta_id = cursor.lastrowid
            if coleta_id is None:
                raise ErroArmazenamento("Não foi possível obter o identificador da coleta inserida.")
            conexao.executemany(
                _SQL_INSERIR_COTACAO,
                [
                    (
                        coleta_id,
                        ordem,
                        cotacao.ticker,
                        cotacao.nome,
                        cotacao.ultimo,
                        cotacao.maxima,
                        cotacao.minima,
                        cotacao.abertura,
                        cotacao.fechamento_anterior,
                        cotacao.variacao_pct,
                        cotacao.valor_mercado,
                        cotacao.volume,
                        cotacao.setor,
                        cotacao.tipo,
                        cotacao.moeda,
                        cotacao.pl,
                        cotacao.lpa,
                        cotacao.maxima_52s,
                        cotacao.minima_52s,
                    )
                    for ordem, cotacao in enumerate(coleta.cotacoes)
                ],
            )
            return coleta_id

    def total_coletas(self) -> int:
        """Quantidade de coletas registradas."""
        with self._conectar() as conexao:
            linha = conexao.execute("SELECT COUNT(*) FROM coletas").fetchone()
            return int(linha[0]) if linha is not None else 0

    def ultima(self) -> Coleta | None:
        """Retorna a coleta mais recente, ou None quando o histórico está vazio."""
        with self._conectar() as conexao:
            linha_coleta = conexao.execute(
                "SELECT id, coletado_em, fonte, comando FROM coletas ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if linha_coleta is None:
                return None
            linhas = conexao.execute(
                "SELECT * FROM cotacoes WHERE coleta_id = ? ORDER BY ordem",
                (linha_coleta["id"],),
            ).fetchall()
            return Coleta(
                coletado_em=datetime.fromisoformat(linha_coleta["coletado_em"]),
                fonte=linha_coleta["fonte"],
                comando=linha_coleta["comando"],
                cotacoes=[_cotacao_de_linha(linha) for linha in linhas],
            )

    def historico(self, alvo: str | None = None, limite: int = 20) -> list[RegistroHistorico]:
        """Lista registros históricos, do mais recente para o mais antigo.

        `alvo` pode ser um ticker exato (sem diferenciar maiúsculas) ou parte do nome.
        """
        filtro = alvo.strip() if alvo else None
        with self._conectar() as conexao:
            linhas = conexao.execute(
                """
                SELECT
                    co.coletado_em AS coletado_em,
                    co.fonte AS fonte,
                    c.ticker AS ticker,
                    c.nome AS nome,
                    c.ultimo AS ultimo,
                    c.variacao_pct AS variacao_pct,
                    c.valor_mercado AS valor_mercado,
                    c.volume AS volume
                FROM cotacoes AS c
                JOIN coletas AS co ON co.id = c.coleta_id
                WHERE (? IS NULL OR UPPER(c.ticker) = UPPER(?) OR LOWER(c.nome) LIKE '%' || LOWER(?) || '%')
                ORDER BY co.coletado_em DESC, co.id DESC, c.ordem ASC
                LIMIT ?
                """,
                (filtro, filtro, filtro, max(1, limite)),
            ).fetchall()
            return [_registro_de_linha(linha) for linha in linhas]
