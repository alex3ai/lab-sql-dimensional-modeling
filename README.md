# Modelagem dimensional do IMDb (DE-16)

Star schema sobre o snapshot público `title.basics` do IMDb, com 13.054.652 títulos, ingestão determinística byte-idêntica e bateria de 11 testes verdes. Status: **aceito em 2026-12-09** — ver tabela oficial no portfólio.

## Contexto e objetivo

Exercício de analytics engineering com dados reais: transformar o TSV gzipado do IMDb em um modelo estrela consultável em SQLite, com verificação automatizada e painel executivo offline. Escopo restrito a sandbox e estudo; sem produção, sem PII, sem inferência.

## Fonte de dados

| Item | Valor |
|---|---|
| URL | https://datasets.imdbws.com/title.basics.tsv.gz |
| SHA256 | `65ef6978a1e7c06679ed38a255d624c8fc79e5116b575714dd02feba62431b4f` |
| Linhas | 13.054.653 totais (1 cabeçalho + 13.054.652 registros) |
| Licença | IMDb: uso pessoal e não comercial; termos no site do IMDb Datasets |
| Coleta | 2026-12-09, download direto, sem espelho |

## Modelo dimensional

| Tabela | Papel | Chave |
|---|---|---|
| `fato_titulo` | Fato, uma linha por título | `tconst` |
| `dim_titulo` | Atributos do título | `tconst` |
| `dim_ano` | Ano e década de lançamento | `ano` |
| `dim_tipo` | Tipo (`movie`, `tvEpisode`, …) | `tipo` |
| `dim_genero` | Gênero | `genero` |
| `ponte_titulo_genero` | Ponte título–gênero (multivalorado) | (`tconst`, `genero`) |

Granularidade: uma linha por título (`tconst`). SCD Tipo 1 em todas as dimensões: a fonte é um snapshot sem histórico versionado, de modo que manter vigência seria fabricar dado; cada reexecução recria o snapshot de forma idêntica. Detalhes em `models/dicionario.md` e `models/linhagem.md`.

## Pipeline

`scripts/ingest.py` (stdlib): leitura streaming com `newline=""`, validação de schema por linha, 2 passes (dimensões antes da fato, chaves estrangeiras sempre ligadas), hash via `sys.executable` (`scripts/hash_db.py`), inserção em lotes e commit único. A reingestão do mesmo arquivo produz bytes idênticos (SHA256 igual, 2.975.223.808 bytes).

## Reprodução

```powershell
uv run --no-project --python 3.12 python scripts/ingest.py
uv run --no-project --python 3.12 python -m unittest tests.test_f1
uv run --no-project --python 3.12 python painel/gerar_painel.py
```

## Verificação

Bateria `tests/test_f1.py` (stdlib `unittest`, `tests/fixtures/baseline.json` travado):

| Teste | Propriedade provada |
|---|---|
| test_01_row_count_fact | Contagem da fato igual ao baseline |
| test_02_dim_counts | Contagens das 5 tabelas conferem |
| test_03_pk_unicidade | Chaves primárias únicas |
| test_04_not_null | Campos obrigatórios preenchidos |
| test_05_fk_integridade | Zero órfãos nas chaves estrangeiras |
| test_06_reconciliacao_baseline | Agregados conferem com o baseline |
| test_07_schema_change_negativo | Linha fora do schema é rejeitada |
| test_08_determinismo | Duas ingestões, mesmos hashes |
| test_09_fixture_ponte | Ponte e qtd_gêneros corretos |
| test_10_fixture_nulos | `\N` vira NULL; sem ponte sem gênero |
| test_11_aspas_preservadas | Aspas preservadas verbatim (`QUOTE_NONE`) |

## Resultados

| Métrica | Valor |
|---|---|
| Fato (`fato_titulo`) | 13.054.652 |
| `dim_titulo` | 13.054.652 |
| `dim_ano` | 153 |
| `dim_tipo` | 11 |
| `dim_genero` | 28 |
| Ponte título–gênero | 20.322.435 |
| Sem ano (`NULL`) | 1.491.790 |
| Bateria | 11/11 |
| Órfãos de FK | 0 |
| SHA256 dataset | `65ef6978…fb4f` |
| SHA256 banco | `47ff24f4…06ac` |
| Top décadas | 2010 (4.011.265) · 2020 (3.259.376) · 2000 (1.717.862) |
| Top tipos | tvEpisode (10.112.766) · short (1.174.508) · movie (763.174) |
| Top gêneros | Drama (3.616.110) · Comedy (2.502.798) · Talk-Show (1.612.629) |

## Painel executivo

| KPI | Valor |
|---|---|
| Fato (títulos) | 13.054.652 |
| Dimensões | título 13.054.652 · ano 153 · tipo 11 · gênero 28 |
| Ponte título–gênero | 20.322.435 |
| Bateria | 11/11 |
| Órfãos de FK | 0 |
| SHA dataset (curto) | `65ef6978…fb4f` |

![Títulos por década](painel/svg/decadas.svg)
![Títulos por tipo](painel/svg/tipos.svg)
![Qualidade por teste](painel/svg/qualidade.svg)

Relatório completo em [`painel/dashboard.html`](painel/dashboard.html) (arquivo único offline, sem rede). Regenerar a partir do banco: `uv run --no-project --python 3.12 python painel/gerar_painel.py`. Impressão via Ctrl+P.

## Linhagem

`IMDb title.basics` → `ingest.py` (determinística) → `analytics.db` → bateria (11 testes) → painel. Baseline e hashes permitem detectar mudança de fonte ou regressão de ingestão.

```mermaid
flowchart LR
    A[IMDb title basics] --> B[ingest py]
    B --> C[analytics db]
    C --> D[bateria 11 testes]
    D --> E[painel html]
```

## Estrutura

`docs/spec/modelagem.md` · `models/` (schema, dicionário, linhagem) · `scripts/` (ingest, hash, baseline) · `tests/` (bateria + fixtures + baseline travado) · `painel/` (gerador + saídas) · `data/` ignorado no git (raw + banco locais) · `SOURCES.md`, `resultado.json`, `progresso.log`.

## Limitações

Licença IMDb restrita a uso pessoal e não comercial. Snapshot estático: sem SCD-2, sem série histórica, sem cobertura universal. Análises valem para este recorte. Sem garantia de completude, certificação ou adequação a outros usos.

## Histórico

- F1 (2026-12-09): spec, modelo, ingestão determinística, bateria 11/11, baseline travado — `e16c5f9`.
- F2.1 (2026-12-09): painel executivo offline — `026ca42`.
- F2.2 (2026-12-09): README técnico — `00e2e9f`.
- F2 rebuild (2026-12-09): dashboard executivo e README reescrito — `a029026`.
- F2 SVG standalone (2026-12-10): exportação de SVG e tabela de KPIs — `8424a6b`.
- F2 SVG legível (2026-12-10): dimensões explícitas e tabela de qualidade — `515ff7f`.

## Licença

MIT — ver `LICENSE`.
