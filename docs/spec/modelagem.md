# DE-16 — Modelagem dimensional (F1): IMDb title.basics

## 1. Fonte e escopo
Corpus real: `title.basics.tsv.gz` (IMDb Datasets, vide `SOURCES.md`).
Escopo F1: **somente leitura + modelagem em SQLite local**; sem PII (dados
públicos de obras, sem pessoas identificáveis além de títulos públicos);
sandbox/cópia; sem produção, sem custo além do teto do charter.

## 2. Grão e granularidade
- **Grão da fato:** 1 linha por título (`tconst`). Sem duplicatas na fonte
  para a mesma `tconst` (verificado em teste de unicidade).
- **Grão das dims:** `dim_titulo` 1:1 com a fato (atributos descritivos);
  `dim_ano` 1 linha por ano de lançamento distinto; `dim_tipo` 1 linha por
  `titleType` distinto; `dim_genero` 1 linha por gênero distinto +
  `ponte_titulo_genero` (N:N, pois `genres` é multivalorado na fonte).

## 3. Chaves
- Chave natural e primária: `tconst` (ex.: `tt0000001`), estável na fonte.
- Chaves substitutas: **não criadas em F1** — `tconst` já é densa e estável;
  `ano` (inteiro) e `tipo`/`genero` (texto curto) são chaves naturais legíveis.
- FKs: `fato_titulo.tconst → dim_titulo.tconst`,
  `fato_titulo.ano_lancamento → dim_ano.ano` (anulável),
  `fato_titulo.tipo → dim_tipo.tipo`,
  `ponte_titulo_genero.tconst → dim_titulo.tconst`.

## 4. SCD (Slowly Changing Dimensions)
- **Decisão F1: SCD Tipo 1 (sobrescrever)** em todas as dims. Motivo: a fonte
  é um snapshot sem histórico de versões por linha; não há `valid_from/to`
  confiável para SCD-2, e inventar vigência seria fabricar dado.
- Reexecução do pipeline recria o snapshot de forma idêntica (determinismo
  testado); mudanças na fonte aparecem como diff entre snapshots, nunca como
  histórico inventado.

## 5. Nulos e limpeza (`\N` da fonte vira NULL)
- `startYear = \N` → `ano_lancamento = NULL` (FK anulável; filme sem ano
  conhecido continua na fato, fora das quebras por década).
- `runtimeMinutes = \N` → `duracao_min = NULL` (métricas usam `AVG`/`SUM`
  que ignoram NULL; contagens não dependem de duração).
- `genres = \N` → sem linhas na ponte (título sem gênero classificado).
- `endYear` ignorado em F1 (séries com fim não são o foco do briefing).

## 6. Decisões registradas (não óbvias)
1. **Sem SCD-2**: sem histórico na fonte; Tipo 1 + recriação idempotente.
2. **Sem surrogate keys**: chaves naturais já estáveis e legíveis.
3. **Ponte de gêneros** em vez de coluna multivalorada: permite contagem
   correta por gênero sem dupla contagem na fato.
4. **`isAdult` como flag 0/1** na dimensão (não filtrado): transparência do
   corpus; filtros ficam nas consultas, documentados.
5. **Baseline travado** (`tests/fixtures/baseline.json`): contagens e
   agregados de referência congelados após a 1ª ingestão válida; qualquer
   divergência futura reprova a bateria (detecta drift de fonte/licença).
