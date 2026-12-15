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
import html as html_lib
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
    s = ['<div class="table-wrap"><table><thead><tr><th scope="col">Teste</th><th scope="col">Propriedade verificada</th><th scope="col">Resultado</th></tr></thead><tbody>']
    for nome, ok in resultados:
        prop = PROPRIEDADES.get(nome, "—")
        marca = "Aprovado" if ok else "Falhou"
        classe = "pass" if ok else "fail"
        s.append('<tr><td><code>%s</code></td><td>%s</td><td><span class="status %s">%s</span></td></tr>' % (
            html_lib.escape(nome), html_lib.escape(prop), classe, marca))
    s.append("</tbody></table></div>")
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


def barras_html(pares, rotulo):
    """Gera barras fluidas; os rótulos permanecem legíveis em telas estreitas."""
    mx = max((valor for _, valor in pares), default=0) or 1
    itens = ['<ol class="bar-chart" aria-label="%s">' % html_lib.escape(rotulo, quote=True)]
    for nome, valor in pares:
        largura = max(0.0, min(100.0, valor / mx * 100.0))
        itens.append(
            '<li class="bar-row">'
            '<span class="bar-label">%s</span>'
            '<span class="bar-track" aria-hidden="true"><span class="bar-fill" style="width:%.1f%%"></span></span>'
            '<span class="bar-value">%s</span>'
            '</li>' % (html_lib.escape(str(nome)), largura, pontos(valor))
        )
    itens.append("</ol>")
    return "\n".join(itens)


def linhagem_html():
    etapas = [
        ("Fonte", "IMDb title.basics", "Snapshot TSV"),
        ("Transformação", "ingest.py", "Leitura e validação"),
        ("Modelo", "analytics.db", "SQLite · 6 tabelas"),
        ("Verificação", "unittest", "11 verificações"),
        ("Entrega", "dashboard.html", "Arquivo offline"),
    ]
    itens = ['<ol class="lineage" aria-label="Etapas da linhagem dos dados">']
    for numero, (tipo, titulo, detalhe) in enumerate(etapas, 1):
        itens.append(
            '<li><span class="lineage-number">%02d</span>'
            '<span class="lineage-kind">%s</span>'
            '<strong>%s</strong><small>%s</small></li>' % (
                numero, html_lib.escape(tipo), html_lib.escape(titulo), html_lib.escape(detalhe))
        )
    itens.append("</ol>")
    return "\n".join(itens)


