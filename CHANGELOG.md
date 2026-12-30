# Changelog

Todas as mudanças relevantes deste projeto são documentadas neste arquivo.

O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto adere ao
[Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [1.0.0] - 2026-12-30

### Adicionado

- Pacote Python instalável (`acoes`) com CLI em `typer` + `rich` e layout `src/`.
- Comandos `coletar`, `cotacao`, `historico` e `resumo`.
- Fonte de dados `brapi.dev` (padrão, online) com paginação, timeout, retentativas e mensagens de erro claras.
- Fonte `demo` offline para testar a CLI sem depender de rede.
- Histórico de coletas em SQLite com escrita transacional.
- Exportação para CSV e JSON com escrita atômica de arquivos.
- Apresentação no terminal com tabelas coloridas, resumo de altas/baixas e estados vazios amigáveis.
- Configuração por variáveis de ambiente: `ACOES_DB` e `BRAPI_TOKEN`.

### Alterado

- O script único `acoes.py` foi substituído por uma arquitetura em módulos (`fontes`, `armazenamento`,
  `exportacao`, `apresentacao`, `cli`).
- README reescrito, com instalação, uso, exemplos de saída, arquitetura e limitações.

### Adicionado — qualidade e infraestrutura

- Suíte de testes com `pytest`, `responses` e fixtures offline.
- `ruff` (formatação e lint), `mypy` em modo estrito e cobertura mínima de 85% no CI.
- GitHub Actions para CI (Python 3.11, 3.12 e 3.13), release automática em tags e Dependabot.
- Licença MIT, `CONTRIBUTING.md`, `Makefile`, `.editorconfig` e `.gitignore`.
