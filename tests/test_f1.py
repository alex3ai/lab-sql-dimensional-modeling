#!/usr/bin/env python3
"""DE-16 F1 — bateria de aceite (stdlib unittest, sem rede, sem fixtures externas).

Alvo padrao: data/processed/analytics.db. Baseline travado em
tests/fixtures/baseline.json (gerado por scripts/gerar_baseline.py apos
ingestao valida e commitado).
"""
import json
import os
import sqlite3
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))

import ingest as ING

DB = os.environ.get("DE16_DB", os.path.join(BASE, "data", "processed", "analytics.db"))
FIX_MINI = os.path.join(BASE, "tests", "fixtures", "mini.tsv")
BASELINE = os.path.join(BASE, "tests", "fixtures", "baseline.json")
SCHEMA = os.path.join(BASE, "models", "schema.sql")


def carrega(con):
    with open(BASELINE, encoding="utf-8") as fh:
        return json.load(fh)


class TestF1Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(DB):
            raise unittest.SkipTest("banco %s ausente; rode scripts/ingest.py" % DB)
        if not os.path.exists(BASELINE):
            raise unittest.SkipTest("baseline ausente; rode scripts/gerar_baseline.py")
        cls.base = carrega(None)
        cls.con = sqlite3.connect(DB)

    @classmethod
    def tearDownClass(cls):
        cls.con.close()

    def test_01_row_count_fact(self):
        n = self.con.execute("SELECT COUNT(*) FROM fato_titulo").fetchone()[0]
        self.assertEqual(n, self.base["fato_titulo"])

    def test_02_dim_counts(self):
        for tab in ("dim_titulo", "dim_ano", "dim_tipo", "dim_genero", "ponte_titulo_genero"):
            n = self.con.execute("SELECT COUNT(*) FROM %s" % tab).fetchone()[0]
            self.assertEqual(n, self.base[tab], tab)

    def test_03_pk_unicidade(self):
        for tab, pk in (("dim_titulo", "tconst"), ("fato_titulo", "tconst"),
                        ("dim_ano", "ano"), ("dim_tipo", "tipo"), ("dim_genero", "genero")):
            dup = self.con.execute(
                "SELECT COUNT(*) FROM (SELECT %s FROM %s GROUP BY %s HAVING COUNT(*) > 1)" % (pk, tab, pk)).fetchone()[0]
            self.assertEqual(dup, 0, tab)

    def test_04_not_null(self):
        for tab, col in (("fato_titulo", "tconst"), ("fato_titulo", "tipo"),
                         ("dim_titulo", "titulo_principal"), ("dim_titulo", "adulto"),
                         ("dim_ano", "ano"), ("dim_ano", "decada")):
            n = self.con.execute(
                "SELECT COUNT(*) FROM %s WHERE %s IS NULL" % (tab, col)).fetchone()[0]
            self.assertEqual(n, 0, "%s.%s" % (tab, col))

    def test_05_fk_integridade(self):
        orf1 = self.con.execute(
            "SELECT COUNT(*) FROM fato_titulo f LEFT JOIN dim_titulo d ON d.tconst = f.tconst "
            "WHERE d.tconst IS NULL").fetchone()[0]
        self.assertEqual(orf1, 0)
        orf2 = self.con.execute(
            "SELECT COUNT(*) FROM fato_titulo f LEFT JOIN dim_ano d ON d.ano = f.ano_lancamento "
            "WHERE f.ano_lancamento IS NOT NULL AND d.ano IS NULL").fetchone()[0]
        self.assertEqual(orf2, 0)
        orf3 = self.con.execute(
            "SELECT COUNT(*) FROM ponte_titulo_genero p LEFT JOIN dim_titulo d ON d.tconst = p.tconst "
            "WHERE d.tconst IS NULL").fetchone()[0]
        self.assertEqual(orf3, 0)

    def test_06_reconciliacao_baseline(self):
        top = self.con.execute(
            "SELECT d.decada, COUNT(*) n FROM fato_titulo f "
            "JOIN dim_ano d ON d.ano = f.ano_lancamento "
            "GROUP BY d.decada ORDER BY n DESC LIMIT 5").fetchall()
        self.assertEqual([list(r) for r in top], self.base["top_decadas"])
        media = self.con.execute(
            "SELECT AVG(duracao_min) FROM fato_titulo WHERE tipo = 'movie'").fetchone()[0]
        self.assertAlmostEqual(media or 0.0, self.base["media_movie"] or 0.0, places=6)
        sem_ano = self.con.execute(
            "SELECT COUNT(*) FROM fato_titulo WHERE ano_lancamento IS NULL").fetchone()[0]
        self.assertEqual(sem_ano, self.base["sem_ano"])


