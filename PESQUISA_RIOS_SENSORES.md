# Pivô: arroios sem sensor, nível, vento e chuva · pesquisa de dados

> Documento de trabalho do time, 12/12/2026. Motivo do pivô: os mentores disseram que vários rios e arroios de Pelotas não têm sensor e que os dados do kit têm muito mais do que exploramos. Aqui estão: (1) o que achamos a mais no kit, (2) os sensores que já existem e a lacuna, (3) como a água chega na cidade e o papel do vento, (4) APIs que dá para usar hoje, (5) sensores baratos e como estimar risco onde não há sensor, (6) o que isso muda no projeto, (7) casos reais e quanto antes dava para avisar.
>
> **Testado** = chamamos a API hoje e ela respondeu. O resto vem das fontes citadas.

## 0. Resumo em 30 segundos

1. **O kit escondia uma camada inteira de risco.** Cruzando o MDT LIDAR com os 83 canais oficiais da Prefeitura, achamos **entre 9,6 mil e 14,8 mil domicílios a até 1 m acima do fundo de um canal ou arroio, fora do mapa de risco de 2024 e que não alagaram** (seção 1.1). A métrica bate com 2024: 43% das casas que alagaram fora do mapa de risco estão nessa faixa, contra 16% da cidade.
2. **Pelotas tem dois tipos de cheia** (seção 3). A da lagoa e do São Gonçalo é lenta (dias de aviso) e já é bem medida e prevista (FURG, Defesa Civil, ANA). **A dos canais e arroios é rápida (horas) e não tem nenhum sensor funcionando** onde estão essas casas: Pepino, Santa Bárbara, Arroio Pelotas urbano e Fragata (seção 2.3).
3. **O vento decide o nível na margem de Pelotas** (E/SE empilha água; a virada para S derruba ~80 cm num dia) e **o vendaval derruba a energia das 8 casas de bombas**, que já alagou a cidade em 1990 e 1997 (seções 3.3 e 3.4).
4. **Dá para montar o protótipo com dados reais hoje:** a rede estadual tem uma **API aberta com nível, chuva e vento de 130 estações a cada 5 min** (seção 2.4), além de FURG, CEMADEN, GloFAS e Open-Meteo (seção 4).
5. **Sensor barato existe e o dinheiro também:** um nó custa R$ 600–1.200 contra ~R$ 161 mil de uma estação oficial, e Pelotas recebeu R$ 300 mil do FUNDEC que podem ir para sensores (seção 5). O que falha no Brasil é a manutenção, então o produto precisa vir com dono e painel de saúde dos sensores.
6. **Casos reais mostram quanto antes dava para avisar** (seção 7). Nas 4 maiores chuvas de 2024 a 2026, a previsão já mostrava o perigo **5 dias antes**, e o alerta oficial saiu 1 a 2 dias antes, sem dizer qual arroio (em ago/2026, ele só valia a partir do dia seguinte ao início da chuva). Em 16/08/2026, o Arroio Pelotas subiu **3 m em 4 h** numa estação pública, ~10 h antes das pontes caírem. Nas pancadas de minutos, nenhum modelo avisa: aí valem radar, pluviômetro e bombas.

## 1. O que os dados do kit ainda escondiam

### 1.1 O MDT mostra quem está baixo em relação a cada canal e arroio, não só à lagoa

Até agora usamos o Modelo Digital de Terreno (LIDAR 50 cm, 2015) só para a altitude absoluta de cada casa, que serve para a cheia da lagoa e do São Gonçalo. Mas o mesmo MDT permite medir **quantos metros cada casa está acima do canal ou arroio mais próximo**. É uma aproximação do HAND (*Height Above Nearest Drainage*), a métrica padrão para mapear risco de enxurrada e transbordamento.

Como fizemos ([`analise/exposicao_arroios.py`](analise/exposicao_arroios.py)):
1. **Rede de drenagem:** os **83 canais de macrodrenagem oficiais da Prefeitura** (GeoPelotas, 141,7 km, com nome) e os arroios do OpenStreetMap que não duplicam um canal oficial.
2. **Fundo do canal:** cota mínima do MDT (reamostrado a 4 m) a cada 10 m de curso d'água.
3. **Para cada endereço do CNEFE:** curso d'água mais próximo (até 500 m) e altura do terreno acima do fundo dele. Também guardamos a sub-bacia oficial (7 sub-bacias do GeoPelotas).

Resultado para os 165.896 domicílios particulares, **sem contar a lagoa e o São Gonçalo** (que já têm régua):

| Altura acima do fundo do canal | Domicílios | Alagados em 2024 | Fora do mapa de risco de 2024 e não alagados | Piso conservador* |
|---|---|---|---|---|
| **até 1 m** | 26.144 | 6.015 | **14.835** | 9.583 |
| até 2 m | 57.723 | 8.683 | 33.567 | 28.571 |

\* *Piso:* em vez do fundo no ponto exato da linha, usamos o ponto mais baixo num raio de ~30 m. Isso cobre o caso de a linha oficial passar ao lado do fundo real do canal.

![Casas baixas em relação aos canais e arroios, e os sensores que existem](analise/mapa_arroios.png)

**Leitura:** entre **9,6 mil e 14,8 mil domicílios estão a até 1 m acima do fundo de um canal ou arroio urbano, ficaram fora do mapa de risco de 2024 e não alagaram**. A altitude mediana deles é de 13,6 m, então a lagoa não chega lá. O risco é **transbordamento de canal e arroio por chuva forte, ou por bomba parada** (seção 3.4), exatamente onde não há sensor de nível (seção 2). O mapa de risco de 2024 só olhou para a lagoa.

**Usamos 1 m como número principal.** Pelotas baixa é plana, então 2 m pega muita gente (35% dos domicílios) e fica difícil defender. Com 1 m são 16% dos domicílios.

**A métrica acerta o que aconteceu em 2024.** Dos 2.772 domicílios que **alagaram fora do mapa de risco** em 2024, **43% estão a até 1 m** de um canal ou arroio, contra 16% da cidade toda: quase 3 vezes mais. Ou seja, a altura sobre o canal já separa quem alagou longe da lagoa.

**Onde estão** (domicílios até 1 m acima do fundo, por sub-bacia oficial):

| Sub-bacia | Até 1 m | Alagados em 2024 | Fora do risco e não alagados | Onde (microrregiões) | Canais mais próximos |
|---|---|---|---|---|---|
| **Arroio Pepino** | 7.149 | 53 | **4.178** | Bom Jesus, Carpena, Jardim Europa, Dunas | Dunas – Arroio Pelotas, São Francisco de Paula |
| **Arroio Pelotas** | 4.451 | 350 | **4.013** | Vila Princesa, Santa Rita, Pestano | Canal da Vila Princesa, "região 8", Municipários |
| **Arroio Santa Bárbara** | 7.654 | 1.975 | **3.860** | Silveira, Sítio Floresta, Lindóia | Sítio Floresta, Vala Cond. Granada, Lindóia |
| **Arroio Fragata** | 2.470 | 35 | **2.021** | Fragata Sul, Verona | Vala Juvenal F. Silva |
| Laranjal | 4.376 | 3.558 | 763 | Balneário dos Prazeres | arroio sem nome |

Também ficam **a até 1 m de um canal e fora do mapa de risco 19 escolas e 7 estabelecimentos de saúde** (a até 2 m: 41 e 22).

**Conferimos se os canais oficiais batem com o relevo.** Ao longo de cada canal, comparamos o fundo com o terreno em volta:
- **Bem alinhados:** em 88% dos pontos dos canais oficiais, o fundo achado na linha fica a menos de 0,5 m do ponto mais baixo num raio de ~30 m (mediana 0,06 m). No OSM são 82%.
- **Canais largos com água** (Arroio Pelotas, Santa Bárbara, Canal Auxiliar do dique): o LIDAR mede a lâmina d'água de 2015, não o fundo. Para alagamento isso não atrapalha, porque o que importa é a altura da casa acima da água.
- **Linhas que passam ao lado do canal real** (mais de 40% dos pontos com desvio acima de 0,5 m): Vala e Drenagem do Condomínio Granada, Drenagem Tuiutu, Leopoldo Brod, Residencial 25 de Julho, "região 8", Germani – Leste e Oeste, Canal Sanga Funda, Ceval–Mauá, Canal Verona 2 e Canal da Av. Francisco Caruccio. Os números perto desses canais são os menos firmes; o piso conservador já desconta isso.

**Cuidados (dizer isso se a banca perguntar):**
- É distância em linha reta até o canal, não o caminho real da água. O próximo passo é um HAND completo, com direção de escoamento, que o MDT permite.
- MDT de 2015: aterros, obras e canais posteriores não aparecem.
- A altura sobre o canal **não é a probabilidade de alagar**. Ela diz quem fica embaixo d'água **se** o canal subir 1 m. Quanto e quando o canal sobe depende de chuva, do nível do São Gonçalo e das bombas: é isso que os sensores vão medir.
- Parte dos alagamentos de 2024 veio do **retorno pelo esgoto**, que esta conta não pega (ver 1.2).

### 1.2 Os relatos de campo de 2024 já apontam para a drenagem urbana

O campo de descrição dos 31 polígonos de áreas alagadas (`Dados Enchente 2024.kmz`) traz a causa de cada alagamento:
- **Retorno pelo esgoto** quando o São Gonçalo sobe: Balsa, Rua Carlos Bordini, Barão de Cerro Largo / Visconde do Rio Grande, Rua Torres Homem, Francisco Lima, Nossa Senhora Aparecida. O relato da Balsa diz que, com o terreno na altura do canal, a chuva somada ao canal alto saturou o esgoto.
- **Canal irregular e saneamento**: Rua Mário Meneghetti.
- **Banhado e canal atrás das casas, perto do dique**: Estrada do Engenho, Vila da Palha, Campo do Osório, Rua Tobias Aguiar.
- **Chuva e drenagem longe da lagoa**: polígono em Três Vendas / Vila Peres com terreno mediano de 19 m.

