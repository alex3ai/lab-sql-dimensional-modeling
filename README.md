# lab-sql-dimensional-modeling — DE-16 F1

Sandbox de analytics engineering: modelagem dimensional (fato + dims + ponte),
ingestão determinística e bateria de testes, sobre snapshot real IMDb
(`title.basics`, ~13M títulos). Sem PII, sem produção, sem custo além do teto.

## Charter
DE-16 — SQL, modelagem dimensional e analytics engineering (F1 fundação).
Status no portfólio: `proposto`. Teto FinOps: US$ 0.50. Dono: operador.
Janela: 1 semana (2026-12-09 em diante).

## Fontes
Ver `SOURCES.md` (URL + SHA256 + 13.054.652 linhas + licença).

## Reprodução (1 comando)
```powershell
uv run --no-project python scripts/ingest.py
uv run --no-project python -m unittest discover -s tests -v
```

## Bateria
`tests/test_f1.py` (stdlib `unittest`, 10 testes): contagem fato × baseline,
contagens das dims, PK/unicidade, NOT NULL, integridade FK, reconciliação vs
baseline travado (`tests/fixtures/baseline.json`), schema change como caso
negativo, determinismo (2 builds → mesmos hashes), ponte e nulos na fixture.

## Limites
Somente sandbox/cópia local; corpus público sem PII; sem deploy, sem dados
reais sensíveis, sem inferência sem teto. MIT.
