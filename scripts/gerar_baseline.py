#!/usr/bin/env python3
"""DE-16 F1 — gera tests/fixtures/baseline.json a partir do banco real.
Rodar UMA vez apos ingestao valida; o arquivo e commitado como baseline
travado. A bateria compara o banco contra ele (detecta drift de fonte).
"""
import json
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "processed", "analytics.db")
SAIDA = os.path.join(BASE, "tests", "fixtures", "baseline.json")


def um(con, sql, args=()):
    return con.execute(sql, args).fetchone()[0]


def main():
    con = sqlite3.connect(DB)
    try:
        base = {
            "fato_titulo": um(con, "SELECT COUNT(*) FROM fato_titulo"),
            "dim_titulo": um(con, "SELECT COUNT(*) FROM dim_titulo"),
            "dim_ano": um(con, "SELECT COUNT(*) FROM dim_ano"),
            "dim_tipo": um(con, "SELECT COUNT(*) FROM dim_tipo"),
            "dim_genero": um(con, "SELECT COUNT(*) FROM dim_genero"),
            "ponte_titulo_genero": um(con, "SELECT COUNT(*) FROM ponte_titulo_genero"),
        }
        top = con.execute(
            "SELECT d.decada, COUNT(*) n FROM fato_titulo f "
            "JOIN dim_ano d ON d.ano = f.ano_lancamento "
            "GROUP BY d.decada ORDER BY n DESC LIMIT 5").fetchall()
        base["top_decadas"] = [[d, n] for d, n in top]
        base["media_movie"] = con.execute(
            "SELECT AVG(duracao_min) FROM fato_titulo WHERE tipo = 'movie'").fetchone()[0]
        base["sem_ano"] = um(con, "SELECT COUNT(*) FROM fato_titulo WHERE ano_lancamento IS NULL")
    finally:
        con.close()
    with open(SAIDA, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(base, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("baseline gravado: %s" % SAIDA)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
