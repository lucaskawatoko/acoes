# Ações

[![CI](https://github.com/lucaskawatoko/acoes/actions/workflows/ci.yml/badge.svg)](https://github.com/lucaskawatoko/acoes/actions/workflows/ci.yml)
[![Release](https://github.com/lucaskawatoko/acoes/actions/workflows/release.yml/badge.svg)](https://github.com/lucaskawatoko/acoes/actions/workflows/release.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green.svg)](LICENSE)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-261230.svg)](https://docs.astral.sh/ruff/)
[![Typed: mypy](https://img.shields.io/badge/typed-mypy-blue.svg)](https://mypy-lang.org/)

Monitor de cotações da B3 em linha de comando: coleta dados da [brapi.dev](https://brapi.dev), guarda um
histórico local em SQLite, mostra tabelas coloridas no terminal e exporta tudo para CSV ou JSON.

## Funcionalidades

- **CLI completa** com `coletar`, `cotacao`, `historico` e `resumo`.
- **Fonte online** `brapi` com paginação, timeout, retentativas com backoff, `Retry-After` e mensagens de erro
  amigáveis (incluindo orientação quando é preciso token).
- **Fonte offline** `demo` para testar sem internet.
- **Histórico em SQLite** com escrita transacional e filtro por ticker ou nome.
- **Exportação CSV e JSON** com escrita atômica (nunca deixa arquivo pela metade).
- **Saída no terminal** com tabelas, cores por variação, resumo de altas/baixas e rankings.
- **Qualidade**: `ruff`, `mypy --strict`, `pytest` com cobertura mínima de 85% e CI em Python 3.11, 3.12 e 3.13.
- **Release automática** no GitHub a cada tag `v*`, com `sdist` e `wheel` anexados.

## Instalação

Requer **Python 3.11 ou superior**.

Com [pipx](https://pipx.pypa.io/) (recomendado para uso como ferramenta):

```bash
git clone https://github.com/lucaskawatoko/acoes.git
cd acoes
pipx install .
```

Com [uv](https://docs.astral.sh/uv/):

```bash
uv tool install git+https://github.com/lucaskawatoko/acoes.git
```

Ou em um ambiente virtual:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
```

Para desenvolvimento, instale também as dependências de teste e lint:

```bash
python -m pip install -e ".[dev]"
```

## Uso rápido

```bash
acoes coletar --limite 8 --nao-salvar
```

```
Coletando cotações via brapi…
Cotações · 29/12/2026 22:46

  Ticker   Nome                               Último    Var. %   Valor de mercado     Volume
 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  GRUB11   FII GRUB                          R$ 0,97     0,00%                  —   341,9 mi
  RAIL3    RUMO S.A.                        R$ 15,81    +1,28%         R$ 29,0 bi    97,3 mi
  MGLU3    MAGAZINE LUIZA S.A.               R$ 8,08   -19,76%          R$ 7,8 bi    69,3 mi
  RAIZ44   RAIZEN S.A.                       R$ 0,21   +13,93%                  —    48,6 mi
  PETR4    PETROLEO BRASILEIRO S.A. PETR…   R$ 42,11    +1,15%        R$ 570,7 bi    48,4 mi
  RAIZ55   RAIZEN S.A.                       R$ 0,11    -6,97%                  —    36,5 mi
  VAMO3    VAMOS LOCAÇÃO DE CAMINHÕES. M…    R$ 2,75    -3,17%          R$ 3,4 bi    31,6 mi
  BBAS3    BCO BRASIL S.A.                  R$ 14,92    +2,54%         R$ 83,2 bi    30,7 mi

fonte: brapi · 8 ativo(s)
```

Quer testar sem internet? Use a fonte `demo` (12 ativos de exemplo):

```bash
acoes coletar --fonte demo --limite 6 --banco /tmp/exemplo_acoes.db
```

```
Coletando cotações via demo…
Coleta #1 salva em /tmp/exemplo_acoes.db
Cotações · 29/12/2026 22:46

  Ticker   Nome                   Último   Var. %   Valor de mercado     Volume
 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  PETR4    Petrobras PN         R$ 42,11   +1,15%        R$ 570,7 bi     4,1 bi
  VALE3    Vale ON              R$ 61,20   -0,84%        R$ 262,1 bi     3,0 bi
  ITUB4    Itaú Unibanco PN     R$ 36,40   +0,41%        R$ 354,8 bi     1,9 bi
  BBAS3    Banco do Brasil ON   R$ 27,85   +2,09%        R$ 163,4 bi     1,2 bi
  ABEV3    Ambev S.A. ON        R$ 13,10    0,00%        R$ 208,9 bi     3,5 bi
  WEGE3    WEG ON               R$ 52,30   -1,38%        R$ 219,6 bi   987,7 mi

fonte: demo · 6 ativo(s)
```

## Comandos

### `acoes coletar`

Coleta a lista de ativos do mercado, mostra a tabela, grava no histórico e, opcionalmente, exporta para arquivo.

```bash
acoes coletar                              # 50 primeiros ativos da brapi
acoes coletar --limite 0                   # todos os ativos (~2.500)
acoes coletar --tipo stock                 # filtra por tipo: stock, fund ou bdr
acoes coletar --limite 20 --saida dados.csv
acoes coletar --formato json               # imprime JSON no stdout (bom para pipes)
acoes coletar --nao-salvar                 # não grava no histórico
acoes coletar --silencioso --saida dados/mercado.json
```

Opções principais:

| Opção | Descrição |
| --- | --- |
| `-f, --fonte [brapi\|demo]` | Fonte dos dados (padrão: `brapi`). |
| `-n, --limite N` | Máximo de ativos; `0` busca todos (padrão: `50`). |
| `-t, --tipo [todos\|stock\|fund\|bdr]` | Filtra por tipo de ativo. |
| `-o, --saida ARQUIVO` | Exporta para `.csv` ou `.json` (formato pela extensão). |
| `--formato [tabela\|csv\|json]` | Formato da saída no terminal (padrão: `tabela`). |
| `-b, --banco ARQUIVO` | Caminho do banco SQLite. |
| `--nao-salvar` | Não grava a coleta no histórico. |
| `-q, --silencioso` | Não imprime nada no stdout. |
| `--timeout S` / `--tentativas N` | Tempo máximo por requisição e tentativas em erros transitórios. |

### `acoes cotacao TICKER...`

Consulta os detalhes de tickers específicos (inclui máxima, mínima, P/L e faixa de 52 semanas):

```bash
acoes cotacao PETR4 VALE3 --nao-salvar
```

```
Cotações detalhadas · 29/12/2026 22:47

  Ticker   Nome                   Último   Var. %       Máx.       Mín.   Valor mercado     P/L   52 sem. (R$)
 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  PETR4    Petroleo Brasilei…   R$ 42,11   +1,15%   R$ 42,38   R$ 41,76     R$ 570,7 bi     3,9    29,53-59,79
  VALE3    Vale S.A.            R$ 54,84   -0,69%   R$ 55,26   R$ 54,71     R$ 220,1 bi   107,6    54,19-91,62

fonte: brapi · 29/12/2026 22:47
```

Sem token, a brapi libera apenas a consulta detalhada de alguns tickers de teste (`PETR4`, `MGLU3`, `VALE3`,
`ITUB4`). Com `BRAPI_TOKEN`, qualquer ticker funciona.

### `acoes historico [TICKER_OU_NOME]`

Mostra as coletas já gravadas no banco local, do mais recente para o mais antigo:

```bash
acoes historico                     # últimos 20 registros
acoes historico PETR4 --limite 50   # filtra por ticker ou parte do nome
acoes historico --formato json      # exporta o histórico no stdout
acoes historico --saida historico.csv
```

### `acoes resumo`

Resume a última coleta: total de ativos, altas, baixas, estáveis e os maiores altas/baixas.

```bash
acoes resumo --banco /tmp/exemplo_acoes.db --top 3
```

```
╭─ Resumo do mercado ─────────────────────────────────────────────────────────────────┐
│                                                                                     │
│  Ativos: 6   Altas: 3   Baixas: 2   Estáveis: 1 · Sem variação: 0                   │
│  Fonte: demo · Coleta: 29/12/2026 22:46 · Coletas no histórico: 1                   │
│  Banco: /tmp/exemplo_acoes.db                                                       │
│                                                                                     │
╰─────────────────────────────────────────────────────────────────────────────────────╯
Maiores altas                                                 Maiores baixas

  Ticker   Nome                 Var. %                          Ticker   Nome      Var. %
 ──────────────────────────────────────                        ───────────────────────────
  BBAS3    Banco do Brasil ON   +2,09%                          WEGE3    WEG ON    -1,38%
  PETR4    Petrobras PN         +1,15%                          VALE3    Vale ON   -0,84%
  ITUB4    Itaú Unibanco PN     +0,41%
```

## Exportação CSV e JSON

O formato do arquivo é definido pela extensão (`--saida dados.csv` ou `--saida dados.json`). A escrita é
atômica: o conteúdo vai para um arquivo temporário e só então substitui o destino.

- **CSV**: uma linha por ativo, com colunas
  `coletado_em, fonte, ticker, nome, ultimo, maxima, minima, abertura, fechamento_anterior, variacao_pct, valor_mercado, volume, setor, tipo, moeda, pl, lpa, maxima_52s, minima_52s`.
- **JSON**: objeto com `coletado_em`, `fonte`, `comando` e a lista `cotacoes`.

```bash
acoes coletar --limite 100 --saida dados/mercado.csv
acoes coletar --limite 100 --saida dados/mercado.json --silencioso
acoes coletar --formato csv --nao-salvar | head -5   # CSV direto no stdout
```

## Banco de dados e variáveis de ambiente

O histórico fica em SQLite (por padrão em `~/.local/share/acoes/acoes.db`) com duas tabelas: `coletas` e
`cotacoes`. O caminho pode ser alterado por `--banco` ou pela variável `ACOES_DB`.

| Variável | Descrição |
| --- | --- |
| `ACOES_DB` | Caminho do banco SQLite (sobrepõe o padrão XDG). |
| `BRAPI_TOKEN` | Token opcional da brapi.dev para consultas por ticker e limites maiores. Crie uma chave gratuita em <https://brapi.dev/dashboard>. |

## Fontes de dados

- **`brapi` (padrão, online)** — API pública da brapi.dev. Lista de mercado por `GET /api/quote/list`
  (paginada) e detalhes por `GET /api/quote/{tickers}`. Funciona sem token para a listagem e para alguns
  tickers de teste; o token amplia os limites.
- **`demo` (offline)** — 12 ativos de exemplo embutidos no pacote, sem nenhuma chamada de rede.

> **Por que não fazemos mais scraping do Investing.com?** O script original dependia de uma tabela específica
> (`cross_rate_markets_stocks_1`) que deixou de existir na página atual, além de o site bloquear requisições
> automatizadas (HTTP 403) e ter termos de uso próprios. A API da brapi é mais estável, estruturada e
> documentada.

## Arquitetura

```
src/acoes/
├── __init__.py          # versão do pacote
├── __main__.py          # python -m acoes
├── config.py            # caminhos padrão e variáveis de ambiente
├── erros.py             # exceções com mensagens para o usuário
├── modelos.py           # modelos Pydantic (Cotacao, Coleta, RegistroHistorico)
├── fontes/
│   ├── base.py          # Protocol Fonte
│   ├── brapi.py         # fonte online (paginação, retry, autenticação)
│   └── demo.py          # fonte offline de demonstração
├── armazenamento.py     # BancoDados (SQLite): salvar, última, histórico
├── exportacao.py        # CSV/JSON e escrita atômica
├── apresentacao.py      # tabelas e painéis Rich + formatação pt-BR
└── cli.py               # comandos Typer
```

O fluxo é sempre o mesmo: a **fonte** devolve uma `Coleta` (lista de `Cotacao`); o restante do código
consome apenas esse modelo — armazenamento, exportação e apresentação não conhecem detalhes da API.

## Desenvolvimento

```bash
make install     # python -m pip install -e ".[dev]"
make format      # ruff format + ruff check --fix
make lint        # ruff format --check + ruff check
make typecheck   # mypy src
make coverage    # pytest com relatório e mínimo de 85%
make check       # lint + typecheck + coverage
make build       # python -m build (sdist + wheel)
```

Os testes não acessam a rede: a fonte `brapi` é mockada com `responses` e os cenários de CLI usam a fonte
`demo` e bancos temporários.

## Qualidade e CI

O workflow [CI](.github/workflows/ci.yml) roda em cada push e pull request:

- `ruff format --check` e `ruff check`;
- `mypy src` (modo estrito);
- `pytest` com cobertura mínima de 85% em Python 3.11, 3.12 e 3.13;
- build da distribuição (`sdist` + `wheel`) com `twine check`.

Tags `v*` disparam o workflow [Release](.github/workflows/release.yml), que cria uma release no GitHub com
os artefatos. Dependabot mantém dependências Python e actions atualizadas.

## Aviso

Este projeto tem fins educacionais e informativos. Os dados vêm de terceiros (brapi.dev ou fonte `demo`
fictícia) e podem conter atrasos ou imprecisões; nada aqui é recomendação de investimento. Ao usar a brapi,
respeite os termos de uso e os limites da sua chave.

## Licença

[MIT](LICENSE) © Lucas Kawatoko
