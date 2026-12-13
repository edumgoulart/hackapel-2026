# Plataforma: nível d'água em Pelotas (MVP)

Recebe leituras de nível dos sensores (ou do modelo de IA que lê o nível), guarda num banco SQLite, calcula médias e velocidade de subida, cruza com dados públicos (ANA e Open-Meteo) e gera alertas com o lugar de cada um. A lógica toda está na API; o mapa em `/` só desenha o que `GET /api/situacao` manda. O mapa não usa fundo em quadradinhos (tiles): é tudo vetor do OSM carregado uma vez e desenhado em canvas (`scripts/baixar_agua_osm.py`, `scripts/baixar_vias_osm.py`). No zoom, os nomes só aparecem ou somem por CSS, sem recriar camada. `scripts/gerar_relevo.py` gera um fundo de relevo em imagem, hoje fora do mapa.

## Rodar

Da raiz do repositório:

```bash
uv pip install --python .venv/bin/python fastapi "uvicorn[standard]" geopandas pyogrio shapely rasterio scipy
```

```bash
.venv/bin/uvicorn plataforma.app.main:app --port 8000
```

- Mapa: http://localhost:8000
- API e documentação interativa: http://localhost:8000/docs

Na primeira vez, o banco (`plataforma/dados/plataforma.db`) é criado com os sensores de `sensores_iniciais.json`. As posições dos sensores próprios são **provisórias**: dá para marcar novos no mapa (botão do alfinete, no canto de baixo) ou por `POST /api/sensores`. O curso d'água e a sub-bacia são achados automaticamente pelo ponto.

Para ter dados no mapa:

```bash
.venv/bin/python plataforma/scripts/simular.py --horas 72 --continuo 60   # tudo tranquilo; cheias se testam na aba Simular
```

```bash
.venv/bin/python plataforma/scripts/replay_16ago.py --intervalo 1
```

```bash
curl -X POST localhost:8000/api/coletas/publicas
```

- `simular.py`: 72 h de leituras falsas por hora para os sensores próprios. Os de `--alagado` já passaram 12 cm da cota das casas (área azul no mapa); os de `--evento` ficam a 10 cm da cota das casas subindo ~6 cm/h (chegam em ~2 h: perigo); os de `--atencao`, a 18–25 cm subindo ~4 cm/h (chegam em ~8 h: atenção). Com `--continuo 60`, manda uma leitura nova por minuto. Cada leitura leva o sinal NB-IoT e a bateria do aparelho.
- `replay_16ago.py`: reproduz, hora a hora, o **evento real** de 16/08/2026 na estação do Arroio Pelotas (ANA 88851000). O alerta sai às **08h55**. A primeira notícia de estrago foi às 17h36. Às 13h55 sai o alerta de que a estação parou de medir no meio da subida.
- `coletas/publicas`: puxa a ANA (Eclusa e Arroio Pelotas) e a chuva do Open-Meteo no ponto de cada sensor (7 dias passados e 3 de previsão). Para coletar sozinho: `COLETA_MIN=60` no ambiente.

## Como o modelo de IA manda o nível

`POST /api/leituras`:

```json
{
  "sensor_id": "santa-barbara",
  "fonte": "ia_camera",
  "leituras": [
    {"ts": "2026-12-12T14:00:00", "nivel_m": 0.82, "confianca": 0.93},
    {"ts": "2026-12-12T15:00:00", "nivel_m": 1.10, "confianca": 0.91, "chuva_mm": 4.2}
  ]
}
```

- `ts` em hora local de Pelotas. `nivel_m` na referência do sensor (cada sensor tem o seu zero; ver `referencia`).
- `fonte`: `sensor`, `ia_camera`, `ana` ou `simulado`. Mandar de novo a mesma `ts` e `fonte` substitui o valor.
- A resposta traz os alertas que abriram, escalaram ou fecharam com essas leituras.
- Se a variável `CHAVE_INGESTAO` estiver definida, toda rota de escrita exige o cabeçalho `X-Chave`.

## Mapa (front)