class TestF1Extras(unittest.TestCase):
    def test_07_schema_change_negativo(self):
        with tempfile.TemporaryDirectory() as td:
            ruim = os.path.join(td, "ruim.tsv")
            with open(ruim, "w", encoding="utf-8", newline="") as fh:
                fh.write("tconst\ttitleType\ntt9\tmovie\textra\n")
            db = os.path.join(td, "x.db")
            with self.assertRaises(ValueError):
                ING.carregar(ruim, db, SCHEMA)

    def test_08_determinismo(self):
        import ingest as I2
        with tempfile.TemporaryDirectory() as td:
            db1 = os.path.join(td, "a.db")
            db2 = os.path.join(td, "b.db")
            ING.carregar(FIX_MINI, db1, SCHEMA)
            I2.carregar(FIX_MINI, db2, SCHEMA)
            h1 = ING.hash_via_subprocesso(db1, os.path.join(BASE, "scripts"))
            h2 = ING.hash_via_subprocesso(db2, os.path.join(BASE, "scripts"))
            norm = lambda h: {k: (v[0], v[1]) for k, v in h.items()}
            self.assertEqual(norm(h1), norm(h2))

    def test_11_aspas_preservadas(self):
        with tempfile.TemporaryDirectory() as td:
            tsv = os.path.join(td, "q.tsv")
            with open(tsv, "w", encoding="utf-8", newline="") as fh:
                fh.write("tconst\ttitleType\tprimaryTitle\toriginalTitle\tisAdult\tstartYear\tendYear\truntimeMinutes\tgenres\n")
                fh.write('tt9000001\tmovie\tFilme "Entre Aspas"\tFilme "Entre Aspas"\t0\t2001\t\\N\t90\tDrama\n')
            db = os.path.join(td, "q.db")
            c = ING.carregar(tsv, db, SCHEMA)
            self.assertEqual(c["linhas_fonte"], 1)
            con = sqlite3.connect(db)
            try:
                r = con.execute("SELECT titulo_principal FROM dim_titulo WHERE tconst='tt9000001'").fetchone()
                self.assertEqual(r[0], 'Filme "Entre Aspas"')
            finally:
                con.close()

    def test_09_fixture_ponte(self):
        with tempfile.TemporaryDirectory() as td:
            db = os.path.join(td, "m.db")
            c = ING.carregar(FIX_MINI, db, SCHEMA)
            self.assertEqual(c["linhas_fonte"], 6)
            con = sqlite3.connect(db)
            try:
                qtd = dict(con.execute("SELECT tconst, qtd_generos FROM fato_titulo").fetchall())
                self.assertEqual(qtd, {"tt0000001": 2, "tt0000002": 1, "tt0000003": 0,
                                       "tt0000004": 2, "tt0000005": 1, "tt0000006": 1})
                self.assertEqual(con.execute("SELECT COUNT(*) FROM ponte_titulo_genero").fetchone()[0], 7)
            finally:
                con.close()

    def test_10_fixture_nulos(self):
        with tempfile.TemporaryDirectory() as td:
            db = os.path.join(td, "m.db")
            ING.carregar(FIX_MINI, db, SCHEMA)
            con = sqlite3.connect(db)
            try:
                r = con.execute("SELECT ano_lancamento, duracao_min FROM fato_titulo WHERE tconst='tt0000003'").fetchone()
                self.assertEqual(r, (None, None))
                n = con.execute("SELECT COUNT(*) FROM ponte_titulo_genero WHERE tconst='tt0000003'").fetchone()[0]
                self.assertEqual(n, 0)
            finally:
                con.close()


if __name__ == "__main__":
    unittest.main(verbosity=1)
