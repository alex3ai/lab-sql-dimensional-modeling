# Dicionário de dados — F1

## dim_ano
| Campo | Tipo | Nulo? | Origem | Regra |
|---|---|---|---|---|
| ano | INTEGER PK | não | `startYear` (≠ `\N`) | ano de lançamento |
| decada | INTEGER | não | derivado: `(ano // 10) * 10` | ex.: 1994 → 1990 |

## dim_tipo
| Campo | Tipo | Nulo? | Origem | Regra |
|---|---|---|---|---|
| tipo | TEXT PK | não | `titleType` | ex.: movie, short, tvSeries |
| descricao | TEXT | não | = tipo em F1 | rótulo legível |

## dim_genero
| Campo | Tipo | Nulo? | Origem | Regra |
|---|---|---|---|---|
| genero | TEXT PK | não | item de `genres` (split por `,`) | `Documentary`, `Drama`, ... |

## dim_titulo
| Campo | Tipo | Nulo? | Origem | Regra |
|---|---|---|---|---|
| tconst | TEXT PK | não | `tconst` | chave natural estável |
| titulo_principal | TEXT | não | `primaryTitle` | |
| titulo_original | TEXT | não | `originalTitle` | |
| adulto | INTEGER 0/1 | não | `isAdult` | flag, sem filtro no load |

## fato_titulo (grão: 1 linha por tconst)
| Campo | Tipo | Nulo? | Origem | Regra |
|---|---|---|---|---|
| tconst | TEXT PK/FK | não | `tconst` | FK → dim_titulo |
| ano_lancamento | INTEGER FK | SIM | `startYear` | `\N` → NULL |
| tipo | TEXT FK | não | `titleType` | FK → dim_tipo |
| duracao_min | INTEGER | SIM | `runtimeMinutes` | `\N` → NULL |
| qtd_generos | INTEGER | não | contagem de `genres` | 0 quando `\N` |

## ponte_titulo_genero
| tconst | TEXT FK | não | `tconst` | parte da PK composta |
| genero | TEXT FK | não | item de `genres` | parte da PK composta |