ES modules sem etapa de build, em `app/static/`:

| Arquivo | O quê |
|---|---|
| `js/config.js` | cores, estados, limites do mapa e a lista de camadas dos botões do topo |
| `js/api.js` | acesso à API; pedidos iguais ao mesmo tempo viram um só; manchas e camadas ficam em memória |
| `js/mapa/base.js` | mapa base vetorial (água, ruas, bairros, BRs, nomes) e setas das estações de vento |
| `js/mapa/sensores.js` | bola do sensor (cor do estado, onda, seta da tendência), rótulo de perto e cartão no hover |
| `js/mapa/manchas.js` | azul: o que já está alagado; vermelho/amarelo tracejado: a zona de aviso (o que a água ainda vai pegar até o pico previsto) |
| `js/mapa/tematicas.js`, `js/ui/chips.js` | camadas do topo; cada uma só é baixada na primeira vez que liga |
| `js/ui/avisos.js`, `js/ui/detalhe.js`, `js/ui/grafico.js` | painel "Alertas ativos" e o painel da estação: cartões Água, Vento, Tempo, Sensor e Quem a água pega |
| `js/ui/simular.js` | aba **Simular**: chove muito (numa bacia, na cidade toda ou no Quilombo), um canal sobe, a lagoa enche (com e sem dique) |
| `js/ui/rodape.js`, `js/ui/controles.js` | legenda, zoom, tela cheia e marcar sensor novo |
| `js/main.js` | junta tudo; atualiza a cada 10 s e pára com a aba escondida |

No celular (até 720 px) o painel vira uma gaveta embaixo.

## Manchas de risco (`scripts/gerar_manchas.py`, `app/risco.py`)

As manchas são **pré-calculadas** com o MDT LIDAR 2015 (reamostrado a 5 m) e ficam em `dados/manchas.sqlite`: para cada sensor e cada nível, a área alagada, quantas casas (CNEFE), escolas e unidades de saúde ela pega. O servidor só lê; o mapa baixa o polígono de um nível uma vez. **Esse arquivo não está no Git** (a pasta `dados/` é local), e o MDT de 1,4 GB também não: num clone novo, a plataforma roda sem as áreas alagadas até o script abaixo ser rodado com o MDT na pasta do kit. Rodar de novo quando mudar ou entrar sensor (≈ 30 min, ≈ 2,1 GB de RAM):

```bash
.venv/bin/python plataforma/scripts/gerar_manchas.py
```

