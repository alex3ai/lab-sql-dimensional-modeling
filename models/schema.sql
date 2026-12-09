-- DE-16 F1 — schema dimensional (SQLite). Idempotente: DROP + CREATE.
-- Ordem de criação respeita dependências (dims antes da fato/ponte).

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS ponte_titulo_genero;
DROP TABLE IF EXISTS fato_titulo;
DROP TABLE IF EXISTS dim_titulo;
DROP TABLE IF EXISTS dim_ano;
DROP TABLE IF EXISTS dim_tipo;
DROP TABLE IF EXISTS dim_genero;

CREATE TABLE dim_ano (
    ano     INTEGER PRIMARY KEY,   -- ex.: 1994; NULL nunca ocorre aqui
    decada  INTEGER NOT NULL       -- ex.: 1990
);

CREATE TABLE dim_tipo (
    tipo      TEXT PRIMARY KEY,     -- ex.: 'movie', 'short', 'tvSeries'
    descricao TEXT NOT NULL         -- rótulo legível = próprio tipo em F1
);

CREATE TABLE dim_genero (
    genero TEXT PRIMARY KEY
);

CREATE TABLE dim_titulo (
    tconst          TEXT PRIMARY KEY,  -- ex.: 'tt0000001'
    titulo_principal TEXT NOT NULL,
    titulo_original  TEXT NOT NULL,
    adulto           INTEGER NOT NULL CHECK (adulto IN (0, 1))
);

CREATE TABLE fato_titulo (
    tconst          TEXT PRIMARY KEY REFERENCES dim_titulo(tconst),
    ano_lancamento  INTEGER REFERENCES dim_ano(ano),   -- anulável (\N)
    tipo            TEXT NOT NULL REFERENCES dim_tipo(tipo),
    duracao_min     INTEGER,                            -- anulável (\N)
    qtd_generos     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE ponte_titulo_genero (
    tconst TEXT NOT NULL REFERENCES dim_titulo(tconst),
    genero TEXT NOT NULL REFERENCES dim_genero(genero),
    PRIMARY KEY (tconst, genero)
);
