#!/usr/bin/env python3
"""DE-16 F2-PRO — painel executivo offline (stdlib only, sem rede).

Le: data/processed/analytics.db, tests/fixtures/baseline.json,
resultado.json, data/processed/ingest_meta.json.
Escreve: painel/metricas.json, painel/resumo.md, painel/dashboard.html,
painel/svg/decadas.svg, painel/svg/tipos.svg, painel/svg/qualidade.svg.
(arquivo unico, SVG inline, sem CDN/fontes externas).
Nenhuma linha de dados e impressa; apenas totais e hashes.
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

PROPRIEDADES = {
    "test_01_row_count_fact": "Contagem da fato igual ao baseline travado",
    "test_02_dim_counts": "Contagens das dimensões conferem",
    "test_03_pk_unicidade": "Chaves primárias únicas, sem duplicatas",
    "test_04_not_null": "Campos obrigatórios sem NULL",
    "test_05_fk_integridade": "Zero órfãos nas chaves estrangeiras",
    "test_06_reconciliacao_baseline": "Agregados conferem com o baseline",
    "test_07_schema_change_negativo": "Linha fora do schema é rejeitada",
    "test_08_determinismo": "Reingestão produz os mesmos hashes",
    "test_09_fixture_ponte": "Ponte e qtd_gêneros corretos na fixture",
    "test_10_fixture_nulos": "NULL e ausência de ponte tratados na fixture",
    "test_11_aspas_preservadas": "Aspas em títulos preservadas verbatim",
}


def compacto(n):
    if n >= 1000000:
        v = n / 1000000.0
        t = ("%.1f" % v).replace(".", ",")
        return t + "M"
    if n >= 1000:
        v = n / 1000.0
        t = ("%.0f" % v)
        return t + "k"
    return str(n)


def pontos(n):
    return f"{n:,}".replace(",", ".")


def sha_arquivo(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as fh:
        while True:
            b = fh.read(8 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def barras(titulo, pares, unidade, com_titulo=True):
    larg_total, alt_linha = 640, 34
    x0, x1 = 170, 615
    h = 46 + len(pares) * alt_linha + 26
    mx = max((v for _, v in pares), default=0) or 1
    s = ['<svg viewBox="0 0 640 %d" width="640" height="%d" font-family="system-ui,Arial,sans-serif" role="img" aria-label="%s">' % (h, h, titulo)]
    s.append('<rect x="0" y="0" width="640" height="%d" fill="#ffffff"/>' % h)
    if com_titulo:
        s.append('<text x="10" y="24" font-size="16" font-weight="bold" fill="#111">%s</text>' % titulo)
    s.append('<text x="630" y="24" font-size="12" fill="#57606a" text-anchor="end">%s</text>' % unidade)
    for i in range(5):
        f = i / 4.0
        x = x0 + f * (x1 - x0)
        v = mx * f
        s.append('<line x1="%d" y1="38" x2="%d" y2="%d" stroke="#d0d7de"/>' % (x, x, h - 24))
        s.append('<text x="%d" y="%d" font-size="12" fill="#57606a" text-anchor="middle">%s</text>' % (x, h - 8, compacto(int(v))))
    y = 52
    for rot, val in pares:
        w = max(3, int(val / mx * (x1 - x0)))
        s.append('<text x="160" y="%d" font-size="12" fill="#111" text-anchor="end">%s</text>' % (y + 4, rot))
        s.append('<rect x="%d" y="%d" width="%d" height="18" rx="3" fill="#1f6feb"/>' % (x0, y - 9, w))
        rotulo = pontos(val)
        if x0 + w + 6 + len(rotulo) * 7 > 636:
            s.append('<text x="%d" y="%d" font-size="12" fill="#fff" text-anchor="end">%s</text>' % (x0 + w - 6, y + 4, rotulo))
        else:
            s.append('<text x="%d" y="%d" font-size="12" fill="#111">%s</text>' % (x0 + w + 6, y + 4, rotulo))
        y += alt_linha
    s.append("</svg>")
    return "\n".join(s)


def svg_qualidade(resultados):
    n = len(resultados)
    rh = 30
    y0 = 66
    h = y0 + rh + n * rh + 10
    s = ['<svg viewBox="0 0 640 %d" width="640" height="%d" font-family="system-ui,Arial,sans-serif" role="img" aria-label="Matriz de qualidade por teste">' % (h, h)]
    s.append('<rect x="0" y="0" width="640" height="%d" fill="#ffffff"/>' % h)
    s.append('<text x="10" y="24" font-size="16" font-weight="bold" fill="#111">Qualidade por teste</text>')
    s.append('<rect x="10" y="%d" width="470" height="%d" fill="#0d1117"/>' % (y0, rh))
    s.append('<rect x="480" y="%d" width="150" height="%d" fill="#0d1117"/>' % (y0, rh))
    s.append('<text x="18" y="%d" font-size="13" font-weight="bold" fill="#fff">Teste</text>' % (y0 + 20))
    s.append('<text x="488" y="%d" font-size="13" font-weight="bold" fill="#fff">Resultado</text>' % (y0 + 20))
    y = y0 + rh
    for i, (nome, ok) in enumerate(resultados):
        bg = "#f6f8fa" if i % 2 else "#ffffff"
        cor = "#1a7f37" if ok else "#cf222e"
        txt = "PASSOU" if ok else "FALHOU"
        s.append('<rect x="10" y="%d" width="470" height="%d" fill="%s" stroke="#d0d7de"/>' % (y, rh, bg))
        s.append('<rect x="480" y="%d" width="150" height="%d" fill="%s" stroke="#d0d7de"/>' % (y, rh, bg))
        s.append('<text x="18" y="%d" font-size="13" fill="#111">%s</text>' % (y + 20, nome))
        s.append('<text x="488" y="%d" font-size="13" font-weight="bold" fill="%s">%s</text>' % (y + 20, cor, txt))
        y += rh
    s.append("</svg>")
    return "\n".join(s)


def tabela_qualidade(resultados):
    s = ['<table><thead><tr><th>Teste</th><th>Propriedade verificada</th><th>Resultado</th></tr></thead><tbody>']
    for nome, ok in resultados:
        prop = PROPRIEDADES.get(nome, "—")
        marca = "PASSOU" if ok else "FALHOU"
        cor = "#1a7f37" if ok else "#cf222e"
        s.append('<tr><td><code>%s</code></td><td>%s</td><td style="color:%s;font-weight:bold">%s</td></tr>' % (nome, prop, cor, marca))
    s.append("</tbody></table>")
    return "\n".join(s)


def fluxo_linhagem():
    boxes = [("IMDb title.basics", "13,05M linhas"), ("ingest.py", "determinística"),
             ("analytics.db", "6 tabelas"), ("bateria", "11 testes"), ("painel.html", "offline")]
    n = len(boxes)
    bw, gap, x0 = 108, 14, 10
    h = 96
    s = ['<svg viewBox="0 0 640 %d" width="640" height="%d" font-family="system-ui,Arial,sans-serif" role="img" aria-label="Fluxo de linhagem">' % (h, h)]
    s.append('<rect x="0" y="0" width="640" height="%d" fill="#ffffff"/>' % h)
    x = x0
    for i, (t, sub) in enumerate(boxes):
        s.append('<rect x="%d" y="14" width="%d" height="68" rx="8" fill="#ddf4ff" stroke="#1f6feb"/>' % (x, bw))
        s.append('<text x="%d" y="42" font-size="12" font-weight="bold" text-anchor="middle" fill="#111">%s</text>' % (x + bw // 2, t))
        s.append('<text x="%d" y="62" font-size="12" text-anchor="middle" fill="#57606a">%s</text>' % (x + bw // 2, sub))
        if i < n - 1:
            s.append('<line x1="%d" y1="48" x2="%d" y2="48" stroke="#1f6feb" stroke-width="2"/>' % (x + bw, x + bw + gap))
            s.append('<polygon points="%d,42 %d,48 %d,54" fill="#1f6feb"/>' % (x + bw + gap, x + bw + gap - 6, x + bw + gap))
        x += bw + gap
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
        top_dec = con.execute("SELECT d.decada, COUNT(*) n FROM fato_titulo f JOIN dim_ano d ON d.ano = f.ano_lancamento GROUP BY d.decada ORDER BY n DESC LIMIT 5").fetchall()
        top_tip = con.execute("SELECT tipo, COUNT(*) n FROM fato_titulo GROUP BY tipo ORDER BY n DESC LIMIT 8").fetchall()
        top_gen = con.execute("SELECT g.genero, COUNT(*) n FROM ponte_titulo_genero p JOIN dim_genero g ON g.genero = p.genero GROUP BY g.genero ORDER BY n DESC LIMIT 8").fetchall()
        sem_ano = q1("SELECT COUNT(*) FROM fato_titulo WHERE ano_lancamento IS NULL")
        orf = (q1("SELECT COUNT(*) FROM fato_titulo f LEFT JOIN dim_titulo d ON d.tconst = f.tconst WHERE d.tconst IS NULL")
               + q1("SELECT COUNT(*) FROM fato_titulo f LEFT JOIN dim_ano d ON d.ano = f.ano_lancamento WHERE f.ano_lancamento IS NOT NULL AND d.ano IS NULL"))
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
    sha_ds = sha_arquivo(RAW)
    sha_db = sha_arquivo(os.path.join(BASE, "data", "processed", "analytics.db"))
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
        "- Fato: **%s** títulos; dims: título %s | ano %s | tipo %s | gênero %s; ponte %s." % (
            pontos(fato), pontos(dims["dim_titulo"]), dims["dim_ano"], dims["dim_tipo"],
            dims["dim_genero"], pontos(dims["ponte_titulo_genero"])),
        "- Bateria: **%d/%d** verdes; baseline confere: %s; órfãos FK: %d." % (
            n_ok, n_tot, "sim" if ok_base else "NAO", orf),
        "- Dataset SHA256: `%s`; banco SHA256: `%s`." % (sha_ds, sha_db),
        "- Top décadas: " + ", ".join("%s (%s)" % (d, pontos(n)) for d, n in top_dec) + ".",
        "- Sem ano: %s títulos (NULL esperado, documentado)." % pontos(sem_ano),
        "- Gerado por painel/gerar_painel.py; reproduzir com 1 comando (ver README).",
    ]
    with open(os.path.join(PAINEL, "resumo.md"), "w", encoding="utf-8", newline="") as fh:
        fh.write("\n".join(linhas) + "\n")
    datados = fato - sem_ano
    pct_dec1 = (top_dec[0][1] / datados * 100.0) if datados else 0.0
    pct_tip1 = (top_tip[0][1] / fato * 100.0) if fato else 0.0
    pct_gen1 = (top_gen[0][1] / dims["ponte_titulo_genero"] * 100.0) if dims["ponte_titulo_genero"] else 0.0
    frase_dec = "A década de %s concentra %s dos títulos (%s de %s títulos datados)." % (
        top_dec[0][0], ("%.1f%%" % pct_dec1).replace(".", ","), pontos(top_dec[0][1]), pontos(datados))
    frase_tip = "O tipo %s representa %s do fato (%s de %s títulos)." % (
        top_tip[0][0], ("%.1f%%" % pct_tip1).replace(".", ","), pontos(top_tip[0][1]), pontos(fato))
    frase_gen = "O gênero %s responde por %s das associações título–gênero (%s ocorrências)." % (
        top_gen[0][0], ("%.1f%%" % pct_gen1).replace(".", ","), pontos(top_gen[0][1]))
    svg1 = barras("Títulos por década", [(str(d), n) for d, n in top_dec], "títulos", com_titulo=True)
    svg2 = barras("Títulos por tipo (top 8)", [(str(t), n) for t, n in top_tip], "títulos", com_titulo=True)
    svg3 = barras("Títulos por gênero (top 8)", [(str(g), n) for g, n in top_gen], "ocorrências", com_titulo=True)
    svg1_inline = barras("Títulos por década", [(str(d), n) for d, n in top_dec], "títulos", com_titulo=False)
    svg2_inline = barras("Títulos por tipo (top 8)", [(str(t), n) for t, n in top_tip], "títulos", com_titulo=False)
    svg3_inline = barras("Títulos por gênero (top 8)", [(str(g), n) for g, n in top_gen], "ocorrências", com_titulo=False)
    tab = tabela_qualidade(resultados if resultados else [("bateria", n_ok == n_tot and n_tot > 0)])
    svgq = svg_qualidade(resultados if resultados else [("bateria", n_ok == n_tot and n_tot > 0)])
    svgdir = os.path.join(PAINEL, "svg")
    os.makedirs(svgdir, exist_ok=True)
    for nome, conteudo in (("decadas.svg", svg1), ("tipos.svg", svg2), ("qualidade.svg", svgq)):
        standalone = conteudo.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
        with open(os.path.join(svgdir, nome), "w", encoding="utf-8", newline="") as fh:
            fh.write('<?xml version="1.0" encoding="UTF-8"?>\n' + standalone + "\n")
    fluxo = fluxo_linhagem()
    html = []
    html.append("<!DOCTYPE html>")
    html.append('<html lang="pt-BR">')
    html.append("<head>")
    html.append('<meta charset="utf-8">')
    html.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    html.append("<title>DE-16 F1 — Painel executivo (offline)</title>")
    html.append("<style>")
    html.append("body{font-family:system-ui,-apple-system,Arial,sans-serif;max-width:1000px;margin:0 auto;padding:0 16px 32px;color:#1f2328;background:#fff}")
    html.append("header.top{background:#0d1117;color:#fff;margin:0 -16px;padding:20px 16px}")
    html.append("header.top h1{font-size:1.4em;margin:0 0 4px 0}")
    html.append("header.top p{margin:2px 0;font-size:0.9em;color:#c9d1d9}")
    html.append(".kpis{display:flex;flex-wrap:wrap;gap:12px;margin-top:16px}")
    html.append(".card{border:1px solid #d0d7de;border-radius:10px;padding:12px 14px;min-width:140px;flex:1;background:#f6f8fa}")
    html.append(".card .rotulo{font-size:0.78em;color:#57606a;text-transform:uppercase;letter-spacing:.04em}")
    html.append(".card .valor{font-size:1.5em;font-weight:700}")
    html.append(".card .sub{font-size:0.8em;color:#57606a}")
    html.append(".cartao{border:1px solid #d0d7de;border-radius:10px;padding:14px;margin-top:20px}")
    html.append(".cartao h2{font-size:1.05em;margin:0 0 8px 0}")
    html.append("svg{max-width:100%;height:auto}")
    html.append("table{border-collapse:collapse;width:100%;font-size:0.9em}")
    html.append("th,td{border:1px solid #d0d7de;padding:6px 10px;text-align:left}")
    html.append("th{background:#f6f8fa}")
    html.append("footer{margin-top:28px;border-top:1px solid #d0d7de;padding-top:12px;font-size:0.85em;color:#333}")
    html.append("footer code{font-size:0.95em}")
    html.append("@media print{body{max-width:100%} .noprint{display:none} .cartao{break-inside:avoid}}")
    html.append("</style>")
    html.append("</head>")
    html.append("<body>")
    html.append("<header class=\"top\">")
    html.append("<h1>DE-16 F1 — Painel executivo</h1>")
    html.append("<p>Star schema sobre snapshot IMDb title.basics &middot; gerado por painel/gerar_painel.py</p>")
    html.append("<p>Data: " + time.strftime("%Y-%m-%d") + " &middot; Commit: " + commit + " &middot; Bateria: " + "%d/%d" % (n_ok, n_tot) + "</p>")
    html.append("</header>")
    html.append('<div class="kpis">')
    def card(rotulo, valor, sub):
        return '<div class="card"><div class="rotulo">' + rotulo + '</div><div class="valor">' + valor + '</div><div class="sub">' + sub + '</div></div>'
    html.append(card("Fato", pontos(fato), "títulos distintos"))
    html.append(card("Dimensões", "4 + ponte", "título, ano, tipo, gênero"))
    html.append(card("Ponte gênero", pontos(dims["ponte_titulo_genero"]), "associações título–gênero"))
    html.append(card("Bateria", "%d/%d" % (n_ok, n_tot), "testes verdes"))
    html.append(card("Órfãos FK", str(orf), "esperado zero"))
    html.append(card("SHA dataset", sha_ds[:12] + "&hellip;", "ver rodapé para o completo"))
    html.append("</div>")
    html.append('<section class="cartao"><h2>Top décadas por títulos</h2>' + svg1_inline + "<p>" + frase_dec + "</p></section>")
    html.append('<section class="cartao"><h2>Top tipos por títulos</h2>' + svg2_inline + "<p>" + frase_tip + "</p></section>")
    html.append('<section class="cartao"><h2>Top gêneros por ocorrências</h2>' + svg3_inline + "<p>" + frase_gen + "</p></section>")
    html.append('<section class="cartao"><h2>Qualidade por teste</h2>' + tab + "</section>")
    html.append('<section class="cartao"><h2>Linhagem e proveniência</h2>' + fluxo)
    html.append("<p>IMDb title.basics (SHA256 <code>" + sha_ds + "</code>) &rarr; ingest.py determinística &rarr; analytics.db (SHA256 <code>" + sha_db + "</code>) &rarr; bateria unittest (11 testes) &rarr; este painel. Baseline travado em <code>tests/fixtures/baseline.json</code>.</p></section>")
    html.append("<footer><h2>Auditoria</h2>")
    html.append("<p>Dataset SHA256: <code>" + sha_ds + "</code></p>")
    htmlsignificant = "<p>Banco SHA256: <code>" + sha_db + "</code></p>"
    html.append(htmlsignificant)
    html.append("<p>Commit: <code>" + commit + "</code> &middot; Reproduzir: <code>uv run --no-project python scripts/ingest.py &amp;&amp; uv run --no-project python -m unittest tests.test_f1 &amp;&amp; uv run --no-project python painel/gerar_painel.py</code></p>")
    html.append('<p class="noprint">Arquivo único, sem rede. Para imprimir use Ctrl+P.</p>')
    html.append("</footer>")
    html.append("</body>")
    html.append("</html>")
    with open(os.path.join(PAINEL, "dashboard.html"), "w", encoding="utf-8", newline="") as fh:
        fh.write("\n".join(html) + "\n")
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
    print("painel ok: bateria=%d/%d baseline_ok=%s orfaos=%d" % (n_ok, n_tot, ok_base, orf))


if __name__ == "__main__":
    raise SystemExit(main())
