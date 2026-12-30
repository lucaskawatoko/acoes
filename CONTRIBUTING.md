# Contribuindo

Obrigado pelo interesse em contribuir com o `acoes`!

## Preparando o ambiente

Requer Python 3.11 ou superior.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

## Verificações antes de abrir um PR

```bash
make check   # ruff format --check, ruff check, mypy e pytest com cobertura
```

Ou diretamente:

```bash
ruff format --check .
ruff check .
mypy src
pytest --cov=acoes --cov-report=term-missing --cov-fail-under=85
```

## Estilo

- Código, identificadores e mensagens em português; documentação em português.
- Tipagem estática em todo o código de `src/` (`mypy --strict`).
- Formatação e lint com `ruff` (linha máxima de 120 caracteres).
- Testes novos para toda correção de bug ou funcionalidade, sem depender da rede real.

## Commits e Pull Requests

- Use [Conventional Commits](https://www.conventionalcommits.org/pt-br/) (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).
- Mantenha cada PR focado em uma mudança.
- Descreva o problema, a solução e como validou.
- Atualize o `CHANGELOG.md` quando a mudança for relevante para usuários.