def gerar_dashboard(fato, dims, sem_ano, orfaos, resultados, n_ok, n_tot,
                    sha_ds, sha_db, top_dec, top_tip, top_gen, ok_base):
    """Monta o relatório autocontido a partir das métricas verificadas no banco."""
    datados = fato - sem_ano
    pct_dec1 = (top_dec[0][1] / datados * 100.0) if datados and top_dec else 0.0
    pct_tip1 = (top_tip[0][1] / fato * 100.0) if fato and top_tip else 0.0
    pct_gen1 = (top_gen[0][1] / dims["ponte_titulo_genero"] * 100.0) if dims["ponte_titulo_genero"] and top_gen else 0.0
    frase_dec = "A década de %s concentra %s dos títulos com ano informado." % (
        top_dec[0][0], ("%.1f%%" % pct_dec1).replace(".", ",")) if top_dec else "Sem dados para calcular a distribuição por década."
    frase_tip = "%s representa %s dos registros da tabela fato." % (
        html_lib.escape(str(top_tip[0][0])), ("%.1f%%" % pct_tip1).replace(".", ",")) if top_tip else "Sem dados para calcular a distribuição por tipo."
    frase_gen = "%s corresponde a %s das associações título–gênero." % (
        html_lib.escape(str(top_gen[0][0])), ("%.1f%%" % pct_gen1).replace(".", ",")) if top_gen else "Sem dados para calcular a distribuição por gênero."
    instante = time.strftime("%d/%m/%Y %H:%M")
    classe_geral = "pass" if n_tot > 0 and n_ok == n_tot and ok_base and orfaos == 0 else "fail"
    resumo_qualidade = "%d de %d testes aprovados · baseline %s · %s órfãos de chave estrangeira" % (
        n_ok, n_tot, "conferido" if ok_base else "divergente", pontos(orfaos))

    def card(rotulo, valor, detalhe):
        return (
            '<article class="metric-card"><span class="metric-label">%s</span>'
            '<strong class="metric-value">%s</strong><span class="metric-detail">%s</span></article>'
            % (html_lib.escape(rotulo), html_lib.escape(str(valor)), html_lib.escape(detalhe))
        )

    partes = [
        "<!DOCTYPE html>",
        '<html lang="pt-BR">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta name="color-scheme" content="light">',
        '<meta name="description" content="Painel offline de modelagem dimensional e qualidade do snapshot IMDb title.basics.">',
        "<title>IMDb — Modelagem dimensional | DE-16</title>",
        "<style>",
        """
:root{color-scheme:light;--ink:#172033;--muted:#586579;--line:#dce3ed;--surface:#fff;--canvas:#f3f6fa;--navy:#101c32;--blue:#2864dc;--blue-light:#eaf1ff;--green:#16794b;--green-bg:#e9f7ef;--red:#b42318;--red-bg:#fff0ee;--radius:16px}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--canvas);color:var(--ink);font-family:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;font-size:16px;line-height:1.55}
a{color:#174ea6;text-underline-offset:3px}
a:focus-visible{outline:3px solid #f4b740;outline-offset:3px}
.skip-link{position:absolute;left:-9999px;top:8px;z-index:5;background:#fff;padding:10px 14px;border-radius:8px}
.skip-link:focus{left:12px}
.container{width:min(1120px,calc(100% - 48px));margin-inline:auto}
.hero{background:radial-gradient(ellipse at 82% 10%,#26436d 0,transparent 34%),var(--navy);color:#fff;padding:48px 0 42px;border-bottom:4px solid #6da0ff}
.eyebrow{margin:0 0 10px;color:#b9cdf2;font-size:.76rem;font-weight:750;letter-spacing:.13em;text-transform:uppercase}
.hero h1{max-width:850px;margin:0;font-size:clamp(2rem,4vw,3.35rem);line-height:1.08;letter-spacing:-.045em}
.hero-copy{max-width:720px;margin:16px 0 24px;color:#d4deed;font-size:1.05rem}
.hero-meta{display:flex;flex-wrap:wrap;gap:8px}
.meta-chip{display:inline-flex;align-items:center;gap:8px;padding:7px 11px;border:1px solid #52647e;border-radius:999px;color:#eef4ff;font-size:.82rem}
.meta-dot{width:7px;height:7px;border-radius:50%;background:#76d6a5}
main{padding:26px 0 52px}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-bottom:48px}
.metric-card,.panel{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);box-shadow:0 5px 18px rgba(22,39,68,.045)}
.metric-card{min-height:130px;padding:18px 20px;display:flex;flex-direction:column;justify-content:center}
.metric-label{color:var(--muted);font-size:.77rem;font-weight:750;letter-spacing:.08em;text-transform:uppercase}
.metric-value{margin:5px 0 1px;font-size:clamp(1.45rem,2.4vw,2rem);line-height:1.2;letter-spacing:-.035em;font-variant-numeric:tabular-nums}
.metric-detail{color:var(--muted);font-size:.84rem}
main>section+section{margin-top:42px}
.section-heading{margin:0 0 18px}
.section-index{display:block;color:var(--blue);font-size:.73rem;font-weight:800;letter-spacing:.12em;text-transform:uppercase}
.section-heading h2{margin:4px 0;font-size:clamp(1.4rem,2.4vw,1.9rem);line-height:1.2;letter-spacing:-.025em}
.section-heading p{max-width:750px;margin:6px 0 0;color:var(--muted)}
.charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.panel{min-width:0;padding:22px}
.panel.wide{grid-column:1/-1}
.panel-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;margin-bottom:16px}
.panel-head h3{margin:3px 0 0;font-size:1.12rem;line-height:1.3}
.panel-kicker{color:var(--muted);font-size:.74rem;font-weight:750;letter-spacing:.08em;text-transform:uppercase}
.unit-chip{flex:none;padding:5px 9px;border-radius:999px;background:#f0f3f8;color:#4b5b71;font-size:.73rem;font-weight:700}
.bar-chart{display:grid;gap:13px;margin:0;padding:0;list-style:none}
.bar-row{display:grid;grid-template-columns:minmax(76px,112px) minmax(50px,1fr) minmax(76px,94px);align-items:center;gap:12px}
.bar-label{overflow-wrap:anywhere;color:#334155;font-size:.84rem}
.bar-track{height:12px;overflow:hidden;border-radius:999px;background:#edf1f7}
.bar-fill{display:block;height:100%;min-width:3px;border-radius:inherit;background:linear-gradient(90deg,#3977ed,#2558c7)}
.bar-value{text-align:right;color:#25344a;font-size:.82rem;font-weight:720;font-variant-numeric:tabular-nums}
.insight{margin:18px 0 0;padding:12px 14px;border-left:3px solid var(--blue);border-radius:0 8px 8px 0;background:var(--blue-light);color:#233b61;font-size:.88rem}
.chart-note{margin:9px 0 0;color:var(--muted);font-size:.76rem}
.audit-summary{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-bottom:16px}
.status{display:inline-flex;align-items:center;white-space:nowrap;padding:4px 9px;border-radius:999px;font-size:.75rem;font-weight:800}
.status.pass{background:var(--green-bg);color:var(--green)}
.status.fail{background:var(--red-bg);color:var(--red)}
.audit-copy{color:var(--muted);font-size:.88rem}
.table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:10px}
table{width:100%;border-collapse:collapse;font-size:.84rem}
th,td{padding:10px 12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:#f7f9fc;color:#526075;font-size:.72rem;letter-spacing:.06em;text-transform:uppercase}
tbody tr:last-child td{border-bottom:0}
tbody tr:hover{background:#f9fbfe}
td code,.provenance code{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.8em}
.lineage{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px;margin:0;padding:0;list-style:none}
.lineage li{position:relative;min-height:118px;padding:14px;border:1px solid var(--line);border-radius:12px;background:#fbfcfe}
.lineage li:not(:last-child)::after{content:"→";position:absolute;z-index:1;right:-13px;top:42%;width:18px;height:22px;color:var(--blue);background:var(--surface);text-align:center;font-weight:800}
.lineage-number{display:block;color:var(--blue);font-size:.72rem;font-weight:850;letter-spacing:.08em}
.lineage-kind{display:block;margin:7px 0 1px;color:var(--muted);font-size:.7rem;font-weight:750;letter-spacing:.07em;text-transform:uppercase}
.lineage strong{display:block;font-size:.92rem;overflow-wrap:anywhere}
.lineage small{display:block;margin-top:3px;color:var(--muted);font-size:.76rem}
.provenance{margin:16px 0 0;color:var(--muted);font-size:.84rem}
.hash{display:block;overflow-wrap:anywhere;margin-top:5px;color:#334155}
.footer{margin-top:22px;padding:20px 0 34px;border-top:1px solid var(--line);color:var(--muted);font-size:.82rem}
.footer-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px 24px}
.footer strong{color:var(--ink)}
.command{display:block;margin-top:6px;padding:9px 11px;border-radius:8px;background:#e9eef6;color:#23344d;font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.78rem;overflow-wrap:anywhere}
@media(max-width:800px){.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.charts{grid-template-columns:1fr}.panel.wide{grid-column:auto}.lineage{grid-template-columns:repeat(3,minmax(0,1fr))}.lineage li:nth-child(3)::after{display:none}}
@media(max-width:540px){.container{width:min(100% - 28px,1120px)}.hero{padding:34px 0 30px}.hero-copy{font-size:.95rem}.metrics{gap:9px;margin-bottom:36px}.metric-card{min-height:112px;padding:13px}.metric-value{font-size:1.42rem}.panel{padding:16px}.bar-row{grid-template-columns:minmax(70px,86px) minmax(35px,1fr) minmax(68px,78px);gap:8px}.bar-label,.bar-value{font-size:.76rem}.lineage{grid-template-columns:1fr;gap:8px}.lineage li{min-height:auto;padding:11px 13px}.lineage li:not(:last-child)::after{content:"↓";display:block;top:auto;right:16px;bottom:-16px}.lineage li:nth-child(3)::after{display:block}.footer-grid{grid-template-columns:1fr}table{min-width:620px}}
@media print{@page{size:A4;margin:13mm}body{background:#fff;font-size:10pt;-webkit-print-color-adjust:exact;print-color-adjust:exact}.container{width:100%}.hero{padding:22px 0 20px}.hero h1{font-size:25pt}.hero-copy{margin:8px 0 12px}.skip-link{display:none}.metrics{margin-bottom:20px;gap:8px}.metric-card{min-height:88px;padding:10px;box-shadow:none}.metric-value{font-size:16pt}.section-heading{margin-bottom:10px;break-after:avoid;page-break-after:avoid}.panel{padding:13px;box-shadow:none;break-inside:avoid}.charts{gap:10px}.bar-chart{gap:7px}.lineage li{min-height:88px;padding:9px}.footer{padding-top:12px}.command{font-size:7.5pt}}
""",
        "</style>",
        "</head>",
        "<body>",
        '<a class="skip-link" href="#conteudo">Pular para o conteúdo</a>',
        '<header class="hero"><div class="container">',
        '<p class="eyebrow">DE-16 · Engenharia analítica</p>',
        "<h1>IMDb em modelo dimensional</h1>",
        '<p class="hero-copy">Uma implementação reproduzível de modelo estrela sobre o snapshot público <code>title.basics</code>, com validação determinística e leitura executiva dos dados.</p>',
        '<div class="hero-meta"><span class="meta-chip"><span class="meta-dot" aria-hidden="true"></span>%s títulos processados</span><span class="meta-chip">Relatório gerado em %s</span><span class="meta-chip">HTML autocontido · sem rede</span></div>' % (
            pontos(fato), instante),
        "</div></header>",
        '<main id="conteudo" class="container">',
        '<section class="metrics" aria-label="Indicadores principais">',
        card("Títulos modelados", pontos(fato), "uma linha por identificador IMDb"),
        card("Associações de gênero", pontos(dims["ponte_titulo_genero"]), "títulos relacionados a gêneros"),
        card("Testes aprovados", "%d/%d" % (n_ok, n_tot), "bateria automatizada"),
        card("Integridade referencial", pontos(orfaos), "registros órfãos"),
        "</section>",
        '<section aria-labelledby="distribuicoes">',
        '<div class="section-heading"><span class="section-index">01 · Distribuições</span><h2 id="distribuicoes">Como o catálogo se distribui</h2><p>Contagens derivadas do modelo SQLite. As barras comparam cada categoria com o maior valor exibido no mesmo gráfico.</p></div>',
        '<div class="charts">',
        '<article class="panel"><div class="panel-head"><div><span class="panel-kicker">Lançamento</span><h3>Títulos por década</h3></div><span class="unit-chip">títulos datados</span></div>',
        barras_html([(str(d), n) for d, n in top_dec], "Títulos por década"),
        '<p class="insight">%s</p><p class="chart-note">%s títulos sem ano de lançamento não entram nesta distribuição.</p></article>' % (
            frase_dec, pontos(sem_ano)),
        '<article class="panel"><div class="panel-head"><div><span class="panel-kicker">Composição</span><h3>Títulos por tipo</h3></div><span class="unit-chip">registros da fato</span></div>',
        barras_html([(str(t), n) for t, n in top_tip], "Títulos por tipo"),
        '<p class="insight">%s</p><p class="chart-note">Exibidos os oito tipos mais frequentes.</p></article>' % frase_tip,
        '<article class="panel wide"><div class="panel-head"><div><span class="panel-kicker">Classificação</span><h3>Associações por gênero</h3></div><span class="unit-chip">associações</span></div>',
        barras_html([(str(g), n) for g, n in top_gen], "Associações por gênero"),
        '<p class="insight">%s</p><p class="chart-note">Um título pode pertencer a vários gêneros; portanto, esta contagem representa associações e não títulos distintos.</p></article>' % frase_gen,
        "</div></section>",
        '<section class="section-block" aria-labelledby="qualidade">',
        '<div class="section-heading"><span class="section-index">02 · Confiabilidade</span><h2 id="qualidade">Verificações de qualidade</h2><p>Testes executados contra o baseline versionado do projeto.</p></div>',
        '<article class="panel"><div class="audit-summary"><span class="status %s">%s</span><span class="audit-copy">%s</span></div>%s</article>' % (
            classe_geral, "Conforme" if classe_geral == "pass" else "Revisar", html_lib.escape(resumo_qualidade),
            tabela_qualidade(resultados if resultados else [("bateria", n_ok == n_tot and n_tot > 0)])),
        "</section>",
        '<section aria-labelledby="linhagem">',
        '<div class="section-heading"><span class="section-index">03 · Rastreabilidade</span><h2 id="linhagem">Linhagem dos dados</h2><p>Do arquivo-fonte ao relatório, cada etapa é reproduzível localmente.</p></div>',
        '<article class="panel">%s<p class="provenance"><strong>Fonte:</strong> IMDb <code>title.basics.tsv.gz</code>. Os hashes identificam exatamente os artefatos usados nesta execução.</p><span class="hash"><strong>SHA-256 do dataset</strong> <code>%s</code></span><span class="hash"><strong>SHA-256 do banco</strong> <code>%s</code></span><span class="hash"><strong>Baseline</strong> <code>tests/fixtures/baseline.json</code> · %s</span></article>' % (
            linhagem_html(), sha_ds, sha_db, "confere" if ok_base else "divergente"),
        "</section>",
        '<footer class="footer"><div class="footer-grid"><div><strong>Reprodução</strong><span class="command">uv run --no-project --python 3.12 python -m unittest tests.test_f1</span></div><div><strong>Regenerar este painel</strong><span class="command">uv run --no-project --python 3.12 python painel/gerar_painel.py</span></div><div><strong>Ambiente</strong><br>Python 3.12 · biblioteca padrão · SQLite</div><div><strong>Formato</strong><br>Arquivo HTML único, sem dependências externas; impressão pronta para PDF.</div></div></footer>',
        "</main>",
        "</body>",
        "</html>",
    ]
    return "\n".join(partes) + "\n"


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
    svgq = svg_qualidade(resultados if resultados else [("bateria", n_ok == n_tot and n_tot > 0)])
    svgdir = os.path.join(PAINEL, "svg")
    os.makedirs(svgdir, exist_ok=True)
    for nome, conteudo in (("decadas.svg", svg1), ("tipos.svg", svg2), ("qualidade.svg", svgq)):
        standalone = conteudo.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
        with open(os.path.join(svgdir, nome), "w", encoding="utf-8", newline="") as fh:
            fh.write('<?xml version="1.0" encoding="UTF-8"?>\n' + standalone + "\n")
    dashboard = gerar_dashboard(
        fato, dims, sem_ano, orf, resultados, n_ok, n_tot, sha_ds, sha_db,
        top_dec, top_tip, top_gen, ok_base)
    with open(os.path.join(PAINEL, "dashboard.html"), "w", encoding="utf-8", newline="") as fh:
        fh.write(dashboard)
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