- **Canal e arroio:** altura acima do fundo do canal mais próximo (até 500 m dele). Cada sensor representa até 1,5 km de canal para cada lado, contados seguindo o canal (não em linha reta), dividindo com o vizinho pelo caminho mais curto e sem passar para outra sub-bacia. A entrada é **quanto a água subiu acima do normal** (mediana de 7 dias), então não precisa saber o zero de cada sensor. Só conta área ligada ao canal. **Áreas baixas enchem aos poucos:** um terreno mais baixo que a borda por onde a água entra (ex.: o centro junto do Santa Bárbara, ~1 m abaixo do canal) não aparece cheio de uma vez quando a água passa a borda; molha primeiro o ponto mais fundo e fica cheio até a beira só 30 cm depois (`ENCHE_BURACO`). Na banheira pura, 10 cm a mais no canal punham 1.400 casas debaixo d'água.
- **São Gonçalo e lagoa:** "banheira" na cota da régua, só área ligada à água grande e fora do dique (camada do Decreto 7.072/2025). Conferido com 2024: fora do dique alagaram 100% das casas abaixo de 2,5 m.
- **Bacia inteira e cidade toda:** para a simulação e para o sensor que passa do limite do trecho dele. Todos os trechos com sensor de uma sub-bacia sobem juntos, sem divisão entre sensores (sem parede reta), até 500 m do canal como no sensor. Na chuva, os primeiros 20 cm de subida são a **margem baixa** (várzea do Arroio Pelotas, beiras de canal: o LIDAR não separa da água e ela já molha com vento e lagoa): a mancha e as casas contam só o que a água pega além dela. Os trechos de canal sem sensor (galerias do centro, linhas sobre a rua) ficam de fora: ali o fundo do LIDAR é o asfalto. O **limite** de cada sensor é o último nível em que a mancha dele ainda cabe no trecho; acima disso o mapa mostra a bacia.
- **Lagoa com e sem dique:** a mesma banheira para a cidade toda, com o dique de pé e se ele falhar.
- **Cota de inundação:** o primeiro nível em que a mancha pega 10 casas (no mínimo 0,3 m acima do normal no canal, 0,5 m na lagoa).
- **Estado, pela previsão (`app/previsao.py`):** o nível das próximas 12 h é o de agora + o ritmo atual (que perde metade da força a cada 6 h no canal e 24 h na lagoa) + a chuva prevista nas próximas 6 h (Open-Meteo no ponto). **Perigo** se a previsão passa da cota das casas em até 3 h (ou já passou); **atenção** se passa em até 12 h; normal no resto. No mapa: **azul** (a cor da água, mais transparente) é o que já está alagado (o nível de agora passou da cota); **vermelho/amarelo tracejado** é a zona de aviso, a mancha do pico previsto sem a parte azul. A legenda fica no rodapé. Tendência: subindo ou descendo a partir de 2 cm/h; abaixo disso, variação irrelevante. Sensor sem mancha usa a mesma previsão contra 1 m acima do normal. Os coeficientes de chuva são chutes a calibrar com o histórico.
- **Aba Simular** (botão no canto de cima à esquerda, ou Shift+D): para a banca. Escolhe o caso, arrasta, vê a água no mapa, quantas casas, escolas e postos ela pega e que alertas a plataforma daria. Na chuva há uma linha do tempo: a chuva cai, o pluviômetro de cada estação soma, o nível sobe (canal, lagoa ou arroio rural, este calibrado pelo 16/08/2026) e o vento sopra (só aparece nas estações da beira da lagoa). Usa `POST /api/situacao/simulada` e não grava nada.
- **Vento no mapa:** só no Trapiche, no Pontal da Barra e na estação da DC-RS na Colônia Z3, onde o vento represa a lagoa.
- **Limites:** LIDAR de 2015; profundidade igual ao longo do trecho; distância em linha reta até o canal. É uma estimativa para priorizar, não um mapa oficial.

## Regras de alerta (`app/regras.py`)

| Regra | Atenção | Alerta | Precisa calibrar? |
|---|---|---|---|
| `subida` | sobe ≥ 0,3 m/h | ≥ 0,6 m/h | não |
| `acima_normal` | ≥ 0,5 m acima da mediana de 7 dias | ≥ 1,0 m | não |
| `cota` | passou `nivel_atencao_m` | passou `nivel_alerta_m` | sim, por sensor |
| `sem_nivel` | sem nível por mais de 90 min (240 nas estações da ANA, que atrasam) | se parou com outro alerta aberto | não |
| `previsao` | ≥ 50 mm previstos em 24 h no ponto | ≥ 100 mm | não |

Cada sensor pode trocar seus limiares (`PATCH /api/sensores/{id}`). Um alerta fica aberto enquanto a condição durar e guarda o pior nível do episódio. O histórico fica em `GET /api/alertas?ativos=false`. Um laço roda as regras a cada 5 min com a hora real, para pegar sensor que ficou mudo.

## Rotas principais

