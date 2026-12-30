"""Modelos de dados do domínio."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Cotacao(BaseModel):
    """Uma cotação de um ativo da B3."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    ticker: str | None = None
    nome: str = Field(min_length=1)
    ultimo: float | None = None
    maxima: float | None = None
    minima: float | None = None
    abertura: float | None = None
    fechamento_anterior: float | None = None
    variacao_pct: float | None = None
    valor_mercado: float | None = None
    volume: float | None = None
    setor: str | None = None
    tipo: str | None = None
    moeda: str = "BRL"
    pl: float | None = None
    lpa: float | None = None
    maxima_52s: float | None = None
    minima_52s: float | None = None

    @field_validator("ticker")
    @classmethod
    def normalizar_ticker(cls, valor: str | None) -> str | None:
        """Padroniza o ticker em maiúsculas, sem espaços nas pontas."""
        return valor.upper() if valor else None


class Coleta(BaseModel):
    """Snapshot de cotações obtido de uma fonte em um instante."""

    model_config = ConfigDict(extra="ignore")

    coletado_em: datetime = Field(default_factory=lambda: datetime.now(UTC))
    fonte: str
    comando: str = "mercado"
    cotacoes: list[Cotacao] = Field(default_factory=list)

    @property
    def total(self) -> int:
        """Quantidade de cotações no snapshot."""
        return len(self.cotacoes)


class RegistroHistorico(BaseModel):
    """Uma linha do histórico (uma cotação dentro de uma coleta)."""

    model_config = ConfigDict(extra="ignore")

    coletado_em: datetime
    fonte: str
    ticker: str | None = None
    nome: str
    ultimo: float | None = None
    variacao_pct: float | None = None
    valor_mercado: float | None = None
    volume: float | None = None
