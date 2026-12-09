# Linhagem — title.basics.tsv.gz → analytics.db

```
title.basics.tsv.gz (IMDb, raw, imutável)
  │  scripts/ingest.py (stdlib: gzip + csv + sqlite3)
  ├─ TSV ─> parse (newline="", split genres por ",", \N → NULL)
  ├─ dim_ano            ← startYear distintos (≠ \N) + década derivada
  ├─ dim_tipo           ← titleType distintos
  ├─ dim_genero         ← itens de genres distintos
  ├─ dim_titulo         ← tconst + títulos + flag adulto
  ├─ fato_titulo        ← 1 linha/tconst (ano FK anulável, tipo FK, duração, qtd_generos)
  └─ ponte_titulo_genero← pares (tconst, genero)
```

## Consultas de referência (conferem com `tests/fixtures/baseline.json`)

```sql
-- R1: total de títulos na fato
SELECT COUNT(*) FROM fato_titulo;
-- R2: top 5 décadas por quantidade (ignora ano NULL)
SELECT d.decada, COUNT(*) AS n
FROM fato_titulo f JOIN dim_ano d ON d.ano = f.ano_lancamento
GROUP BY d.decada ORDER BY n DESC LIMIT 5;
-- R3: duração média por tipo (top 10 por volume)
SELECT f.tipo, COUNT(*) AS n, AVG(f.duracao_min) AS duracao_media
FROM fato_titulo f GROUP BY f.tipo ORDER BY n DESC LIMIT 10;
-- R4: integridade FK (deve retornar 0 linhas)
SELECT COUNT(*) FROM fato_titulo f
LEFT JOIN dim_titulo d ON d.tconst = f.tconst WHERE d.tconst IS NULL;
```

Determinismo: reingestão gera o mesmo conteúdo lógico (hashes por tabela
ordenada pela PK, ver `scripts/hash_db.py`); o arquivo `.db` não é comparado
byte a byte (páginas SQLite podem variar).
