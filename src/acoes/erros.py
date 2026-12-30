"""Exceções do projeto, com mensagens prontas para o usuário."""

from __future__ import annotations


class ErroAcoes(Exception):
    """Erro base do `acoes`."""


class ErroFonte(ErroAcoes):
    """Falha ao consultar a fonte de dados."""


class ErroAutenticacao(ErroFonte):
    """A fonte exige token ou autenticação para a consulta."""


class ErroResposta(ErroFonte):
    """A fonte respondeu em um formato inesperado."""


class ErroArmazenamento(ErroAcoes):
    """Falha ao acessar ou gravar no banco de dados."""
