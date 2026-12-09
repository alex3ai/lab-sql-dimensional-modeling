# lab-sql-dimensional-modeling — DE-16 F1/F2

![status](https://img.shields.io/badge/status-aceito-brightgreen) ![offline](https://img.shields.io/badge/offline-sim-blue) ![licenca](https://img.shields.io/badge/licenca-MIT-green)

## 1. Charter e status
DE-16 — SQL, modelagem dimensional e analytics engineering. F1 fundação + F2 painel executivo offline e README. Status: **aceito em 2026-12-09** — ver tabela oficial no portfólio. Teto FinOps: US$ 0,50. Dono: operador.

## 2. O que é
Pipeline reproduzível de analytics engineering sobre snapshot real do IMDb (`title.basics`, 13,05M títulos): ingestão determinística para SQLite estrela, bateria de 11 testes e painel executivo 100% offline.

## 3. Para quem
Estudantes e times que precisam de referência mínima e auditável de modelagem dimensional: grão, SCD, chaves, pontes N:N, testes de dados e determinismo.

## 4. Arquitetura
```mermaid
flowchart LR
    A[IMDb title basics tsv gz] --> B[ingest py stdlib]
    B --> C[(analytics.db sqlite)]
    C --> D[bateria unittest 11 testes]
    D --> E[painel html offline]
```

## 5. Fontes
| Fonte | Detalhe |
|---|---|
| URL | https://datasets.imdbws.com/title.basics.tsv.gz |
| SHA256 | `65ef6978a1e7c06679ed38a255d624c8fc79e5116b575714dd02feba62431b4f` |
| Linhas | 13.054.653 totais, 13.054.652 de dados |
| Licença | IMDb: uso pessoal e não comercial; ver termos no site do IMDb Datasets |
| Coleta | 2026-12-09, download direto, sem espelho |

## 6. Modelo
Fato `fato_titulo` com grão 1 linha por `tconst`; dims `dim_titulo`, `dim_ano`, `dim_tipo`, `dim_genero`; ponte `ponte_titulo_genero` para gêneros multivalorados. SCD Tipo 1 — snapshot sem histórico, sem vigência inventada. Detalhes em `models/dicionario.md` e `models/linhagem.md`.

## 7. Fluxo de ingestão
`scripts/ingest.py`: baixa nada — lê `data/raw/*.tsv.gz`, 2 passes (dims primeiro, depois fato/ponte com FKs ligadas), `newline=""`, `sys.executable` no subprocesso de hash, `PRAGMA journal_mode=MEMORY`, 1 commit final. Reingestão do mesmo arquivo gera bytes idênticos (SHA256 igual, 2.975.223.808 bytes).

## 8. Bateria
`tests/test_f1.py`, stdlib `unittest`, sem rede:

| Teste | O que prova |
|---|---|
| test_01_row_count_fact | fato tem as 13.054.652 linhas do baseline |
| test_02_dim_counts | contagens das 5 dims/ponte conferem |
| test_03_pk_unicidade | PKs únicas em fato e dims |
| test_04_not_null | chaves e campos obrigatórios preenchidos |
| test_05_fk_integridade | zero órfãos fato→dims e ponte→dims |
| test_06_reconciliacao_baseline | top décadas, média e sem-ano conferem |
| test_07_schema_change_negativo | linha fora do schema é rejeitada |
| test_08_determinismo | 2 builds → mesmos hashes |
| test_09_fixture_ponte | ponte e qtd_generos na fixture |
| test_10_fixture_nulos | `\N` vira NULL; sem ponte sem gênero |
| test_11_aspas_preservadas | aspas em títulos preservadas verbatim |

## 9. Resultados com hashes
- Fato: 13.054.652 linhas; dims: titulo 13.054.652, ano 153, tipo 11, genero 28; ponte 20.322.435; sem ano: 1.491.790.
- Dataset SHA256: `65ef6978a1e7c06679ed38a255d624c8fc79e5116b575714dd02feba62431b4f`; banco SHA256: `47ff24f4db59cfca3d16ceacb620ce0c1224763d01c5caee639a94806ac84df7`.
- Top décadas: 2010 com 4.011.265; 2020 com 3.259.376; 2000 com 1.717.862.

## 10. Painel
`painel/dashboard.html`: arquivo único offline (KPIs + 3 SVG + linhagem + auditoria). Gerar: `uv run --no-project python painel/gerar_painel.py`. Abrir: duplo clique no HTML (sem servidor, sem rede). Impressão via Ctrl+P (`@media print`).

## 11. Estrutura do repo
`docs/spec/modelagem.md` · `models/` SQL+dicionário+linhagem · `scripts/` ingest/hash/baseline · `tests/` bateria+fixtures · `painel/` gerador+saídas · `data/` ignorado no git (raw+db locais) · `SOURCES.md` · `resultado.json`/`progresso.log`.

## 12. Reprodução em 1 comando
```powershell
uv run --no-project python scripts/ingest.py ; uv run --no-project python -m unittest tests.test_f1 ; uv run --no-project python painel/gerar_painel.py
```

## 13. Limites e não-garantias
Sandbox e estudo; sem PII; sem produção, sem deploy e sem decisão automática a partir dos números. Amostra pública pode conter vieses de catálogo; top-N e médias valem para este snapshot. Nada aqui é certificação, cobertura universal ou prova de proficiência.

## 14. Histórico
- F1 (2026-12-09): spec, modelo, ingestão determinística, bateria 11/11, baseline travado — commit `e16c5f9`.
- F2 (2026-12-09): painel executivo offline + README — commit seguinte.

## 15. Licença
MIT — ver `LICENSE`.