| Rota | O quê |
|---|---|
| `GET /api/situacao` | tudo que o mapa precisa: cada sensor com estado (perigo, atenção, normal, sem dado), tendência e mancha, e a lista de avisos |
| `POST /api/situacao/simulada` | a mesma situação com números trocados (`{"sensores": {id: {nivel_m, variacao_cm_h, chuva_prev_mm, chuva_24h_mm, rajada_kmh, vento_kmh, dir_graus}}, "parametros": {...}}`); nada é gravado |
| `GET /api/cenarios`, `/api/cenarios/mancha?id=&cm=` | cenários da aba Simular (bacia, cidade toda, lagoa com e sem dique), com a curva e os sensores de cada um; polígono de um nível |
| `GET /api/manchas/{id}` e `/api/manchas/{id}/{nivel_cm}` | casas, escolas e saúde por nível; polígono de um nível; acima do limite do sensor, o da bacia. `?menos=N` tira a mancha do nível N (zona de aviso sem o que já alagou) |
| `GET /api/sensores/{id}/tempo` | Open-Meteo no ponto: umidade, temperatura, pressão, chance de chuva e rajadas de hoje e das próximas 24 h (guardado 20 min) |
| `GET /api/sensores/{id}/aparelho` | online/offline, sinal (dBm), bateria e leituras em 24 h |
| `GET /api/camadas/alagadas_2024`, `/cotas?ate_m=2\|4`, `/risco_2024`, `/saude`, `/escolas` | camadas em GeoJSON (escolas do kit + faculdades e ensino técnico do OpenStreetMap, `dados_processados/osm_faculdades.geojson`); 2024 e o mapa de risco ficaram sem botão no mapa (2024 vem só com a causa, sem nome nem relato) |
| `GET /api/sugestoes` | pontos sugeridos para sensor, com prioridade e motivo (`analise/sugestoes_sensores.md`); os 10 já estão cadastrados |
| `GET /api/sensores` | GeoJSON com estado (normal, atenção, alerta, sem dado) e resumo de cada sensor |
| `GET /api/sensores/{id}/serie?horas=48&agregacao=hora` | nível médio, mínimo e máximo e chuva por hora (ou `bruto`) |
| `GET /api/sensores/{id}/correlacao?dias=30` | correlação entre chuva e subida do nível por atraso (0 a 24 h): estima em quantas horas a chuva chega ao sensor |
| `GET /api/alertas` | alertas ativos com lugar (lat, lon, curso d'água, sub-bacia) |
| `POST /api/sensores`, `PATCH`, `DELETE` | gerenciar sensores |
| `GET /api/onde?lat=&lon=` | curso d'água mais próximo e sub-bacia de um ponto |
| `GET /api/camadas/cursos_dagua`, `/api/camadas/subbacias` | camadas do mapa em GeoJSON |
| `GET /api/vento/sensores` | vento agora em cada sensor: medido na estação a até 3 km (DC-RS, METAR) ou do modelo Open-Meteo no ponto |
| `GET /api/camadas/manchas_baixas` | manchas contínuas de casas até 1 m acima do curso d'água (sem quadriculado) |
| `GET /api/camadas/vias`, `/api/camadas/lugares` | BRs, avenidas e nomes de lugares (OSM) |
| `GET /api/camadas/ruas`, `/api/camadas/bairros`, `/api/camadas/regioes` | ruas da zona urbana (OSM), bairros e regiões administrativas (kit) |
| `GET /api/camadas/municipio` | contorno do município (IBGE); o mapa fica limitado a ele, com uma folga |
| `GET /api/camadas/agua`, `/api/camadas/rios_regiao` | água e rios do OSM numa caixa maior que o limite do mapa (`scripts/baixar_agua_osm.py`, com e sem `--rios`) |

## O que falta

- Ligar o modelo de IA da previsão. Ele já está escrito em `app/previsao_ia.py`: um LightGBM para todas as estações, que prevê a subida em 1, 3, 6 e 12 h (p10, p50 e p90) como correção da fórmula de `previsao.py`, e explica cada alerta. Falta histórico para treinar (hoje o banco só tem dezembro e o replay de 16/08) e guardar cada previsão de chuva do Open-Meteo sem sobrescrever. O topo do arquivo lista os passos.
- A rede estadual da Defesa Civil (API GraphQL): só aceita a consulta exata do site e tem limite de 15 pedidos por minuto (ver `PESQUISA_RIOS_SENSORES.md`, seção 2.4).
- Mandar o alerta para fora (WhatsApp, SMS, Defesa Civil). Hoje ele só aparece no mapa e na API.
- Calibrar as cotas de cada sensor com o SANEP e a Defesa Civil.
  
  
  
