# lab-sql-dimensional-modeling

Star schema sobre snapshot público IMDb `title.basics` (13.054.652 títulos), com ingestão determinística byte-idêntica e bateria de 11 testes verdes. Status: **aceito em 2026-12-09** — ver tabela oficial no portfólio.

## Visão geral

Pipeline reproduzível de analytics engineering: ingestão de TSV gzipado para SQLite dimensional, verificação por bateria `unittest` e painel executivo offline gerado por código. Sandbox e estudo; sem produção, sem PII, sem inferência.

## Fonte de dados

| Item | Valor |
|---|---|
| URL | https://datasets.imdbws.com/title.basics.tsv.gz |
| SHA256 | `65ef6978a1e7c06679ed38a255d624c8fc79e5116b575714dd02feba62431b4f` |
| Linhas | 13.054.653 totais (1 cabeçalho + 13.054.652 registros) |
| Licença | IMDb: uso pessoal e não comercial; termos no site do IMDb Datasets |
| Coleta | 2026-12-09, download direto, sem espelho |

## Modelo dimensional

O grão do fato é 1 linha por título (`tconst`). Dimensões: `dim_titulo`, `dim_ano`, `dim_tipo`, `dim_genero`; ponte `ponte_titulo_genero` para gêneros multivalorados. SCD Tipo 1 em todas as dimensões: a fonte é um snapshot sem histórico versionado, de modo que vigência seria dado fabricado; reexecução recria o snapshot de forma idêntica. Detalhes em `models/dicionario.md` e `models/linhagem.md`.

## Pipeline de ingestão

`scripts/ingest.py` (stdlib): leitura streaming com `newline=""`, validação de schema por linha, 2 passes (dimensões antes da fato, FKs sempre ligadas), `sys.executable` no subprocesso de hash (`scripts/hash_db.py`), inserção em lotes e commit único. Reingestão do mesmo arquivo produz bytes idênticos (SHA256 igual, 2.975.223.808 bytes).

## Verificação

Bateria `tests/test_f1.py` (stdlib `unittest`, `tests/fixtures/baseline.json` travado):

| Teste | Propriedade provada |
|---|---|
| test_01_row_count_fact | Contagem da fato igual ao baseline |
| test_02_dim_counts | Contagens das 5 tabelas conferem |
| test_03_pk_unicidade | Chaves primárias únicas |
| test_04_not_null | Campos obrigatórios preenchidos |
| test_05_fk_integridade | Zero órfãos nas FKs |
| test_06_reconciliacao_baseline | Agregados conferem com baseline |
| test_07_schema_change_negativo | Linha fora do schema é rejeitada |
| test_08_determinismo | Duas ingestões, mesmos hashes |
| test_09_fixture_ponte | Ponte e qtd_generos corretos |
| test_10_fixture_nulos | `\N` vira NULL; sem ponte sem gênero |
| test_11_aspas_preservadas | Aspas preservadas verbatim (`QUOTE_NONE`) |

## Resultados

Fato: 13.054.652 linhas; dims: titulo 13.054.652, ano 153, tipo 11, genero 28; ponte 20.322.435; sem ano: 1.491.790. Dataset SHA256 `65ef6978…fb4f`; banco SHA256 `47ff24f4…06ac`. Top décadas: 2010 (4.011.265), 2020 (3.259.376), 2000 (1.717.862).

## Painel executivo

| KPI | Valor |
|---|---|
| Fato (títulos) | 13.054.652 |
| Dimensões | titulo 13.054.652 · ano 153 · tipo 11 · genero 28 |
| Ponte título–gênero | 20.322.435 |
| Bateria | 11/11 |
| Órfãos de FK | 0 |
| SHA dataset (curto) | `65ef6978…fb4f` |

![Top décadas](painel/svg/decadas.svg)
![Top tipos](painel/svg/tipos.svg)
![Matriz de qualidade](painel/svg/qualidade.svg)

Gerar (regenera métricas, HTML e os 3 SVG a partir do banco): `uv run --no-project python painel/gerar_painel.py`. Abrir o relatório completo em [`painel/dashboard.html`](painel/dashboard.html) (arquivo único offline, sem rede); impressão via Ctrl+P.

## Linhagem e proveniência

`IMDb title.basics` → `ingest.py` (determinística) → `analytics.db` → bateria (11 testes) → painel. Baseline e hashes permitem detectar drift de fonte ou regressão de ingestão.

```mermaid
flowchart LR
    A[IMDb title basics] --> B[ingest py]
    B --> C[analytics db]
    C --> D[bateria 11 testes]
    D --> E[painel html]
```

## Estrutura do repositório

`docs/spec/modelagem.md` · `models/` (schema, dicionário, linhagem) · `scripts/` (ingest, hash, baseline) · `tests/` (bateria + fixtures + baseline travado) · `painel/` (gerador + saídas) · `data/` ignorado no git (raw + banco locais) · `SOURCES.md`, `resultado.json`, `progresso.log`.

## Reprodução

```powershell
uv run --no-project python scripts/ingest.py
uv run --no-project python -m unittest tests.test_f1
uv run --no-project python painel/gerar_painel.py
```

## Limitações conhecidas

Licença IMDb restrita a uso pessoal e não comercial. Snapshot estático: sem SCD-2, sem série histórica, sem cobertura universal. Análises valem para este recorte. Nenhuma garantia de completude, certificação ou adequação a outros usos.

## Histórico

- F1 (2026-12-09): spec, modelo, ingestão determinística, bateria 11/11, baseline travado — commit `e16c5f9`.
- F2 (2026-12-09): painel executivo offline + README técnico — commits seguintes.

## Licença

MIT — ver `LICENSE`.
