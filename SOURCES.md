# SOURCES.md — fonte de dados (F1)

## Dataset principal (única fonte da ingestão)
- **Nome:** IMDb Datasets — `title.basics.tsv.gz`
- **URL:** https://datasets.imdbws.com/title.basics.tsv.gz
- **SHA256 (arquivo `.gz` baixado):** `65ef6978a1e7c06679ed38a255d624c8fc79e5116b575714dd02feba62431b4f`
- **Tamanho:** 231.892.762 bytes
- **Linhas (contadas por leitura completa do gzip):** 13.054.653 totais (1 cabeçalho + **13.054.652** registros)
- **Data da coleta:** 2026-12-09 (download direto, sem espelho)
- **Licença:** dados IMDb disponíveis para uso pessoal e não comercial; termos completos no índice oficial do IMDb Datasets (verificar antes de qualquer uso além de sandbox/estudo).
- **Cobertura:** snapshot público; sem PII (títulos de obras, sem dados pessoais).

## Verificação
```powershell
Get-FileHash data\raw\title.basics.tsv.gz -Algorithm SHA256
# esperado: 65ef6978a1e7c06679ed38a255d624c8fc79e5116b575714dd02feba62431b4f
```
Reingestão usa o mesmo arquivo local — byte-idêntico entre runs.
Contagem de linhas: script `de16_hashcount.ps1` (leitura streaming, sem carga total).