Ou seja, o dado que falta não é só o nível da lagoa: é o **nível dentro dos canais de drenagem** (Santa Bárbara, Pepino) e nos arroios, que depende de **chuva local + nível do São Gonçalo + bombas e comportas**.

### 1.3 O que mais vale olhar no kit

- **Mapa de risco de 07/05/2024** (no KMZ): tem dois níveis, "Evacuação Imediata" (20 polígonos) e "Alerta" (2). Já está em `pelotas.gpkg`.
- **Cotas do Decreto 7.072/2025**: o campo `Local` diz se a área está dentro ou fora do dique, o que permite separar o que depende das casas de bombas.
- **Os slides da Defesa Civil** citam o **CPMet/UFPel** (Centro de Pesquisas e Previsões Meteorológicas) no programa interinstitucional "Pelotas Sem Risco: Cidade Resiliente", que reúne 10 projetos. É um parceiro natural para dados de chuva e vento e para validar o modelo.
- **O kit não tem código de setor censitário**, mas dá para cruzar os endereços com a malha de setores do Censo 2022 e trazer população, idade e renda por quadra. Isso melhora a prioridade por vulnerabilidade.
- **Perguntar ao representante do time** se a plataforma do evento tem documentos além do kit: na abertura, a organização disse que o material ia estar "lá dentro, junto com alguns outros documentos".

⚠️ **LGPD**: um relato em `dados_processados/pelotas.gpkg` (camada `areas_alagadas_2024`) ainda tem parte do nome de um morador e um endereço com número. A limpeza do `preparar_dados.py` não pegou esses casos.

## 2. Sensores que já existem e a lacuna

Inventário completo, com coordenadas, em [`dados_processados/sensores_pelotas.csv`](dados_processados/sensores_pelotas.csv) (44 sensores num raio de ~60 km). Tudo conferido em 12/12/2026.

### 2.1 O que está medindo agora em Pelotas

| Sensor | Operador | Mede | Onde | Como acessar |
|---|---|---|---|---|
| **Colônia Z3** (DCRS-00039) | Defesa Civil RS | nível, chuva, vento | Lagoa dos Patos | **API da rede estadual** (2.4) ✅ |
| **Eclusa** (DCRS-00063 e SEMA 88690050) | Defesa Civil RS e SEMA | nível, chuva, vento | Canal São Gonçalo, divisa com Capão do Leão | API estadual ✅ e ANA |
| **Arroio Pelotas** (DCRS-00062) | Defesa Civil RS | nível, chuva, vento | **zona rural, ~20 km ao norte do centro** | API estadual ✅ |
| **Laranjal** (FURG `sensor_7`) | FURG / Portos RS | nível a cada 30 min | trapiche do Laranjal | API não oficial ✅ |
| **5 pluviômetros** | CEMADEN | chuva | Centro, Areal, Fragata, Sinott, Colônia Z3 | JSON do mapa ✅ (coordenadas em `311_24.json`) |
| **A887 Capão do Leão** | INMET | chuva, vento | Embrapa / UFPel | portal; a API pede token |
| **Aeroporto (SBPK)** | DECEA | vento | Aeroporto | METAR ✅ |

### 2.2 O que existe, mas está parado ou fechado

- **Porto de Pelotas** (ANA 88810100, Prefeitura): é onde se lê a régua oficial da cheia, mas o sensor automático **só tem dados de 10/05 a 07/10/2024**. Hoje o nível oficial é uma **régua manual do SANEP**.
- **CEMADEN no Arroio Pelotas** (431440709H, perto da ponte da Av. Adolfo Fetter): cadastrado, **sem leitura** (nível nulo).
- **HidroSens/UFPel no Arroio Pelotas**: o endereço do painel **não existe mais**. O painel da Estação Laranjal pede login. Os canais públicos deles no ThingSpeak (São Gonçalo e Laranjal) **pararam em 2024**.
- **GPHidro/UFPel**: 10 pluviógrafos e 2 estações de nível nos afluentes do Arroio Pelotas, **sem acesso público**.
- **Réguas convencionais do SGB/ANA** (Arroio Pelotas, Fragata em Passo dos Carros, Laranjal): um observador lê e a série sai com **~6 meses de atraso**. Servem para calibrar, não para alertar.
- **ClimaRS** (Estado): **não tem nenhuma estação para Pelotas**.

### 2.3 A lacuna por curso d'água

| Curso d'água | Sensor de nível em tempo real | Domicílios até 1 m acima (fora do mapa de risco, seção 1.1) |
|---|---|---|
| **Canais da bacia do Pepino** (Dunas, São Francisco de Paula, Pepino) | **Nenhum, nunca teve** | **4.178** |
| **Arroio Pelotas, curso baixo** (Vila Princesa, Santa Rita, Pestano, charqueadas, Adolfo Fetter) | **Nenhum público funcionando**: o DCRS mede 20 km acima | **4.013** |
| **Arroio Santa Bárbara** e canais (barragem de 1968, dique dos anos 60) | **Nenhum, nunca teve** | **3.860** |
| **Arroio Fragata / Moreira** | **Nenhum em tempo real**: só a régua rural de Passo dos Carros | **2.021** |
| **Canal São Gonçalo, trecho urbano** (Porto, Anglo, Pontal da Barra) | **Nenhum automático**: o do Porto parou em 2024; a Eclusa fica 5 km acima | (régua manual) |
| **Casas de bombas do SANEP** (8 estações) | **Sem telemetria pública** de nível do poço nem de energia | protege toda a cidade baixa |
| Arroios Quilombo e Corrientes (zona rural) | Nenhum | estradas e pontes da Colônia |
| Lagoa dos Patos (Z3, Laranjal) | **Coberta**: DCRS, FURG, ANA | 763 |

**Resumo:** a lagoa e o São Gonçalo na Eclusa são bem medidos. **Onde estão as casas mais baixas em relação aos canais (Pepino, Santa Bárbara, Arroio Pelotas urbano, Fragata), não há nenhum sensor de nível funcionando.**

### 2.4 A rede estadual tem API aberta (a melhor descoberta desta parte)

