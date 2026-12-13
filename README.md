# HackaPel 2026 · Desafio Pelotas Resiliente

Plataforma de monitoramento do nível d'água em Pelotas com **alerta preditivo**. Sensores nos canais, arroios e no São Gonçalo mandam o nível. A plataforma cruza essas leituras com chuva e vento de fontes públicas (ANA, Defesa Civil RS, Open-Meteo, METAR) e prevê se a água vai chegar nas casas em até 3 h (perigo) ou em até 12 h (atenção). O mapa mostra a área que a água deve pegar e quantas casas, escolas e postos de saúde ficam nela.

No caso real de 16/08/2026, no Arroio Pelotas, a plataforma teria dado o alerta às 08h55, cerca de 8 h antes da primeira notícia de estrago.

## Por onde começar

| Para ver | Onde |
|---|---|
| Os itens pedidos pela banca (objetivos, requisitos, uso de IA, wireframes, protótipos, pitch, softwares livres, SWOT, mockup) | [`entrega/`](entrega/LEIA-ME.md) |
| A plataforma (API + mapa): como rodar, regras de alerta, manchas de risco e rotas | [`plataforma/`](plataforma/README.md) |
| O hardware da estação de medição | [`HARDWARE_ESTACAO.md`](HARDWARE_ESTACAO.md) |
| A pesquisa de rios, sensores existentes, APIs públicas e casos reais | [`PESQUISA_RIOS_SENSORES.md`](PESQUISA_RIOS_SENSORES.md) |
| O vídeo do pitch (Remotion) | [`video/`](video/README.md) |
| Telas da plataforma para o pitch | [`prints_pitch/`](prints_pitch/) |
| A análise inicial dos dados do kit e as ideias pontuadas pelos critérios | [`BRAINSTORM.md`](BRAINSTORM.md) |

## Estrutura

| Pasta/arquivo | O que tem |
|---|---|
| `plataforma/app/` | API em FastAPI e o mapa (JavaScript sem etapa de build). A previsão está em `previsao.py` e `risco.py`, e as regras de alerta em `regras.py` |
| `plataforma/app/previsao_ia.py` | Modelo de IA (LightGBM) para a previsão, pronto para treinar quando houver histórico dos sensores. Ainda não está ligado à plataforma |
| `plataforma/scripts/` | Simulação de leituras, replay do evento de 16/08/2026 e geração das manchas de risco |
| `analise/` | Scripts de análise: preparação dos dados do kit, caso de 16/08, sugestão de onde pôr sensores, exposição por arroio |
| `HackaPel 2026 - Material de Apoio/` | Kit oficial: slides (PDF), planilhas do CNEFE, KML/KMZ e SHP |
| `dados_processados/pelotas.gpkg` | Todas as camadas limpas num GeoPackage (abre no QGIS) |
| `dados_processados/enderecos.parquet` | 191 mil endereços com **altitude do terreno** e flags (alagado 2024, mapa de risco, cotas, dique, microrregião) |

## Como rodar

Da raiz do repositório:

```bash
uv venv .venv && uv pip install --python .venv/bin/python fastapi "uvicorn[standard]" geopandas pyogrio shapely rasterio scipy
```

```bash
.venv/bin/uvicorn plataforma.app.main:app --port 8000
```

O mapa abre em http://localhost:8000 e a documentação da API em http://localhost:8000/docs. Para pôr dados no mapa e reproduzir o evento de 16/08, veja o [README da plataforma](plataforma/README.md).

As manchas de risco (a área que a água pega em cada nível) não estão no Git. Elas ficam em `plataforma/dados/manchas.sqlite` e são geradas a partir do Modelo Digital de Terreno de 1,4 GB, que passa do limite do GitHub. Sem elas, a plataforma funciona, mas o mapa não desenha as áreas alagadas. Para gerá-las, peça o MDT a quem tem o kit original, coloque em `HackaPel 2026 - Material de Apoio/MDT - Modelo Digital de Terreno/` e rode:

```bash
.venv/bin/python plataforma/scripts/gerar_manchas.py
```

## Dados

Para usar os dados processados, não precisa rodar nada: `dados_processados/` já está no repositório.

```python
import pandas as pd
e = pd.read_parquet("dados_processados/enderecos.parquet")
casas = e[e.COD_ESPECI == "Domicílio particular"]
casas[casas.altitude_m <= 2.5]  # casas com terreno até 2,5 m
```

Para regerar esses dados, também é preciso o MDT (ver acima). Instale tudo com `uv pip install --python .venv/bin/python -r requirements.txt` (inclui a transcrição com Whisper, que é opcional e pesada) e rode:

```bash
.venv/bin/python analise/preparar_dados.py
```

## Atenção

- **Dados pessoais.** Os KML/KMZ originais do kit trazem nomes e telefones de cidadãos nos relatos da enchente. Por isso o repositório é privado. Nos `dados_processados` esses dados foram removidos, e a plataforma não mostra nenhum deles.
- Coordenadas em WGS 84 (EPSG:4326). Para medir distâncias, use SIRGAS 2000 / UTM 22S (EPSG:31982).
