# IMDb: modelagem dimensional e qualidade de dados

Projeto DE-16 — pipeline analítico reproduzível que transforma o snapshot público `title.basics` em um modelo estrela SQLite, valida a carga e publica um painel executivo local.

**Status:** aceito em 9 de dezembro de 2026. **Escopo:** estudo técnico em sandbox; não é serviço de produção.

## Visão do projeto

- **Entrada:** snapshot TSV compactado do IMDb Datasets.
- **Modelo:** fato de títulos, dimensões de título, ano, tipo e gênero, e ponte multivalorada.
- **Qualidade:** 11 testes automatizados, baseline versionado e verificação de chaves estrangeiras.
- **Entrega:** banco SQLite e dashboard HTML autocontido, sem JavaScript, CDN ou chamadas de rede.

## Fonte e integridade

| Propriedade | Valor |
|---|---|
| Dataset | [`title.basics.tsv.gz`](https://datasets.imdbws.com/title.basics.tsv.gz) |
| Coletado | 9 de dezembro de 2026, download direto |
| Conteúdo | 13.054.652 registros + 1 cabeçalho |
| SHA-256 do arquivo compactado | `65ef6978a1e7c06679ed38a255d624c8fc79e5116b575714dd02feba62431b4f` |
| Tamanho do arquivo | 231.892.762 bytes |
| Uso dos dados | Pessoal e não comercial, sujeito aos termos do IMDb Datasets |

O arquivo de origem não é versionado no Git. Para reproduzir a ingestão, baixe-o da fonte oficial e coloque-o em `data/raw/title.basics.tsv.gz`. O hash esperado e os detalhes da coleta estão em [`SOURCES.md`](SOURCES.md).

## Modelo dimensional

Granularidade: uma linha por título (`tconst`) na tabela fato.

| Tabela | Função | Chave |
|---|---|---|
| `fato_titulo` | Ano, tipo, duração e quantidade de gêneros por título | `tconst` |
| `dim_titulo` | Identificadores e atributos do título | `tconst` |
| `dim_ano` | Ano e década de lançamento | `ano` |
| `dim_tipo` | Tipo IMDb, como `movie` e `tvEpisode` | `tipo` |
| `dim_genero` | Catálogo de gêneros | `genero` |
| `ponte_titulo_genero` | Associa títulos a múltiplos gêneros | (`tconst`, `genero`) |

As dimensões usam SCD Tipo 1: a origem é um snapshot, sem versões históricas. Não há datas de vigência nem reconstrução de alterações que a fonte não fornece. O [dicionário](models/dicionario.md) e a [linhagem](models/linhagem.md) descrevem campos e regras.

## Resultados

Os números abaixo são calculados pelo gerador do painel a partir do banco local.

| Indicador | Resultado |
|---|---:|
| Títulos na fato | 13.054.652 |
| Associações título–gênero | 20.322.435 |
| Valores distintos: ano / tipo / gênero | 153 / 11 / 28 |
| Títulos sem ano informado | 1.491.790 |
| Órfãos nas chaves estrangeiras verificadas | 0 |
| Testes aprovados | 11 de 11 |
| SHA-256 do banco SQLite | `47ff24f4db59cfca3d16ceacb620ce0c1224763d01c5caee639a94806ac84df7` |

As categorias de gênero são multivaloradas: um título pode gerar mais de uma associação. Por isso, a soma por gênero não representa títulos distintos.

## Painel

O [dashboard executivo](painel/dashboard.html) organiza indicadores, distribuições, verificações e proveniência em um único arquivo. O layout adapta-se a telas estreitas e à impressão em PDF.

![Distribuição de títulos por década](painel/svg/decadas.svg)

![Distribuição de títulos por tipo](painel/svg/tipos.svg)

![Verificações automatizadas de qualidade](painel/svg/qualidade.svg)

As imagens acima são SVGs independentes, gerados junto com o painel. Para reconstruir as saídas depois de preparar o banco, use o comando de geração na seção seguinte.

## Reprodução

Requisitos: Windows/PowerShell, `uv`, Python 3.12 e o arquivo-fonte no caminho indicado acima. Os comandos fixam Python 3.12 porque o Python 3.14 desta máquina é bloqueado pela política Enterprise/WDAC.

```powershell
# Recria data/processed/analytics.db a partir do arquivo local.
uv run --no-project --python 3.12 python scripts/ingest.py

# Executa a bateria determinística.
uv run --no-project --python 3.12 python -m unittest tests.test_f1

# Recalcula métricas e regenera o dashboard e os SVGs.
uv run --no-project --python 3.12 python painel/gerar_painel.py
```

**Atenção:** a ingestão substitui `data/processed/analytics.db`. Faça cópia do banco local antes de executá-la se precisar preservar outra versão. Os diretórios `data/` são locais e não fazem parte do repositório.

## Verificações

A bateria usa `unittest` da biblioteca padrão e os valores esperados de [`tests/fixtures/baseline.json`](tests/fixtures/baseline.json).

| Teste | Garantia verificada |
|---|---|
| `test_01_row_count_fact` | Contagem da fato igual ao baseline |
| `test_02_dim_counts` | Contagens das tabelas dimensionais |
| `test_03_pk_unicidade` | Chaves primárias sem duplicatas |
| `test_04_not_null` | Campos obrigatórios preenchidos |
| `test_05_fk_integridade` | Integridade das referências |
| `test_06_reconciliacao_baseline` | Agregados reconciliados com o baseline |
| `test_07_schema_change_negativo` | Rejeição de linha fora do schema |
| `test_08_determinismo` | Reingestões com hashes idênticos |
| `test_09_fixture_ponte` | Relação título–gênero na fixture |
| `test_10_fixture_nulos` | Conversão de `\N` para `NULL` e gênero ausente |
| `test_11_aspas_preservadas` | Preservação de aspas no TSV |

## Pipeline e estrutura

```mermaid
flowchart LR
    A["Snapshot IMDb"] --> B["Ingestão determinística"]
    B --> C["Modelo estrela SQLite"]
    C --> D["Testes e baseline"]
    D --> E["Dashboard offline"]
```

| Caminho | Conteúdo |
|---|---|
| `scripts/` | Ingestão e cálculo de hashes |
| `models/` | Schema SQL, dicionário e linhagem |
| `tests/` | Testes, fixtures e baseline |
| `painel/` | Gerador, métricas e dashboard |
| `data/` | Dataset e banco locais, ignorados pelo Git |
| `SOURCES.md` | Proveniência e integridade do dataset |

## Limitações e licenças

O snapshot é estático e não fornece histórico de alterações; não há SCD Tipo 2 nem garantia de cobertura universal. Os resultados descrevem apenas este arquivo-fonte e este modelo.

**Código:** licença MIT; consulte [`LICENSE`](LICENSE). **Dados:** a licença do código não se estende ao IMDb. O uso do dataset permanece sujeito aos termos próprios do IMDb Datasets, incluindo a restrição de uso pessoal e não comercial. O arquivo de origem não é incluído neste repositório; consulte os termos atuais antes de qualquer redistribuição.

## Histórico publicado

| Commit | Alteração |
|---|---|
| `9cab6da` | README técnico e painel com rótulos corrigidos |
| `7a31d74` | Comandos do README fixados em Python 3.12 |
| `2530cf6` | Fundo branco dos SVGs e valores completos nas barras |