O mapa da rede hidrometeorológica da Defesa Civil RS ([site](https://redehidrometeorologica.defesacivil.rs.gov.br/Mapa)) é alimentado por uma **API GraphQL sem chave**. **Uma chamada devolve as 130 estações** com nível, chuva (5 min a 7 dias), vento (velocidade, rajada e direção), temperatura, umidade e pressão, atualizados a cada 5 min. Também tem histórico de até 3 meses por estação.

- O servidor só aceita **o texto exato da consulta que o site usa** (copiamos do JavaScript do site). Qualquer mudança devolve `QUERY_NOT_ALLOWED`.
- **Não tem licença declarada.** Para o hackathon dá para usar; para produto, pedir à Defesa Civil o "guia da API" e uma autorização.
- Exemplo de hoje, 17h50: Colônia Z3 com nível 0,46 m e vento médio de 36 km/h de NE; Eclusa com 0,67 m e 30 km/h.

### 2.5 Onde pôr os primeiros sensores

| # | Ponto | Coordenada (aprox.) | Por quê |
|---|---|---|---|
| 1 | **Canal São Gonçalo no Porto** | -31,782 / -52,333 | Reativar o sensor da Prefeitura. É a régua oficial da cheia (3,13 m em 2024) e a base do "régua → rua" |
| 2 | **Arroio Pelotas na ponte da Av. Adolfo Fetter** | -31,753 / -52,287 | Reativar o CEMADEN. Bairros que alagaram em 2024, acesso ao Laranjal, remanso e fluxo invertido na foz |
| 3 | **Canais da bacia do Pepino** (Dunas e São Francisco de Paula) | a definir com o SANEP | A sub-bacia com mais casas baixas fora do mapa de risco (4,2 mil) |
| 4 | **Arroio Santa Bárbara**: acima da barragem e no canal junto à casa de bombas | a definir | Área densa, histórico de mortes (1956) e de extravasamento (2004), nunca medido |
| 5 | **Casas de bombas do SANEP**: nível do poço e energia | 8 estações | Barato e é o dado operacional que mais pesa: bomba sem luz alagou a cidade em 1990 e 1997 |
| 6 | **Arroio Fragata** (entrada do bairro) e telemetria na régua de Passo dos Carros | -31,714 / -52,477 (régua) | 2 mil casas baixas no Fragata Sul; tempo de concentração de ~13 h dá antecedência |
| 7 | **Pontal da Barra / foz do São Gonçalo** | -31,786 / -52,228 | Dique incompleto e casa de bombas provisória (Wolff e Duarte, 2025) |
| 8 | Arroios Quilombo e Corrientes (zona rural) | a definir | Avisam antes da cheia do Arroio Pelotas e mostram estradas da Colônia que vão ficar isoladas |

⚠️ **Cada sensor tem seu zero.** Na Eclusa, o DCRS marca 0,67 m e a SEMA 1,03 m no mesmo ponto. No Laranjal, a FURG marca 15,9 cm e a Z3 45 cm. Nos arroios, o DCRS dá valores de 14 a 40 m, que parecem cota altimétrica. **O protótipo precisa de uma tabela de calibração por estação**, amarrada no MDT.

## 3. Como a água chega em Pelotas e o papel do vento

> Números conferidos nas fontes citadas no fim da seção. O que leva **(inf.)** é inferência nossa.

### 3.1 Dois regimes de cheia, com antecedências muito diferentes

| Regime | De onde vem | Antecedência | Quem já mede e prevê | Lacuna |
|---|---|---|---|---|
| **Lagoa e Canal São Gonçalo** | Cheia do Guaíba e do Camaquã pela Lagoa dos Patos; Lagoa Mirim e Piratini pelo São Gonçalo; vento; Barra de Rio Grande | **Dias**. Em 2024, o pico do Guaíba (05/05) chegou ao Laranjal em 12/05 | FURG/CIEX (gêmeo digital, previsão de 5 dias com erro médio de 14 cm em Pelotas), Defesa Civil RS (Z3, Eclusa), ANA, Sensemet do Estado | Pouca: **integrar, não duplicar** |
| **Arroios e drenagem urbana** | Chuva local forte, somada ao São Gonçalo alto que trava a saída da água e a bombas paradas | **Horas** (o Fragata tem tempo de concentração de ~13 h; os canais urbanos, menos) | Quase ninguém (seção 2) | **É aqui que está a lacuna** |

### 3.2 Os cursos d'água que importam

| Curso | Área da bacia | O que alaga em Pelotas | Tipo de cheia | Histórico |
|---|---|---|---|---|
| **Arroio Pelotas** | ~900 km², nasce na Serra dos Tapes (Canguçu) | Charqueadas, Av. Adolfo Fetter, acesso ao Laranjal, Recanto de Portugal | **Mista**: enxurrada no alto curso e remanso no baixo curso com a lagoa alta | Subiu 12 m em jan/2009 (não confirmado em fonte primária); "zona vermelha" em 2024; **pontes e Museu Gruppelli em ago/2026** (seção 7) |
| **Arroio Santa Bárbara** (canalizado) | ~110 km², barragem de 1968 e canal de ~7 km | Vila Farroupilha, Vila Castilhos, Rodoviária, Guabiroba, Simões Lopes | Rápida, somada ao remanso do São Gonçalo | **1956: 13 mortos**. 2004: a barragem extravasou, 22 bairros e ~900 desabrigados. Mai/2024: Vila Farroupilha alagada |
| **Arroio Moreira / Fragata** | ~222 km², nasce em Morro Redondo | Fragata; captação da ETA Moreira | Rápida (pico de projeto 157 m³/s) | 2009: rompeu a ponte da BR-116 e a casa de bombas da ETA ficou submersa |
| **Canal do Pepino** | ~16 km², urbano, com casa de bombas | N. Sra. de Fátima, zona sul, Areal | Rápida (drenagem) | Transbordou em 1956, 1959 e 1997 |
| **Arroio Quilombo** (afluente do Pelotas) | rural | Colônia (Gruppelli, Triunfo, Santa Silvana) | Rápida | **17/08/2026: transbordou e derrubou pontes** |
| Corrientes, Turuçu, Contagem | 200–900 km², rurais | Zona rural e BR-116 | Rápida | 1998: a enxurrada cortou a BR-116 em Turuçu |
| Bacia do Laranjal | ~50 km² | Laranjal (diques Nova Prata e Valverde) | Lagoa + chuva | Dique "precário" (FURG, 2025) |

### 3.3 O vento: por que ele importa tanto em Pelotas

- **Gangorra da Lagoa dos Patos.** A lagoa "balança" em torno de Arambaré. Vento NE levanta o sul da lagoa e baixa o norte; vento SW faz o contrário. Com vento fraco, de 4 m/s, a diferença entre as pontas já chega a 8 cm. O desnível cresce com o quadrado da velocidade, então um vento de 15 m/s daria algo da ordem de 1 m (inf.).
- **Na margem de Pelotas** (previsões do CIEX/FURG de 2025, referência Imbituba, cota de inundação de Pelotas = **2,30 m**):
  - **E/SE** empilha água na margem oeste, que é a de Pelotas: sobe.
  - **S/SW** segura a saída na Barra e sobe o estuário todo, ~+20 cm por dia.
  - **A virada para S derruba ~80 cm em menos de um dia.**
  - **W** dá o mínimo (a água vai para a margem leste); **E/NE** com o Guaíba baixando favorece a vazante.
  - A resposta leva **horas**.
- **Vento no São Gonçalo.** Em 1941 o vento levantou o canal 1,14 m acima do normal. Em 27/05/2024 o nível no Porto passou o do Laranjal por causa da descarga da Mirim somada a vento E/SE. Vento NE pode **inverter o fluxo** na foz do canal; já se mediu fluxo invertido também na foz do Arroio Pelotas.
- **A eclusa não segura cheia.** A barragem-eclusa do São Gonçalo (1977) só impede a água salgada de subir. Na cheia, ela fica aberta.
- **Hoje, 17h50:** a Defesa Civil RS mede vento médio de ~36 km/h de NE na Colônia Z3 e ~30 km/h na Eclusa (seção 2).

### 3.4 A cidade é um conjunto de pólderes: sem energia, a bomba para e a casa alaga

- Pelotas baixa é protegida por **diques** (o do São Gonçalo tem 7 km, é dos anos 1950 e hoje está desnivelado) e drenada por **8 estações de bombeamento**, em 4 subsistemas: **Santa Bárbara** (com o CURA-Fragata), **Zona Leste** (CURA-Areal e Baronesa), **Zona Sul (Pepino)** e **Laranjal**.
- **Os alagamentos de 1990 e 1997 vieram de bombas paradas por falta de luz.** O SGB (2025) diz que falha no bombeamento aumenta diretamente a população em risco.
- Isso **liga a cheia ao vendaval**, que foi a dor de 2026: o mesmo temporal que derruba a rede elétrica pode parar as bombas. Medir **nível do poço e energia de cada casa de bombas** é barato e é o dado operacional que mais pesa numa cheia.

### 3.5 A cheia de 2024 em Pelotas (régua do São Gonçalo)

| Data | Nível | O que aconteceu |
|---|---|---|
| 06/05 | Lagoa a 2,0 m | Z3 em alerta |
| 07/05 | 2,34 m (normal ~0,50 m) | Alerta para 13 localidades |
| 12/05 | **2,88 m** (igual a 1941) | Sensor do Laranjal destruído e réguas da ANA arrancadas |
| 16/05 | 3,02–3,03 m | Laranjal a 2,79 m |
| 26–27/05 | **3,06 m** (Prefeitura) / 3,13 m (régua do Porto) | **Recorde**, depois de 180 mm em 48 h e da descarga da Lagoa Mirim |

- Houve **pelo menos 6 dias** entre o alerta da Z3 e a chegada da água à cidade. Para a lagoa, o tempo de aviso existe.
- **O que alagou por arroio e drenagem, não pela lagoa:** charqueadas e Adolfo Fetter (Arroio Pelotas), Vila Farroupilha (Canal Santa Bárbara), a ponte do Arroio Sujo no acesso à Z3 (destruída) e o Laranjal, agravado pelo dique Nova Prata.
- **Setorização do SGB, mar/2025:** 11 setores de risco alto e muito alto, **todos de inundação**, com ~11,7 mil domicílios e ~46,7 mil pessoas. Em 2013 eram 6.050 domicílios. Os dados SIG estão abertos ([RIGeo](https://rigeo.sgb.gov.br/handle/doc/25531), ~464 MB).

### 3.6 O que vem pela frente

- **El Niño:** o CPC/NOAA (citado no Prepara RS de 11/06/2026) dá 97–99% de chance de El Niño até jan–mar/2027, com 63% de chance de ser muito forte. **Das 12 grandes cheias históricas de Pelotas, 75% foram em anos de El Niño.**
- **Pelotas não tem Plano Diretor de Drenagem Urbana.** O Prepara RS prevê para Pelotas estudos de bacias, diques e bombeamento, o Sistema Laranjal (R$ 42,85 mi), a rede de drenagem (R$ 11,6 mi), a Barragem Santa Bárbara (R$ 1,3 mi) e **manchas de inundação para tempos de retorno de 2 a 1000 anos** na plataforma Sensemet ([PDF](https://estado.rs.gov.br/upload/arquivos/202607/2026-07-03-dc-prepara-rs-pelotas-v4.pdf)). Vale pedir essas manchas à Defesa Civil.
- **Ordem de antecedência das variáveis:** vazão do Guaíba e do Camaquã (~7 dias) > nível e chuva na Mirim e no Piratini (1–3 dias, inf.) > previsão de vento (horas a 5 dias) > chuva local (horas).

⚠️ **Referências de nível:** a régua do Porto, o trapiche do Laranjal, Imbituba e Torres (8 cm de diferença) não batem entre si, e cada sensor tem seu zero (seção 2). Antes de comparar números, converter tudo para uma referência só e amarrar no MDT.

**Fontes principais:** [Wolff e Duarte, 2025](https://seer.ufrgs.br/index.php/revistaihgrgs/article/view/145526) (cheia de 2024 e diques); [Hansmann, 2013](https://wp.ufpel.edu.br/esa/files/2013/10/TCC-HENRIQUE-HANSMANN1.pdf) (12 cheias de 1941 a 2009); [Castelão e Möller, 2003](https://repositorio.furg.br/handle/1/2866) (vento na Lagoa); [Oliveira et al., 2019](https://www.mdpi.com/2073-4441/11/11/2209) (Mirim e São Gonçalo); [Fernandes et al., 2026](https://doi.org/10.3390/cli14020034) (gêmeo digital da Lagoa, FURG); [monitoramentolagoadospatos.com.br](https://monitoramentolagoadospatos.com.br) (boletins CIEX); [PMSB Pelotas 2024](https://sistema.pelotas.com.br/transparencia/arquivos/20241223%20REVISAO%20PMSB%20Pelotas%20compressed.pdf).

## 4. APIs de nível, vento, chuva e satélite para o protótipo

Todas as chamadas abaixo foram feitas em 12/12/2026. As marcadas com ✅ foram conferidas duas vezes.

| Fonte | O que dá | Acesso | Situação |
|---|---|---|---|
| **Rede estadual da Defesa Civil RS (GraphQL)** | **Nível, chuva e vento de 130 estações a cada 5 min**, incluindo Colônia Z3, Eclusa e Arroio Pelotas. Histórico de até 3 meses | Sem chave; só aceita o texto exato da consulta do site (seção 2.4) | ✅ **Melhor fonte única para o protótipo.** Sem licença declarada: pedir autorização |
| **ANA (`DadosHidrometeorologicos`)** | Nível e chuva das telemétricas (Z3, Eclusa/SEMA, Santa Isabel, Rio Grande) | XML sem chave | testado. Reserva da rede estadual |
| **Open-Meteo Forecast + Ensemble** | Vento a 10 m, rajada, direção e chuva por hora, 16 dias. O ensemble mostra a incerteza (82 membros). Para Pelotas, o modelo padrão é o ECMWF | Sem chave | testado. Hoje há 21 mm e rajada de 49 km/h previstos para 14/12 |
| **Open-Meteo Flood (GloFAS v4)** | **Vazão diária estimada em arroios sem sensor**, com previsão de 30 dias, 51 membros e histórico | Sem chave | ✅ **Arroio Pelotas** (célula -31,725 / -52,325): 87 m³/s em 28/04/2024 e **149 m³/s em 02/05/2024**. Também cobre Piratini e São Gonçalo |
| **Open-Meteo Archive (ERA5)** | Histórico horário de vento e chuva desde 1940 | Sem chave | testado. Entre 25/04 e 15/06/2024 foram 434 mm; o dia 27/04 teve vento de 35 km/h vindo do SSW |
| **Open-Meteo Marine** | Nível do mar (maré mais efeito de pressão) na Barra de Rio Grande | Sem chave | testado. Em maio de 2024 variou de -0,47 a +0,83 m. **Não cobre a Lagoa** |
| **FURG / Portos RS, `sensor_7` (Laranjal)** | Nível a cada 30 min (referencial de Imbituba) | API sem documentação | ✅ 15,9 às 17h de hoje. **Guarda só cerca de 10 dias**: é preciso gravar nós mesmos. Pedir autorização à FURG |
| **CEMADEN, JSON do mapa** | Chuva acumulada em 1 h a 96 h nos **5 pluviômetros de Pelotas**: Centro (7359), Areal (7360), Colônia Z3 (7361), Sinott (7362) e Fragata (7358), mais Capão do Leão (8916) | `resources.cemaden.gov.br/graficos/interativo/getJson2.php?uf=RS`, sem chave | ✅ Responde. As **coordenadas** estão em `resources.cemaden.gov.br/dados/311_24.json` (pluviômetros) e `327mi_24.json` (nível). A API oficial (SWS) pede token |
| **METAR/TAF de Pelotas (SBPK)** | Vento observado de hora em hora e previsão do aeroporto | `aviationweather.gov/api/data/metar?ids=SBPK&format=json` | testado. 16 kt de leste; o TAF prevê trovoada no dia 13. O de Rio Grande (SBRG) está sem dados |
| **INMET** | Estação automática **A887 Capão do Leão (Pelotas)** e avisos meteorológicos | Os avisos são abertos (exigem User-Agent de navegador). Os dados horários pedem token | testado. **Pelotas está em aviso de "Tempestade – Perigo" para 13 e 14/12** |
| **GFM Copernicus (WMS)** | Mancha de inundação observada por satélite radar (20 m) | WMS público, sem login | testado. **Detectou água sobre Pelotas** em 7 datas, de 29/04 a 16/06/2024. Serve para validar o mapa |
| **Sentinel-1** | Imagem de radar que enxerga através das nuvens | Conta gratuita para baixar | Passa sobre Pelotas a cada 12 dias; a próxima é por volta de 16/12 |
| RainViewer | Radar em tiles a cada 10 min | Sem chave | testado. **Só uso não comercial.** Zoom máximo 7 |
| GPM IMERG / CHIRPS | Chuva por satélite | Imagem aberta; dados pedem login gratuito | testado. Latência de 4 h a 7 dias |
| IOC `rig2` (Barra de Rio Grande) | Nível do mar por radar a cada 1 min | Sem chave | testado. Zero arbitrário |
| Copernicus EMS EMSR720 | Manchas oficiais de 2024 | Aberto | **Não cobre Pelotas**: todos os recortes são do Vale do Taquari |
| REDEMET, Google Flood Hub, Windy, tábua de maré da Marinha | — | Chave, aprovação ou bloqueio | Não dá para usar no hackathon |

**GloFAS é a melhor carta para "arroio sem sensor".** Ele estima a vazão do Arroio Pelotas e do Piratini por modelo, com previsão. Três cuidados:
- A coordenada precisa cair na célula do rio, não na ponte. As células certas já estão nas URLs abaixo.
- O GloFAS não representa a inversão de fluxo do São Gonçalo nem o empilhamento de água pelo vento.
- O valor absoluto não é confiável: use como **índice relativo**, comparando a vazão prevista com os percentis do próprio histórico ("hoje está no percentil 95").

**Chamadas prontas para o protótipo:**
```text
# vento, rajada, direção e chuva (centro e Laranjal), 16 dias
https://api.open-meteo.com/v1/forecast?latitude=-31.77,-31.76&longitude=-52.34,-52.22&hourly=wind_speed_10m,wind_gusts_10m,wind_direction_10m,precipitation&forecast_days=16&timezone=America/Sao_Paulo
# vazão GloFAS: Arroio Pelotas (2 células), Piratini, São Gonçalo
https://flood-api.open-meteo.com/v1/flood?latitude=-31.625,-31.725,-31.875,-31.775&longitude=-52.375,-52.325,-52.825,-52.325&daily=river_discharge,river_discharge_median,river_discharge_min,river_discharge_max&forecast_days=30&past_days=3
# histórico de vento e chuva no evento de 2024 (para calibrar)
https://archive-api.open-meteo.com/v1/archive?latitude=-31.77&longitude=-52.34&start_date=2024-04-25&end_date=2024-06-15&hourly=wind_speed_10m,wind_direction_10m,wind_gusts_10m,precipitation&timezone=America/Sao_Paulo&models=era5
# maré meteorológica na Barra
https://marine-api.open-meteo.com/v1/marine?latitude=-32.17&longitude=-52.08&hourly=sea_level_height_msl,wave_height&forecast_days=7&timezone=America/Sao_Paulo
# rede estadual: nível, chuva e vento de 130 estações (consulta exata copiada do site; ver seção 2.4)
POST https://redehidrometeorologica.defesacivil.rs.gov.br/graphql
# nível observado no Laranjal (FURG) e chuva CEMADEN
https://api-medidas-porto-7bni.onrender.com/dados/sensor_7
https://resources.cemaden.gov.br/graficos/interativo/getJson2.php?uf=RS
# avisos INMET (filtrar geocode 4314407; mandar User-Agent de navegador)
https://apiprevmet3.inmet.gov.br/avisos/ativos
# mancha de inundação observada (WMS, sem login)
https://ows.globalfloods.eu/glofas-ows/ows.py?service=WMS&version=1.3.0&request=GetMap&layers=gfm_observed_flood_extent_group_layer&styles=&crs=EPSG:3857&bbox=-5855405,-3763311,-5777482,-3697855&width=600&height=500&format=image/png&transparent=true&time=2024-06-04T00:00:00Z
```

**Licença:** o plano gratuito do Open-Meteo e o RainViewer servem só para uso não comercial. No hackathon está tudo liberado; um produto vendido precisa do plano pago do Open-Meteo (ou hospedar o Open-Meteo, que é código aberto).

**Visão de futuro (só para o pitch):** o **radar banda S do Estado em Pelotas** tem instalação prevista para até agosto de 2027 (o de Alegrete foi instalado em 23/11/2026). Outras peças futuras: radar DECEA de Canguçu via REDEMET, token do INMET e API oficial do CEMADEN, Sentinel-1 automático a cada 12 dias e Google Flood Hub.

## 5. Sensores de baixo custo e risco onde não há sensor

### 5.1 A UFPel já mede alguma coisa: são os parceiros naturais

- **HidroSens (Engenharia Hídrica, UFPel)**: desde out/2024 tem um **sensor ultrassônico no Arroio Pelotas**, com painel público no ThingsBoard ([notícia](https://ahoradosul.com.br/conteudos/2024/10/04/nivel-do-arroio-pelotas-passa-ser-monitorado/), [site](https://wp.ufpel.edu.br/hidrosens)). Também tem uma "Estação Laranjal" com radar e acompanha o São Gonçalo e a Lagoa.
  - ⚠️ A régua deles usa referência IBGE e fica cerca de 9 cm abaixo da régua da Prefeitura ([RadioCom](https://www.radiocom.org.br/noticia/hidrosens-permite-acompanhamento-em-tempo-real-dos-niveis-da-agua-em-pelotas/26882/)).
  - **Hoje o painel do sensor do Arroio Pelotas está fora do ar** (o endereço não existe mais) e o da Estação Laranjal pede login (seção 2.2). Perguntar ao laboratório se o sensor ainda mede: eles são o parceiro técnico mais óbvio.
- **GPHidro (Hidrologia e Modelagem, UFPel)**: tem **10 pluviógrafos automáticos** na bacia do Arroio Pelotas, 1 estação meteorológica na cabeceira e **2 estações de nível em afluentes** (ex.: Arroio Caneleira), com dados a cada 5–10 min ([rede](https://wp.ufpel.edu.br/hidrologiaemodelagemhidrologica/rede-de-monitoramento-hidrologico/)). Também publica as curvas IDF de chuva do RS, que servem para dizer "essa chuva é de quantos anos" ([IDF](https://wp.ufpel.edu.br/hidrologiaemodelagemhidrologica/coeficientes-da-equacao-idf-para-o-estado-do-rio-grande-do-sul/)).
- **Consequência para o pitch:** o Arroio Pelotas tem medição no alto curso (Defesa Civil RS e UFPel). Mas **os canais urbanos (Santa Bárbara, Pepino), o Fragata, a Barbuda e o Moreira não têm nada**, e é ali que estão os 9,6 a 14,8 mil domicílios da seção 1.1. A proposta é **juntar o que existe** (ANA, FURG, CEMADEN, HidroSens, GPHidro) **e preencher a lacuna dos canais urbanos**.

### 5.2 Hardware: quanto custa uma estação

| Opção | Custo | Precisão | Observação |
|---|---|---|---|
| **Ultrassom JSN-SR04T + ESP32 LoRa + painel solar** | **≈ R$ 600–1.200 por estação** (estimativa) | ~1,5% em laboratório | Barato, sem contato com a água. Tem zona cega de 25 cm e o feixe largo pode "ver" o pilar da ponte |
| Ultrassom MaxBotix MB7389 | ~US$ 100–115 o sensor | ±1% | Usado no FloodNet (Nova York) |
| Radar de baixo custo (Acconeer XM125) | ~US$ 50 o módulo | mm em testes | Precisão de radar, mas exige firmware próprio |
| Radar industrial (VEGAPULS C 11) | ~R$ 4–5 mil | ±5 mm | Padrão de mercado, imune a chuva e vento |
| Câmera + régua pintada + IA | R$ 300–800 por câmera | erro de 1–3 cm em estudo de 2,5 anos | Gera evidência visual; à noite precisa de infravermelho |
| **Estação telemétrica oficial (ANA)** | **≈ R$ 161 mil** cada, fora a manutenção | Oficial | O contrato do RS saiu por cerca de R$ 373 mil por estação em 2 anos, com operação |

Um nó barato custa de 100 a 250 vezes menos que uma estação oficial. Ele **complementa** a estação oficial como "sentinela", sem curva-chave nem selo de qualidade oficial.

**Telemetria:** LoRaWAN (no Brasil, plano AU915) e celular como segundo canal, com memória local. Um estudo da UFPel com gateway LoRa em Pelotas achou sombra de cobertura no Laranjal ([anais](https://anais-siiepe.ufpel.edu.br/2024/G5_06270.pdf)). Celular e nuvem caem em evento extremo, então **o nó precisa guardar os dados e reenviar depois**. A rede de satélite Swarm foi encerrada; não usar.

### 5.3 O que falha no Brasil é a manutenção, não o sensor

- **SEMA-RS**: em maio de 2024, 48 de 60 estações não transmitiam porque a manutenção tinha parado em 2023 ([A Pública](https://apublica.org/2024/05/maioria-das-estacoes-do-governo-do-rs-que-enviam-dados-de-chuva-em-tempo-real-nao-funciona/)).
- **Blumenau**: as 16 estações de 2009 estavam todas fora do ar em 2021 ([NSC](https://www.nsctotal.com.br/?p=5394776)).
- **Juiz de Fora**: mais da metade dos pluviômetros desativada em 2018.
- **Exemplos que funcionaram**: São Carlos/UFSCar (5 estações por R$ 14 mil, ligadas à central 24 h da Guarda Municipal), FloodNet em Nova York (de 87 para mais de 250 sensores, hardware aberto: [GitHub](https://github.com/floodsense/floodsense_sensor)) e Nepal (moradores operam os sensores).
- **Lição para o pitch:** o produto precisa vir com **dono operacional, manutenção paga e um painel que mostra qual sensor está fora do ar**. Isso vira o modelo de negócio (5.6).

### 5.4 Ciência cidadã: a régua pintada

- Pintar uma régua com QR code em pontes e muros. O morador manda a foto pelo WhatsApp e a IA lê o nível. Isso conversa com a dor do WhatsApp que a Defesa Civil já tem.
- **Validação:**
  1. O QR fixa o local.
  2. Checar o horário da foto e se ela foi tirada perto da régua.
  3. A IA lê a régua; um humano revisa por amostragem.
  4. Teste físico: o nível subiu sem chuva? Diverge do sensor vizinho?
  5. Exigir dois relatos que concordem.
- **Precedentes:**
  - CrowdHydrology: 16 mil leituras de 8 mil pessoas.
  - CrowdWater: ~70% dos usuários acertam a régua virtual sem treino.
  - Dados à Prova d'Água (Cemaden/FGV): pluviômetro de garrafa PET e app em mais de 20 municípios.

### 5.5 Como estimar risco num arroio sem sensor (cabe em 30 h)

Modelos grandes como o MGB-IPH (UFRGS) servem para bacias acima de ~1.000 km² e não têm API, então não servem para os canais urbanos. Proposta de **índice de risco por sub-bacia em 4 camadas**:

1. **Chuva → vazão**: SCS-CN com hidrograma unitário, a mesma lógica do HEC-HMS (~100 linhas de Python).
   - Entradas: área, tempo de concentração, uso do solo, chuva prevista ou observada (1/3/6/24 h) e chuva dos 3 dias anteriores (solo encharcado).
   - Fontes: Open-Meteo, CEMADEN e GPHidro.
   - Comparar com a IDF de Pelotas para saber o tempo de retorno da chuva.
2. **Remanso**: nível do São Gonçalo/Laranjal mais vento. Com o canal alto, a água dos arroios e da drenagem não sai e as comportas fecham. Ventos de quadrante sul represam a lagoa ([Karsburg et al.](https://files.abrhidro.org.br/Eventos/Trabalhos/27/PAP021592.pdf)).
3. **Calibrar e transferir**: ajustar os limiares com o sensor do HidroSens e o evento de 2024, depois levar para bacias vizinhas pela razão de áreas. Para o Arroio Pelotas, comparar também com o GloFAS (seção 4).
4. **Quem alaga**: a altura de cada casa acima do leito (seção 1.1). Em vez do HAND global de 30 m (GLO-30 HAND, aberto), usamos o MDT de 50 cm, que é muito mais fino.

**Saída:** um semáforo por sub-bacia com a **confiança explícita**: alta onde há sensor, baixa onde é estimado. E a lista de ruas e casas afetadas.

### 5.6 Onde colocar os primeiros sensores (critérios)

1. **Exposição a jusante**: casas, escolas e UBS (seção 1.1), setores de risco do SGB e manchas de 2024.
2. **Antecedência**: na saída de cada sub-bacia, antes das confluências, de modo que a água leve mais tempo para chegar do que a Defesa Civil leva para agir. Pôr um sensor no trecho baixo para captar o remanso do São Gonçalo.
3. **Instalação**: ponte pública, trecho reto, régua ao lado, mais de 3 m de altura contra vandalismo, sol para o painel.
4. **Sinal**: testar LoRa e celular no local antes de instalar.
5. **Manutenção**: acesso fácil e um "guardião" local (escola, NUPDEC, Agentes Mirins).

### 5.7 Dinheiro: existe agora

| Fonte | Detalhe |
|---|---|
| **FUNDEC / Prepara RS** | **Pelotas recebeu R$ 300 mil** (conferido na [lista do Estado](https://estado.rs.gov.br/autorizado-repasse-de-recurso-da-defesa-civil-para-138-municipios-gauchos-via-fundo-a-fundo)). A [Res. 008/2026](https://defesacivil.rs.gov.br/upload/arquivos/202607/10142352-resolucao-008-fundec.pdf) permite gastar em réguas, pluviômetros, sensores e sistemas de alerta. O prazo de execução é de cerca de 6 meses. **Perguntar à Defesa Civil se ainda há saldo** |
| **CNPq Chamada 27/2026 (SOS Clima / CT-HIDRO)** | R$ 2–5 mi por projeto. Exige consórcio de duas instituições de pesquisa e uma prefeitura. Cita redes de observação, alertas e coleta comunitária. **Prazo: 01/02/2027** ([edital](https://www.gov.br/cnpq/pt-br/chamadas/todas-as-chamadas/chamadas-2026/chamada-no-27-2026/Chamada_27_2026___Vulnerabilidades.pdf)) |
| **CPSI (Marco Legal das Startups)** | Contrato de teste de até R$ 1,6 mi; depois, fornecimento sem nova licitação |
| **BNDES** | Linha Cidades Resilientes e Fundo Clima |
| **Sensor como serviço** | A prefeitura paga por estação por mês, com manutenção e garantia de dado no ar. Ataca exatamente a falha de Blumenau e da SEMA |

**Frase para o pitch:** "Uma rede sentinela de 10 a 15 nós custa entre R$ 15 e 30 mil, menos de 10% do repasse do FUNDEC que Pelotas já recebeu."

## 6. O que isso muda no projeto

**A proposta em uma frase:** *um painel que junta os sensores que já existem, estima o risco dos canais e arroios que não têm sensor e mostra, casa por casa, quem fica embaixo d'água se o canal subir, com uma rede barata de sensores para fechar a lacuna.*

**O que entra no protótipo de 30 h:**
1. **Mapa de exposição aos canais** (seção 1.1): os domicílios baixos em relação a cada canal, por sub-bacia, com escolas e postos de saúde. Os dados já estão prontos em `exposicao_arroios.parquet`.
2. **Painel ao vivo** com a API da rede estadual (nível, chuva e vento da Z3, Eclusa e Arroio Pelotas), FURG no Laranjal, CEMADEN (chuva em 1 a 96 h) e a previsão de vento e chuva do Open-Meteo.
3. **Semáforo por sub-bacia** (seção 5.5): chuva prevista ou observada + nível do São Gonçalo + vento, com a **confiança explícita**: alta onde há sensor, baixa onde é estimativa.
4. **Simulador "e se o canal subir X m"**: escolhe a sub-bacia e um nível, e o mapa mostra as casas, escolas e UBS atingidas.
5. **Mapa da lacuna** com os sensores que existem, os parados e os 5 a 8 pontos prioritários para novos sensores (seção 2.5), com custo.

**O que fica para o pitch (não precisa funcionar):** a rede de nós baratos nos canais, a telemetria das casas de bombas (nível do poço e energia), a régua cidadã por WhatsApp e o modelo "sensor como serviço" pago com o FUNDEC.

**Perguntas para levar aos mentores e à Defesa Civil amanhã:**
- O SANEP tem telemetria das casas de bombas? Quem opera os canais Pepino e Santa Bárbara?
- A Defesa Civil autoriza o uso da API da rede estadual e tem o "guia da API"?
- Ainda há saldo dos R$ 300 mil do FUNDEC?
- Dá para conseguir as manchas de inundação do Sensemet (tempo de retorno de 2 a 1000 anos) e os dados SIG da setorização do SGB?
- O sensor do HidroSens no Arroio Pelotas ainda mede?
- Por que a estação estadual do Arroio Pelotas parou de mandar o nível às 11h40 de 16/08/2026? Ela fica acima ou abaixo da foz do Quilombo?

**Cuidado com o discurso:** não dizer que "o Arroio Pelotas não tem sensor" (tem, no alto curso). A frase certa é: **"onde estão as casas mais baixas em relação aos canais, não há nenhum sensor de nível funcionando"**.

## 7. Casos reais: quanto antes dava para avisar

> Linhas do tempo montadas com notícias da Prefeitura, avisos da Defesa Civil RS (DC-RS), Jornal do Comércio e artigos da Embrapa e da RBRH. As previsões são as que o modelo europeu (ECMWF) realmente fez antes de cada evento (Open-Meteo Previous Runs). Os níveis e chuvas vêm das estações da ANA e da DC-RS. **(inf.)** = inferência nossa.

### 7.1 Cheias de arroio e alagamentos em Pelotas, 2009–2026

| Data | Onde | O que aconteceu | Chuva | Alerta antes? |
|---|---|---|---|---|
| **16–18/08/2026** | Arroios Quilombo, Andrade e Pelotas (Colônia: Gruppelli, Triunfo, Rincão da Cruz) | Pontes caídas ou submersas, áreas ilhadas, UBSs e escolas rurais fechadas, Museu Gruppelli inundado. Decreto de emergência 7.231 | 111 mm em ~30 h; 152 mm em 3 dias | DC-RS: "Atenção" em 15/08 e ALERTA em 16/08, **mas os dois avisos só valiam a partir de 17/08, 00h**. A chuva forte começou em 16/08, às 07h |
| 20/08/2026 | Sanga das Três Vendas e drenagem (Fragata, Areal Fundos, Três Vendas, Lindóia) | Água dentro de casas em áreas de risco | **32 mm em 20 min** às 6h | Pelotas seguia em ALERTA desde 16/08 |
| 27–28/08/2026 | Arroios Pelotas, Andrade e Quilombo; canais urbanos | Mais de 400 casas atingidas por granizo nos Prazeres, estradas rurais intransitáveis | 95–125 mm em 24 h | Não verificado antes do granizo. Na atualização da DC-RS de 28/08, 12h (depois do granizo), Pelotas estava em "Atenção" |
| 21/09/2026 | Vendaval | Decreto de emergência 7.243 | **39 mm em 1 h** na Z3, rajada de 88 km/h | não verificado |
| jun/2026 | Encosta do Canal do Pepino (início da Av. JK, Porto) | 5 casas na margem do canal desabaram, sem vítimas; 7 imóveis demolidos em 31/07. A Prefeitura vai notificar quem mora a menos de 10,5 m do eixo de um canal | não informado | não se aplica |
| 12/02/2026 | Drenagem urbana (Fragata ao Areal, Bom Jesus, Dunas) | Tornado EF0 às 10h45, alagamentos, 15 escolas danificadas | **mais de 40 mm em meia hora** | DC-RS: alerta laranja às 08h10, válido até 11h. Foi emitido por causa de outra tempestade, que chegava mais cedo, mas também considerava esta |
| **09–10/12/2025** (ciclone) | Quilombo, Arroio Pelotas, arroio da captação da ETA Moreira, Dunas | **Mais de 1 m de água na UBS do Gruppelli**, 2 pontes arrastadas, ETA Moreira parada de madrugada, casas do Dunas atingidas. **A estação do Arroio Pelotas, instalada 18 dias antes, foi levada pela água.** Prejuízo acima de R$ 7,4 mi. Decreto 7.130 | ~120 mm em 24 h; 130 mm em 7 h no Quilombo; 257 mm em Canguçu (cabeceira) | DC-RS em 08/12, 12h31: 150 a 200 mm em 2 dias no Sul, até 120 mm/dia |
| 22–23/08/2025 | Drenagem urbana (Fernando Osório, Cohab Lindóia, Toussaint) | Um desabamento pontual | 110–131 mm (CEMADEN) | não verificado |
| 09–10/04/2025 | Canais urbanos (zona Norte, Laranjal) | Casas com lâmina d'água | até 105 mm | CEMADEN: risco moderado de madrugada |
| 27/03/2025 | Drenagem urbana (Porto) | Acúmulos pontuais; ruas normalizadas em ~1h30 | **52 mm em ~1 h** (casa de bombas Anglo) | não verificado |
| 11/02/2025 | Drenagem (Av. Bento Gonçalves, Vila Jacottet) | Casas invadidas pela água | **60 mm em ~50 min** | não mencionado |
| **22–24/05/2024** | **Canal Santa Bárbara**, com o São Gonçalo cheio (Vila Farroupilha, Ceval, Simões Lopes) | **25 famílias retiradas de barco** | 87–100 mm | DC-RS em 21/05, 21h42: 120–150 mm em 2 dias |
| 07–12/09/2023 | Quilombo, Monte Bonito | 8 famílias retiradas, 11 pontes interditadas | 125 mm em 48 h | previsão do ciclone divulgada |
| 28/04/2022 | Arroio Quilombo, barragem Santa Bárbara | Duas pontes romperam | mais de 150 mm na zona rural | não verificado |
| 30/10/2019 | Arroios da zona rural; Prazeres, Dunas e Laranjal | Arroios transbordaram, pontes interditadas, 4 escolas sem aula e 3 UBSs com expediente limitado | 55 mm da noite de 29 à manhã de 30/10; 347 mm no mês (média de 104) | não verificado |
| **28/01/2009** | Arroios Fragata, Teodósio e Pelotas | **Caiu a ponte da BR-116 sobre o Fragata**; um trem descarrilou e o maquinista morreu; 14 mortes na região | **329 mm em 3 h** na Embrapa Cascata | **Não**: o modelo previa menos de 5 mm |

**Dois fatos fortes:** o próprio aviso da DC-RS de 15/08/2026 fala em cheias em "arroios e pequenos rios (sem monitoramento)". E em nov/2025 o secretário de Defesa Civil de Pelotas disse que faltava uma estação na bacia do Santa Bárbara, que ele chamou de causa mais frequente das enchentes na cidade.

### 7.2 Caso 1: 16/08/2026, Arroio Pelotas e Quilombo (o melhor exemplo)

![16/08/2026: previsão e subida do arroio](analise/caso_16ago2026.png)

| Quando | O que aconteceu | Antecedência até o primeiro estrago |
|---|---|---|
| **11/08** | A previsão do ECMWF já dava **~51 mm para o dia 16** no alto do Arroio Pelotas. Todas as previsões seguintes mantiveram 46–56 mm | **~5 dias** |
| 15/08, ~11h | DC-RS publica o Aviso 13: Pelotas em "Atenção" (região toda), **mas para 17 e 18/08** | não cobria o dia 16 |
| 16/08 | DC-RS atualiza o aviso e passa Pelotas para ALERTA, ainda valendo só a partir de 17/08, 00h. O PDF dessa atualização só entrou no site em 17/08, às 17h17 | não cobria o dia 16 |
| 16/08, 07h | Chuva forte: 25,6 mm em 1 h na estação estadual do Arroio Pelotas | |
| **16/08, 07h20–11h40** | **O arroio sobe 3,1 m em 4h20 na estação**, mais de 1 m por hora no pior momento. Às 11h40 a estação para de mandar o nível para a ANA (a chuva continua chegando) | **~10 h** |
| 16/08, 17h36 | Prefeitura anuncia UBSs rurais fechadas por causa de pontes caídas | 0 (primeiro estrago noticiado) |
| 17/08, ~13h | Quilombo transbordado, Museu Gruppelli inundado | |
| 17–18/08 | Pico de vazão no trecho do Arroio Pelotas perto da cidade, segundo o modelo GloFAS **(inf.)** | |

**O que teria mudado:**
- **Dias antes:** um aviso de "atenção" para as sub-bacias do Arroio Pelotas e do Quilombo **4 dias antes da DC-RS, e para o dia certo** (o aviso oficial só valia a partir de 17/08, quando as pontes já tinham caído), com tempo para vistoriar pontes, avisar escolas e UBSs rurais e pôr máquinas perto.
- **Horas antes:** a subida do nível às 07h20 foi pública, numa API aberta, **~10 h antes do primeiro estrago noticiado e ~30 h antes do Gruppelli inundar**. Ninguém recebeu isso como alerta por estrada, ponte ou escola.
- **O limite:** o Quilombo, que transbordou, não tem sensor. E o único sensor de nível parou de mandar dado no meio da subida. **Precisa de redundância** (régua com câmera, segundo sensor).

### 7.3 Caso 2: ciclone de 09–10/12/2025

| Quando | O que aconteceu | Antecedência |
|---|---|---|
| **04/12** | O ECMWF previa **242 mm** no alto do Arroio Pelotas e 163 mm no centro para 09–10/12. As previsões seguintes ficaram entre 77 e 152 mm | **~5 dias** |
| 08/12, 12h31 | DC-RS: 150 a 200 mm em 2 dias no Sul (até 120 mm por dia) e "elevações bruscas em arroios" | ~1,5 dia |
| 09/12, tarde e noite | Pico da chuva: 130 mm em 7 h no Quilombo; 257 mm em Canguçu, na cabeceira | |
| **09/12, ~22h** | A estação da Eclusa já soma **56 mm desde o meio-dia** **(inf.: um alerta automático de 50 mm dispararia aqui)** | **~1,5 h** |
| 09/12, 23h27 | Casas do Dunas atingidas pela água | 0 |
| Madrugada de 10/12 | O arroio cobre a captação e a **ETA Moreira para** até as 8h. Na Eclusa, o São Gonçalo sobe 53 cm em 17 h com o vento do ciclone | |
| 11/12 | UBS do Gruppelli com mais de 1 m de água; 2 pontes arrastadas; **a estação do Arroio Pelotas foi levada pela água** | |

**O que teria mudado:** 5 dias de "atenção" pela previsão; um alerta automático por chuva observada ~1,5 h antes da água entrar no Dunas (mais cedo com pluviômetros no alto da bacia, onde choveu mais); e um sensor de nível na captação da ETA Moreira teria dado tempo de se preparar para a parada **(inf.)**. A perda da estação mostra que o sensor precisa ficar fora do alcance da água.

### 7.4 Caso 3: Vila Farroupilha, 22–24/05/2024 (canal Santa Bárbara)

| Quando | O que aconteceu | Antecedência |
|---|---|---|
| ~19/05 | O ECMWF previa **116 mm** para 22–24/05 no centro, e o São Gonçalo seguia cheio (3,02 m em 16/05) | **~4 dias** |
| 21/05, 21h42 | DC-RS: alerta de 120–150 mm em 2 dias | ~1 dia |
| 23/05, tarde | ~100 mm. A prefeita diz que o escoamento "está fluindo com muita eficiência", que as bombas despejam no canal Santa Bárbara e que a comunidade "pode ficar tranquila, porém em alerta". A casa de bombas do Pontal da Barra estava alagada | |
| 23/05, noite | Primeiros pedidos de socorro na Vila Farroupilha | 0 |
| 24/05, até 17h | 25 famílias retiradas, primeiro de caminhonete e depois **de barco** | |

**O que teria mudado:** é o cenário de **remanso** da seção 3: chuva forte com o São Gonçalo alto, o canal não escoa. A combinação "chuva prevista > 100 mm + São Gonçalo alto" já marcava a sub-bacia do Santa Bárbara dias antes. Um sensor de nível no canal e o estado das bombas mostrariam, **horas antes dos pedidos de socorro**, que o canal estava subindo apesar das bombas. A retirada poderia ter sido de dia e sem barco **(inf.)**. Na seção 1.1, essa sub-bacia tem 7.654 domicílios a até 1 m acima do canal.

### 7.5 Caso 4: as pancadas de minutos (o limite honesto)

- **12/02/2026:** a previsão do ECMWF para o dia dava 12 mm no centro; caíram mais de 40 mm em meia hora, com tornado às 10h45. A DC-RS emitiu um alerta laranja às 08h10, válido até 11h, **2h35 antes** do tornado. Segundo o próprio Estado, o alerta foi emitido por causa de outra tempestade, que chegava mais cedo, mas também considerava o sistema que atingiu a cidade. Não foi um alerta específico para esse temporal.
- **20/08/2026:** 32 mm em 20 min às 6h. **11/02/2025:** 60 mm em ~50 min. **21/09/2026:** 39 mm em 1 h, com rajada de 88 km/h.
- **28/01/2009:** o modelo previa menos de 5 mm; caíram 329 mm em 3 h. A equipe da Embrapa achou que era defeito do sensor e só confirmou no dia seguinte. A ponte da BR-116 caiu.

Nesses casos, **a previsão nunca passou de 8 mm por hora, e caíram de 40 a 110 mm por hora**. Nenhum modelo global avisa com dias. O que funciona é o radar (minutos a 2 h), **pluviômetros que mandam o dado na hora e se conferem entre si** (em 2009, um vizinho teria confirmado que não era defeito) e o estado das bombas. O sensor no canal não dá antecedência aqui, mas mostra **onde a água está subindo agora**.

### 7.6 A escada de antecedência

| Degrau | Antecedência | Funciona para | Evidência |
|---|---|---|---|
| **Previsão de chuva** (ECMWF, Open-Meteo) | **3 a 5 dias** | Ciclones e frentes, chuva de dezenas a centenas de mm | Nos 4 grandes eventos (mai/2024, ago/2025, dez/2025, ago/2026), **a previsão já dava mais de 50 mm 5 dias antes** |
| **Alerta oficial da DC-RS** | 1 a 2 dias (região inteira) | Ciclones e frentes | Nos 3 casos em que achamos o alerta, ele saiu 1 a 2 dias antes, para a região toda e sem dizer qual arroio. Em ago/2026, saiu 1 dia antes mas só valia a partir do dia seguinte ao início da chuva |
| **Chuva observada** | 1 a 10 h | Toda chuva forte, mais ainda se medida no alto da bacia | Dez/2025: limiar às ~22h na Eclusa, Dunas atingido às 23h27 |
| **Nível no alto do arroio** | ~10 h até o primeiro estrago, 1 a 2 dias até o curso baixo | Bacias grandes (Arroio Pelotas, Fragata) | Ago/2026: subida às 07h20, estragos a partir de 17h36. Em 21/09/2026, o nível subiu 1,2 m nas 8 h seguintes à chuva |
| **Radar** | minutos a 2 h | Pancadas e tornados | Fev/2026: alerta laranja 2h35 antes, emitido por outra tempestade que vinha antes |
| **Sensor no canal urbano e nas bombas** | minutos a horas; mostra **onde** | Remanso (São Gonçalo alto) e bomba parada | Mai/2024 Farroupilha; 1990 e 1997 (bombas sem luz) |

**Frases para o pitch:**
- "Nas quatro maiores chuvas de 2024 a 2026, a previsão já mostrava o perigo **5 dias antes**. O alerta oficial saiu 1 a 2 dias antes, para a região toda, sem dizer qual arroio. Em ago/2026, ele só valia a partir do dia seguinte ao início da chuva."
- "Em 16/08/2026, o Arroio Pelotas subiu **3 metros em 4 horas**, ao vivo, numa estação pública. Dez horas depois as pontes caíram. Ninguém recebeu esse dado como alerta."
- "Em dez/2025, a estação do Arroio Pelotas foi levada pela água 18 dias depois de instalada. Em ago/2026, a estação estadual do arroio parou de mandar o nível no meio da subida. Sensor sem redundância e sem manutenção não basta."
- "Nas pancadas, nenhum modelo avisa com dias. Aí o que vale é saber em minutos onde a água está e se as bombas estão ligadas."

**Cuidados:**
- Antecedência possível não é antecedência garantida. Avisar 5 dias antes gera falsos alarmes, por isso o primeiro degrau é "atenção", não "evacuação".
- Os horários de estrago vêm das notícias, que publicam depois do fato. A antecedência real pode ser um pouco menor.
- Não sabemos se a estação estadual fica acima ou abaixo da foz do Quilombo. Ela é um indicador da bacia, não uma medição do Quilombo.
- Não confirmamos se houve SMS 40199 ou alerta por celular (cell broadcast) em nenhum dos eventos.
- Não achamos fonte primária para "o Arroio Pelotas subiu 12 m em 2009" nem para o extravasamento da barragem Santa Bárbara em 2004.

**Fontes da seção 7** (data e hora de publicação; todas abertas e conferidas em 12/12/2026):
- **16–20/08/2026:**
  - Prefeitura: [UBSs rurais fechadas por queda de pontes](https://www.pelotas.com.br/noticia/confira-o-horario-de-funcionamento-das-ubss-da-zona-rural-nesta-segunda-17) (16/08, 17h36); [111 mm e "choveu mais lá que aqui"](https://www.pelotas.com.br/noticia/prefeitura-atua-e-monitora-situacao-das-chuvas-no-municipio) (17/08, 14h20); [decreto 7.231 e regiões ilhadas](https://www.pelotas.com.br/noticia/chuvas-de-111-milimetros-determinam-novo-decreto-de-emergencia-em-pelotas) (17/08, 20h33); [152 mm em 3 dias](https://www.pelotas.com.br/noticia/pelotas-registra-152-milimetros-de-chuva-em-tres-dias) (18/08, 13h01); [danos na Colônia, por distrito](https://www.pelotas.com.br/noticia/prefeitura-ja-atua-nos-impactos-pos-chuvas-na-colonia) (19/08, 15h13); [32 mm em 20 min](https://www.pelotas.com.br/noticia/casas-de-bombas-possibilitam-drenagem-apos-fortes-chuvas) (20/08, 12h04).
  - DC-RS: [Aviso 13](https://defesacivil.rs.gov.br/upload/arquivos/202608/15111710-aviso-hidrometeorologico-13-1.pdf) (gerado em 15/08, vale de 17 a 18/08); [atualização 1](https://defesacivil.rs.gov.br/upload/arquivos/202608/17171749-aviso-hidrometeorologico-13-atualizacao.pdf) (atualizada em 16/08, vale de 17 a 19/08; arquivo enviado ao site em 17/08, 17h17); [atualização 2](https://defesacivil.rs.gov.br/upload/arquivos/202608/17171753-aviso-hidrometeorologico-13-atualizacao2-2.pdf); [atualização 3](https://defesacivil.rs.gov.br/upload/arquivos/202608/18132114-aviso-hidrometeorologico-13-atualizacao-3.pdf).
  - [Jornal do Comércio](https://www.jornaldocomercio.com/jornal-cidades/2026/08/1259882-chuvas-provocam-alagamentos-danos-e-suspensao-de-servicos-na-zona-sul-e-campanha.html) (17/08, 13h32): Quilombo transbordado e Museu Gruppelli.
- **27–28/08/2026:** Prefeitura: [95 mm e 400 casas nos Prazeres](https://www.pelotas.com.br/noticia/temporal-de-granizo-mobiliza-equipes-desde-a-madrugada) (28/08, 10h05); [125 mm e bombas na Farroupilha](https://www.pelotas.com.br/noticia/sanep-reforca-sistema-de-bombeamento-na-farroupilha) (28/08, 16h59); [arroios Pelotas, Andrade e Quilombo](https://www.pelotas.com.br/noticia/prefeitura-alerta-sobre-situacao-das-estradas-na-colonia) (28/08, 16h15); [decretos 7.225 e 7.231](https://www.pelotas.com.br/noticia/defesa-civil-nacional-sanciona-situacao-de-emergencia-em-pelotas) (28/08, 14h47). DC-RS: [Aviso 15, atualização 2](https://defesacivil.rs.gov.br/upload/arquivos/202608/28121112-aviso-hidrometeorologico-15-atualizacao-2.pdf) (28/08, depois do granizo).
- **21/09/2026:** Prefeitura: [decreto 7.243](https://www.pelotas.com.br/noticia/marroni-decreta-situacao-de-emergencia-em-pelotas-3) (24/09, 12h01). Os 39 mm em 1 h e a rajada de 88 km/h são dados horários da estação DC-RS da Colônia Z3 (DCRS-00039); a subida de 1,2 m é da estação do Arroio Pelotas (DCRS-00062).
- **jun/2026, Canal do Pepino:** Prefeitura: [demolição das casas](https://www.pelotas.com.br/noticia/prefeitura-conclui-demolicao-de-casas-em-area-de-risco) (31/07, 16h21).
- **12/02/2026:** Prefeitura: [temporal](https://www.pelotas.com.br/noticia/temporal-provocou-alagamentos-quedas-de-arvores-e-de-postes) (12/02, 18h28). Estado: [tornado confirmado e alerta das 08h10](https://estado.rs.gov.br/defesa-civil-confirma-como-tornado-de-curta-duracao-o-fenomeno-ocorrido-em-pelotas-na-manha-de-quinta-12) (12/02, 19h22). A previsão de 12 mm é do ECMWF (Open-Meteo Previous Runs).
- **09–10/12/2025:**
  - DC-RS: [aviso do ciclone](https://www.estado.rs.gov.br/ciclone-extratropical-traz-chuva-forte-rajadas-intensas-de-vento-e-temporais-com-granizo-ao-rs-entre-terca-9-e-quarta-10) (08/12, 12h31); [boletim com o Dunas às 23h27](https://defesacivil.rs.gov.br/upload/arquivos/202512/11183906-dados-cmdec-e-codec-defesa-civil-11-12-manha.pdf) (11/12).
  - Prefeitura: [120 mm e ETA Moreira](https://www.pelotas.com.br/noticia/municipio-registra-media-de-120-milimetros-de-chuva-em-24-horas) (10/12, 13h04); [UBS do Gruppelli, pontes e estação levada](https://www.pelotas.com.br/noticia/prefeitura-publicara-decreto-de-emergencia-para-a-zona-rural-semana-que-vem) (11/12, 17h41); [decreto 7.130 e R$ 7,4 mi](https://www.pelotas.com.br/noticia/marroni-decreta-situacao-de-emergencia-em-pelotas) (18/12, 16h28); [instalação da estação no Passo do Pilão](https://www.pelotas.com.br/noticia/prefeitura-e-defesa-civil-estadual-instalam-segunda-estacao-hidrometeorologica-no-municipio) (21/11/2025, 15h08); [nova estação](https://www.pelotas.com.br/noticia/prefeitura-e-defesa-civil-instalam-nova-estacao-hidrometeorologica) (13/03/2026, 15h51).
  - [Brasil de Fato](https://www.brasildefato.com.br/2025/12/10/ciclone-provoca-temporais-alagamentos-e-estragos-no-rio-grande-do-sul/) (10/12): 257 mm em Canguçu, dado da MetSul.
- **22–23/08/2025:** Prefeitura: [131 mm na Z3 e desabamento](https://www.pelotas.com.br/noticia/prefeitura-atualiza-situacao-das-chuvas-no-municipio) (23/08, 12h01).
- **27/03/2025:** Prefeitura: [52 mm em ~1 h](https://www.pelotas.com.br/noticia/sanep-monitora-sistema-de-drenagem-apos-temporal) (28/03, 13h46).
- **09–10/04/2025:** Prefeitura: [105 mm e casas com lâmina d'água](https://www.pelotas.com.br/noticia/em-dia-de-chuva-intensa-prefeitura-desobstrui-canais) (10/04, 18h11). [Jornal do Comércio: risco moderado do CEMADEN](https://www.jornaldocomercio.com/jcsul/2025/04/1198411-cemaden-alerta-para-risco-moderado-de-inundacoes-na-regiao-de-pelotas.html) (10/04, 13h29).
- **11/02/2025:** [Jornal do Comércio: 60 mm em 50 min](https://www.jornaldocomercio.com/jcsul/2025/02/1190885-pelotas-acumula-65mm-de-chuva-e-tem-alagamentos-em-diversos-bairros.html) (12/02, 14h50).
- **22–24/05/2024:** DC-RS: [alerta de 120–150 mm](https://estado.rs.gov.br/defesa-civil-alerta-sobre-chuvas-intensas-na-metade-sul-do-estado) (21/05, 21h42). Prefeitura: [drenagem e "tranquila, porém em alerta"](https://www.pelotas.com.br/noticia/diante-da-chuva-intensa-municipio-reforca-acoes-de-drenagem) (23/05, 19h29); [Vila Farroupilha](https://www.pelotas.com.br/noticia/excesso-de-chuvas-compromete-partes-baixas-da-cidade) (24/05, 18h19).
- **07–12/09/2023:** [Jornal do Comércio: 125 mm em 48 h e 8 famílias](https://www.jornaldocomercio.com/geral/2023/09/1122451-regiao-sul-do-estado-tem-alagamentos-com-retorno-da-chuva-ao-rio-grande-do-sul.html) (08/09, 11h30). Prefeitura: [11 pontes interditadas](https://www.pelotas.com.br/noticia/prefeitura-mobilizada-para-atender-populacao-afetada-pelas-chuvas) (12/09, 17h39).
- **28/04/2022:** Prefeitura: [pontes da Barragem e Marta Helena](https://www.pelotas.com.br/noticia/ponte-marta-helena-no-7o-distrito-esta-interditada) (05/05/2022, 14h31).
- **30/10/2019:** Prefeitura: [347 mm no mês](https://www.pelotas.com.br/noticia/volume-de-chuva-e-tres-vezes-maior-do-que-a-media-mensal) (30/10/2019, 11h28).
- **28/01/2009:** [Embrapa, CBAgro 2009](https://www.alice.cnptia.embrapa.br/alice/bitstream/doc/747162/1/CBAgro162009Eventos2407.pdf); [RBRH v.17 n.2](https://abrh.s3.sa-east-1.amazonaws.com/Sumarios/62/d61d23a733d8e1d0d4b87a2239f804f9_fe170f6c3a80aedd9a2f694fd8b606e3.pdf).
- **Dados que baixamos:**
  - ANA `DadosHidrometeorologicos`: estações 88851000 (ago/2026) e 88690050 (dez/2025).
  - DC-RS GraphQL: estações DCRS-00039, 00062 e 00063, de set a dez/2026.
  - Open-Meteo Previous Runs (ECMWF IFS 0,25°) e Flood (GloFAS).

## Arquivos gerados

- `analise/exposicao_arroios.py`: baixa os canais e sub-bacias do GeoPelotas e os arroios do OSM, cruza com o MDT e calcula a altura de cada endereço acima do curso d'água mais próximo.
- `analise/mapa_arroios.py` → `analise/mapa_arroios.png`: o mapa da seção 1.1, com os sensores.
- `dados_processados/arroios.gpkg`:
  - camada `cursos_dagua`: canais oficiais e arroios, com nome, fonte, tipo, extensão e cota mediana do fundo;
  - camada `subbacias`: as 7 sub-bacias oficiais com o resumo de exposição (até 2 m).
- `dados_processados/exposicao_arroios.parquet`: `COD_UNICO_`, sub-bacia, curso d'água mais próximo, distância e altura acima do fundo. Junta com `enderecos.parquet` por `COD_UNICO_`.
- `analise/caso_16ago2026.py` → `analise/caso_16ago2026.png`: o gráfico da seção 7.2. Guarda os dados em `dados_processados/eventos/` (ANA 88851000 e previsão arquivada do ECMWF).
- `dados_processados/sensores_pelotas.csv`: os 44 sensores do inventário, com coordenadas, status e forma de acesso.
- Caches: `osm_waterways.json` (© colaboradores do OpenStreetMap, ODbL), `geopelotas_canais_macrodrenagem.geojson` e `geopelotas_subbacias.geojson` (Prefeitura de Pelotas, GeoPelotas).
