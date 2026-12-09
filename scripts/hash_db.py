#!/usr/bin/env python3
"""DE-16 F1 — hashes de conteudo por tabela (ordem deterministica pela PK).

Uso: python scripts/hash_db.py <analytics.db>
Saida: uma linha por tabela: "<tabela> <linhas> <sha256>".
Nao compara bytes do arquivo .db (paginas SQLite podem variar); compara o
conteudo logico ordenado, que e byte-identico entre reingestoes.
"""
import hashlib
import sqlite3
import sys

TABELAS = [
    ("dim_ano", "ano"),
    ("dim_tipo", "tipo"),
    ("dim_genero", "genero"),
    ("dim_titulo", "tconst"),
    ("fato_titulo", "tconst"),
    ("ponte_titulo_genero", "tconst, genero"),
]


def hash_tabela(con, tabela, ordem):
    cur = con.execute("SELECT * FROM %s ORDER BY %s" % (tabela, ordem))
    h = hashlib.sha256()
    n = 0
    for row in cur:
        h.update(("|".join("" if v is None else str(v) for v in row)).encode("utf-8"))
        h.update(b"\n")
        n += 1
    return n, h.hexdigest()


def main(argv):
    if len(argv) != 2:
        print("uso: hash_db.py <analytics.db>", file=sys.stderr)
        return 2
    con = sqlite3.connect(argv[1])
    try:
        for tabela, ordem in TABELAS:
            n, hh = hash_tabela(con, tabela, ordem)
            print("%s %d %s" % (tabela, n, hh))
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
