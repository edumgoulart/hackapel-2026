# HackaPel 2026 · Desafio Pelotas Resiliente

Repositório do time para o HackaPel 2026 (12 e 13 de dezembro). Comece por **[BRAINSTORM.md](BRAINSTORM.md)**: análise dos dados, ideias pontuadas pelos critérios da banca, pesquisa de contexto e escopo do protótipo.

## Estrutura

| Pasta/arquivo | O que tem |
|---|---|
| `BRAINSTORM.md` | Análise, ideias, recomendação e pitch |
| `HackaPel 2026 - Material de Apoio/` | Kit oficial: slides (PDF), planilhas do CNEFE, KML/KMZ e SHP |
| `dados_processados/pelotas.gpkg` | Todas as camadas limpas num GeoPackage (abre no QGIS) |
| `dados_processados/enderecos.parquet` | 191 mil endereços com **altitude do terreno** e flags (alagado 2024, mapa de risco, cotas, dique, microrregião) |
| `analise/preparar_dados.py` | Gera os dois arquivos acima a partir do kit |
| `analise/transcrever.py` | Transcreve vídeo/áudio para Markdown com Whisper |
| `analise/curva_nivel_domicilios.png` | Gráfico nível da água × domicílios, para o pitch |

## Como rodar

```bash
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt
```

Para **usar** os dados, não precisa rodar nada: `dados_processados/` já está no repositório.

```python
import pandas as pd
e = pd.read_parquet("dados_processados/enderecos.parquet")
casas = e[e.COD_ESPECI == "Domicílio particular"]
casas[casas.altitude_m <= 2.5]  # casas com terreno até 2,5 m
```

Para **regerar** os dados, é preciso o Modelo Digital de Terreno (1,4 GB), que não está no Git porque passa do limite do GitHub. Peça o arquivo para quem tem o kit original e coloque em `HackaPel 2026 - Material de Apoio/MDT - Modelo Digital de Terreno/`. Depois rode:

```bash
.venv/bin/python analise/preparar_dados.py
```

## Atenção

- **Repositório privado.** Os KML/KMZ originais do kit trazem nomes e telefones de cidadãos nos relatos. Nos `dados_processados` eles foram removidos. Não exibir esses dados no protótipo.
- Coordenadas em WGS 84 (EPSG:4326). Para medir distâncias, use SIRGAS 2000 / UTM 22S (EPSG:31982).
