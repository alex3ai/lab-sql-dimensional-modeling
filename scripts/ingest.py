#!/usr/bin/env python3
"""DE-16 F1 — ingestao deterministica title.basics -> analytics.db (stdlib).

Garante: mesma entrada -> mesmo conteudo logico (hashes por tabela ordenada
pela PK, ver scripts/hash_db.py). Usa newline="" no csv e sys.executable
para o subprocesso de verificacao (hash).
"""
import csv
import gzip
import json
import os
import sqlite3
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_PADRAO = os.path.join(BASE, "data", "raw", "title.basics.tsv.gz")
DB_PADRAO = os.path.join(BASE, "data", "processed", "analytics.db")
SCHEMA_PADRAO = os.path.join(BASE, "models", "schema.sql")
LOTE = 50000


def nulo(v):
    return None if v == "\\N" else v


def parse_linha(campos):
    """Converte 1 linha TSV em tuplas prontas. Levanta ValueError se o
    schema da linha divergir (caso negativo p/ testes)."""
    if len(campos) != 9:
        raise ValueError("linha com %d colunas, esperado 9" % len(campos))
    (tconst, titleType, primaryTitle, originalTitle, isAdult,
     startYear, endYear, runtimeMinutes, genres) = campos
    if not tconst or not titleType:
        raise ValueError("tconst/titleType vazios")
    ano = nulo(startYear)
    ano = int(ano) if ano is not None else None
    dur = nulo(runtimeMinutes)
    dur = int(dur) if dur is not None else None
    adulto = 1 if isAdult == "1" else 0
    gens = []
    graw = nulo(genres)
    if graw:
        gens = [g.strip() for g in graw.split(",") if g.strip()]
    return {
        "tconst": tconst, "tipo": titleType,
        "principal": primaryTitle, "original": originalTitle,
        "adulto": adulto, "ano": ano, "duracao": dur,
        "generos": gens,
    }


def _abrir_texto(raw_path):
    if raw_path.lower().endswith(".gz"):
        return gzip.open(raw_path, "rt", encoding="utf-8", newline="")
    return open(raw_path, "r", encoding="utf-8", newline="")


def carregar(raw_path, db_path, schema_path):
    """Ingestao completa. Retorna dict de contagens. Idempotente."""
    if os.path.exists(db_path):
        os.remove(db_path)
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    with open(schema_path, "r", encoding="utf-8") as f:
        ddl = f.read()
    con = sqlite3.connect(db_path)
    try:
        con.execute("PRAGMA synchronous = OFF")
        con.execute("PRAGMA journal_mode = MEMORY")
        con.execute("PRAGMA temp_store = MEMORY")
        con.execute("BEGIN")
        con.executescript(ddl)
        anos, tipos, generos = set(), set(), set()
        with _abrir_texto(raw_path) as fh:
            rdr = csv.reader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)
            cab = next(rdr)
            if cab[0] != "tconst":
                raise ValueError("cabecalho inesperado: %r" % (cab[:2],))
            for campos in rdr:
                r = parse_linha(campos)
                if r["ano"] is not None:
                    anos.add(r["ano"])
                tipos.add(r["tipo"])
                for g in r["generos"]:
                    generos.add(g)
        for a in sorted(anos):
            con.execute("INSERT INTO dim_ano(ano,decada) VALUES (?,?)", (a, (a // 10) * 10))
        for t in sorted(tipos):
            con.execute("INSERT INTO dim_tipo(tipo,descricao) VALUES (?,?)", (t, t))
        for g in sorted(generos):
            con.execute("INSERT INTO dim_genero(genero) VALUES (?)", (g,))
        con.commit()
        buf_t, buf_f, buf_p = [], [], []
        total = 0

        def descarrega():
            if buf_t:
                con.executemany(
                    "INSERT INTO dim_titulo(tconst,titulo_principal,titulo_original,adulto) VALUES (?,?,?,?)", buf_t)
            if buf_f:
                con.executemany(
                    "INSERT INTO fato_titulo(tconst,ano_lancamento,tipo,duracao_min,qtd_generos) VALUES (?,?,?,?,?)", buf_f)
            if buf_p:
                con.executemany(
                    "INSERT OR IGNORE INTO ponte_titulo_genero(tconst,genero) VALUES (?,?)", buf_p)
            buf_t.clear(); buf_f.clear(); buf_p.clear()

        with _abrir_texto(raw_path) as fh:
            rdr = csv.reader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)
            cab = next(rdr)
            if cab[0] != "tconst":
                raise ValueError("cabecalho inesperado: %r" % (cab[:2],))
            for campos in rdr:
                r = parse_linha(campos)
                buf_t.append((r["tconst"], r["principal"], r["original"], r["adulto"]))
                for g in r["generos"]:
                    buf_p.append((r["tconst"], g))
                buf_f.append((r["tconst"], r["ano"], r["tipo"], r["duracao"], len(r["generos"])))
                total += 1
                if total % LOTE == 0:
                    descarrega()
        descarrega()
        con.commit()
    finally:
        con.close()
    return {"linhas_fonte": total}


def hash_via_subprocesso(db_path, script_dir):
    """Roda scripts/hash_db.py com o MESMO interpretador deste processo
    (sys.executable) e devolve {tabela: (linhas, sha256)}."""
    proc = subprocess.run(
        [sys.executable, os.path.join(script_dir, "hash_db.py"), db_path],
        capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError("hash_db falhou (exit %d): %s" % (
            proc.returncode, (proc.stderr or "")[:300]))
    saida = {}
    for linha in proc.stdout.splitlines():
        partes = linha.strip().split()
        if len(partes) == 3:
            saida[partes[0]] = (int(partes[1]), partes[2])
    if not saida:
        raise RuntimeError("hash_db sem saida valida")
    return saida


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="DE-16 F1 ingest")
    ap.add_argument("--raw", default=RAW_PADRAO)
    ap.add_argument("--db", default=DB_PADRAO)
    ap.add_argument("--schema", default=SCHEMA_PADRAO)
    args = ap.parse_args(argv)
    t0 = time.time()
    cont = carregar(args.raw, args.db, args.schema)
    dur = time.time() - t0
    meta = {"duracao_s": round(dur, 1), "linhas_fonte": cont["linhas_fonte"],
            "data": time.strftime("%Y-%m-%dT%H:%M:%S")}
    with open(os.path.join(os.path.dirname(os.path.abspath(args.db)), "ingest_meta.json"),
              "w", encoding="utf-8", newline="") as fh:
        json.dump(meta, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("duracao_s=%.1f" % dur)
    hashes = hash_via_subprocesso(args.db, os.path.join(BASE, "scripts"))
    print("linhas_fonte=%d" % cont["linhas_fonte"])
    for tab in sorted(hashes):
        print("tabela=%s linhas=%d sha256=%s" % (tab, hashes[tab][0], hashes[tab][1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
