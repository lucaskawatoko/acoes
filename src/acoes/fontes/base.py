"""Contrato comum às fontes de dados."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from acoes.modelos import Coleta


@runtime_checkable
class Fonte(Protocol):
    """Interface que toda fonte de cotações precisa implementar."""

    nome: str

    def coletar(self, *, limite: int = 50, tipo: str | None = None) -> Coleta:
        """Coleta a lista de ativos negociados, opcionalmente filtrada por tipo."""
        ...

    def cotacoes(self, tickers: list[str]) -> Coleta:
        """Coleta os detalhes de tickers específicos."""
        ...
