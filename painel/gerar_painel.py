#!/usr/bin/env python3
"""DE-16 F2 — painel executivo offline (stdlib only, sem rede).

Le: data/processed/analytics.db, tests/fixtures/baseline.json,
resultado.json, data/processed/ingest_meta.json.
Escreve: painel/metricas.json, painel/resumo.md, painel/dashboard.html
(arquivo unico, SVG inline, sem CDN/fontes externas).
Nao imprime linhas de dados; so totais e hashes.
"""
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "processed", "analytics.db")
META_ING = os.path.join(BASE, "data", "processed", "ingest_meta.json")
BASELINE = os.path.join(BASE, "tests", "fixtures", "baseline.json")
RESULTADO = os.path.join(BASE, "resultado.json")
PAINEL = os.path.join(BASE, "painel")
RAW = os.path.join(BASE, "data", "raw", "title.basics.tsv.gz")


def sha_arquivo(caminho,rotulo):
    h = hashlib.sha256()
    with open(caminho, "rb") as fh:
        while True:
            b = fh.read(8 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def barras_horizontais(titulo, pares, unidade=""):
    larg = 560
    alt_linha = 30
    h = 40 + len(pares) * alt_linha + 10
    mx = max(v for _, v in pares) or 1
    s = ['<svg viewBox="0 0 640 %d" role="img" aria-label="%s">' % (h, titulo)]
    s.append('<text x="10" y="22" font-size="15" font-weight="bold">%s</text>' % titulo)
    y = 40
    for rot, val in pares:
        w = max(2, int(val / mx * (larg - 180)))
        s.append('<text x="10" y="%d" font-size="12">%s</text>' % (y + 4, rot))
        s.append('<rect x="170" y="%d" width="%d" height="16" fill="#1f6feb"/>' % (y - 8, w))
        s.append('<text x="%d" y="%d" font-size="12">%s%s</text>' % (180 + w, y + 4, f"{val:,}".replace(",", "."), unidade))
        y += alt_linha
    s.append("</svg>")
    return "\n".join(s)


def matriz_testes(resultados):
    n = len(resultados)
    cols = 6
    cw, chh, gap = 96, 44, 8
    h = 40 + ((n + cols - 1) // cols) * (chh + gap)
    s = ['<svg viewBox="0 0 640 %d" role="img" aria-label="Matriz de qualidade por teste">' % h]
    s.append('<text x="10" y="22" font-size="15" font-weight="bold">Matriz de qualidade por teste (verde=passou)</text>')
    for i, (nome, ok) in enumerate(resultados):
        x = 10 + (i % cols) * (cw + gap)
        y = 36 + (i // cols) * (chh + gap)
        cor = "#1a7f37" if ok else "#cf222e"
        s.append('<rect x="%d" y="%d" width="%d" height="%d" rx="6" fill="%s"/>' % (x, y, cw, chh, cor))
        s.append('<text x="%d" y="%d" font-size="11" fill="white" text-anchor="middle">%s</text>' % (x + cw // 2, y + 18, nome))
        s.append('<text x="%d" y="%d" font-size="11" font-weight="bold" fill="white" text-anchor="middle">%s</text>' % (x + cw // 2, y + 34, "OK" if ok else "FALHOU"))
    s.append("</svg>")
    return "\n".join(s)


def main():
    t0 = time.time()
    os.makedirs(PAINEL, exist_ok=True)
    con = sqlite3.connect(DB)
    try:
        q1 = lambda q, a=(): con.execute(q, a).fetchone()[0]
        fato = q1("SELECT COUNT(*) FROM fato_titulo")
        dims = {t: q1("SELECT COUNT(*) FROM %s" % t) for t in
                ("dim_titulo", "dim_ano", "dim_tipo", "dim_genero", "ponte_titulo_genero")}
        top_dec = con.execute("SELECT d.decada, COUNT(*) n FROM fato_titulo f JOIN dim_ano d ON d.ano=f.ano_lancamento GROUP BY d.decada ORDER BY n DESC LIMIT 5").fetchall()
        top_tip = con.execute("SELECT tipo, COUNT(*) n FROM fato_titulo GROUP BY tipo ORDER BY n DESC LIMIT 8").fetchall()
        top_gen = con.execute("SELECT g.genero, COUNT(*) n FROM ponte_titulo_genero p JOIN dim_genero g ON g.genero=p.genero GROUP BY g.genero ORDER BY n DESC LIMIT 8").fetchall()
        sem_ano = q1("SELECT COUNT(*) FROM fato_titulo WHERE ano_lancamento IS NULL")
        orf = (q1("SELECT COUNT(*) FROM fato_titulo f LEFT JOIN dim_titulo d ON d.tconst=f.tconst WHERE d.tconst IS NULL")
               + q1("SELECT COUNT(*) FROM fato_titulo f LEFT JOIN dim_ano d ON d.ano=f.ano_lancamento WHERE f.ano_lancamento IS NOT NULL AND d.ano IS NULL"))
    finally:
        con.close()
    with open(BASELINE, encoding="utf-8") as fh:
        base = json.load(fh)
    ok_base = (fato == base["fato_titulo"]
               and all(dims[k] == base[k] for k in dims)
               and [[d, n] for d, n in top_dec] == base["top_decadas"])
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "tests.test_f1", "-v"],
        capture_output=True, text=True, cwd=BASE)
    saidas = (proc.stdout + "\n" + proc.stderr).splitlines()
    resultados = []
    for ln in saidas:
        ln = ln.strip()
        if ln.startswith("test_") and (" ... ok" in ln or " ... FAIL" in ln or " ... ERROR" in ln):
            nome = ln.split(" ")[0]
            resultados.append((nome, ln.endswith("ok")))
    n_ok = sum(1 for _, v in resultados if v)
    n_tot = len(resultados)
    sha_ds = sha_arquivo(RAW, "dataset")
    with open(os.path.join(BASE, "data", "processed", "analytics.db"), "rb") as fh:
        pass
    sha_db = sha_arquivo(os.path.join(BASE, "data", "processed", "analytics.db"), "banco")
    try:
        with open(META_ING, encoding="utf-8") as fh:
            meta_ing = json.load(fh)
    except (OSError, ValueError):
        meta_ing = {}
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                                text=True, cwd=BASE).stdout.strip() or "n/d"
    except OSError:
        commit = "n/d"
    metricas = {
        "linhas_fato": fato,
        "linhas_dim_titulo": dims["dim_titulo"],
        "linhas_dim_ano": dims["dim_ano"],
        "linhas_dim_tipo": dims["dim_tipo"],
        "linhas_dim_genero": dims["dim_genero"],
        "linhas_ponte": dims["ponte_titulo_genero"],
        "sem_ano": sem_ano,
        "orfaos_fk": orf,
        "testes_verdes": n_ok,
        "testes_total": n_tot,
        "sha256_dataset": sha_ds,
        "sha256_banco": sha_db,
        "tempo_ingestao_s": meta_ing.get("duracao_s"),
        "top_decadas": [[d, n] for d, n in top_dec],
        "top_tipos": [[t, n] for t, n in top_tip],
        "top_generos": [[g, n] for g, n in top_gen],
    }
    with open(os.path.join(PAINEL, "metricas.json"), "w", encoding="utf-8", newline="") as fh:
        json.dump(metricas, fh, indent=2, sort_keys=True)
        fh.write("\n")
    linhas = [
        "# Painel executivo — DE-16 F1",
        "",
        "- Fato: **%s** titulos; dims: titulo %s | ano %s | tipo %s | genero %s; ponte %s." % (
            f"{fato:,}".replace(",", "."), f"{dims['dim_titulo']:,}".replace(",", "."),
            dims["dim_ano"], dims["dim_tipo"], dims["dim_genero"],
            f"{dims['ponte_titulo_genero']:,}".replace(",", ".")),
        "- Bateria: **%d/%d** verdes; baseline confere: %s; orfaos FK: %d." % (
            n_ok, n_tot, "sim" if ok_base else "NAO", orf),
        "- Dataset SHA256: `%s`; banco SHA256: `%s`." % (sha_ds, sha_db),
        "- Top decadas: " + ", ".join("%s (%s)" % (d, f"{n:,}".replace(",", ".")) for d, n in top_dec) + ".",
        "- Sem ano: %s titulos (NULL esperado, documentado)." % f"{sem_ano:,}".replace(",", "."),
        "- Gerado em UTC por scripts/gerar_painel.py; reproduzir com 1 comando (ver README).",
    ]
    with open(os.path.join(PAINEL, "resumo.md"), "w", encoding="utf-8", newline="") as fh:
        fh.write("\n".join(linhas) + "\n")
    svg1 = barras_horizontais("Top decadas por titulos", [(str(d), n) for d, n in top_dec])
    svg2 = barras_horizontais("Top tipos por titulos", [(str(t), n) for t, n in top_tip])
    svg3 = matriz_testes(resultados if resultados else [("bateria", n_ok == n_tot and n_tot > 0)])
    html = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DE-16 F1 — Painel executivo (offline)</title>
<style>
body{font-family:system-ui,Arial,sans-serif;max-width:960px;margin:auto;padding:16px;color:#111;background:#fff}
.kpis{display:flex;flex-wrap:wrap;gap:12px}
.card{border:1px solid #ccc;border-radius:10px;padding:12px;min-width:150px;flex:1}
.card b{font-size:1.3em}
section{margin-top:28px}
pre{background:#f6f8fa;padding:12px;overflow:auto}
@media print{body{max-width:100%%} .noprint{display:none}}
</style>
</head>
<body>
<h1>DE-16 F1 — Painel executivo (100%% offline)</h1>
<div class="kpis">
<div class="card"><div>Fato (titulos)</div><b>__FATO__</b></div>
<div class="card"><div>Bateria</div><b>__BAT__</b></div>
<div class="card"><div>Sem ano (NULL)</div><b>__SEM_ANO__</b></div>
<div class="card"><div>Orfaos FK</div><b>__ORF__</b></div>
</div>
<section><h2>Distribuicao</h2>
__SVG1__
__SVG2__
</section>
<section><h2>Qualidade</h2>
__SVG3__
</section>
<section><h2>Linhagem e proveniencia</h2>
<p>IMDb title.basics (SHA256 __SHADS__) &rarr; ingest.py deterministica &rarr; analytics.db (SHA256 __SHADB__) &rarr; bateria unittest (11 testes) &rarr; este painel. Baseline travado em <code>tests/fixtures/baseline.json</code>.</p>
</section>
<footer><h2>Auditoria</h2>
<p>Dataset: <code>__SHADS__</code> | Banco: <code>__SHADB__</code> | Commit: <code>__COMMIT__</code> | Reproduzir: <code>uv run --no-project python scripts/ingest.py &amp;&amp; uv run --no-project python -m unittest tests.test_f1</code></p>
<p class="noprint">Arquivo unico, sem rede. Para imprimir use Ctrl+P.</p>
</footer>
</body>
</html>"""
    def fmt(n):
        return f"{n:,}".replace(",", ".")
    html = html.replace("__FATO__", fmt(fato))
    html = html.replace("__BAT__", "%d/%d" % (n_ok, n_tot))
    html = html.replace("__SEM_ANO__", fmt(sem_ano))
    html = html.replace("__ORF__", str(orf))
    html = html.replace("__SVG1__", svg1).replace("__SVG2__", svg2).replace("__SVG3__", svg3)
    html = html.replace("__SHADS__", sha_ds).replace("__SHADB__", sha_db).replace("__COMMIT__", commit)
    with open(os.path.join(PAINEL, "dashboard.html"), "w", encoding="utf-8", newline="") as fh:
        fh.write(html)
    try:
        with open(RESULTADO, encoding="utf-8") as fh:
            res = json.load(fh)
    except (OSError, ValueError):
        res = {}
    res["validacao_f2"] = {
        "bateria": "%d/%d" % (n_ok, n_tot),
        "fato_linhas": fato,
        "sha256_dataset": sha_ds,
        "sha256_banco": sha_db,
        "baseline_ok": ok_base,
        "orfaos_fk": orf,
    }
    with open(RESULTADO, "w", encoding="utf-8", newline="") as fh:
        json.dump(res, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("painel ok: bateria=%d/%d baseline_ok=%s orfaos=%d tempo_geracao_s=%.1f" % (
        n_ok, n_tot, ok_base, orf, time.time() - t0))


if __name__ == "__main__":
    raise SystemExit(main())
