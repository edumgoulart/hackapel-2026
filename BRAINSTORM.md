# HackaPel 2026 · Desafio Pelotas Resiliente: análise dos dados e brainstorm

> Documento de trabalho do time. Números calculados a partir do kit oficial (pasta `HackaPel 2026 - Material de Apoio`) com o script [`analise/preparar_dados.py`](analise/preparar_dados.py). Dados limpos em `dados_processados/`.

## 0. ⚠️ Atualização depois da apresentação (vídeo + slides da Defesa Civil)

Fontes: [transcrição do vídeo](<HackaPel 2026 - Material de Apoio/transcricao_apresentacao.md>) e slides `Hackathon Pelotas 2026.pdf`. **O que a Defesa Civil disse muda a prioridade do documento abaixo.**

### O que eles pediram, com as palavras deles
- **Focar no ANTES e no DEPOIS, não no DURANTE.** Segundo o Diego, durante um tornado ou microexplosão "a melhor solução tecnológica é o banheiro", ou seja, um cômodo pequeno para se abrigar.
- **O problema de 2026 foi vento, não cheia.** Em 12/02 houve tornado. Em 06/08, tornado e vendaval: 1.065 ocorrências e 4.692 telhas. Em 27/08: 1.900 ocorrências e 10 mil telhas. Em 21/09: 2.799 ocorrências, 1.566 famílias e 12 mil telhas. Em dezembro, vendaval. No evento de agosto, a faixa destruída tinha 500 m de largura e atravessou a cidade do Gotuzzo ao Barro Duro.
- **A dor nº 1 do DEPOIS é que o WhatsApp vira um funil.** Foram cerca de **2 mil mensagens em 4 horas**, sem luz e sem sinal, e a própria sede foi atingida. O Diego comentou que já estão trabalhando numa solução para isso com uma empresa (no áudio, algo como "Green Bell"). **Perguntar o que ela já faz, para não duplicar.**
- **Dor nº 2: a logística de entrega.** O Diego disse que são cerca de 30 kg por telha e 15 por casa, o que dá cerca de 450 kg; fazer as contas desses números com a Defesa Civil. São mais de mil entregas com pressa, num mesmo caminhão, com chuva voltando dias depois. É preciso roteirizar pela capacidade do veículo e priorizar quem tem **mais vulnerabilidade**, cruzando com o **CadÚnico**. A área afetada é mapeada por drone.
- **Dor nº 3: justiça e transparência.** A pessoa precisa ter garantia de que está na lista e de que ninguém "passou na frente". Recurso público "tem que ser justo". Isso conecta direto com a pergunta de rastreabilidade do desafio.
- **Dor nº 4: vulneráveis invisíveis.** Exemplo citado: quem depende de **oxigênio ligado na tomada**, com cilindro reserva de cerca de 12 h, enfrentando 3 dias sem luz. Em setembro, quatro estações de tratamento de água ficaram sem energia, e os hospitais foram abastecidos por caminhão-pipa.
- **Comunidade**: há 5 NUPDECs (núcleos comunitários) e o projeto Agentes Mirins nas escolas. O Estado tem uma rede pública de sensores hidrológicos em tempo real.
- **Mentor (Felipe):** "vocês não precisam ficar presos aos dados", porque eles são complementares. Ele pediu para **validar a ideia com a Defesa Civil antes de construir**. O pessoal da Secretaria estará disponível de manhã e em algum momento da tarde.

### Recomendação revisada
A ideia da "cota por endereço" (seções 1 a 5) continua boa para **cheia**, mas a dor que a Defesa Civil viveu em 2026 e pediu explicitamente é o **DEPOIS de eventos de vento**. Proposta: um produto com dois módulos, em que o núcleo é o DEPOIS.

**Núcleo: DEPOIS ("da mensagem à telha entregue, com fila justa e pública")**
1. **Entrada estruturada**: um bot de WhatsApp ou SMS divulgado antes do evento. Coleta tipo de dano, foto, endereço e localização, quantas pessoas e se há alguém vulnerável. **Uma IA lê as mensagens livres**, classifica, junta duplicadas e extrai o endereço. Isso ataca as 2 mil mensagens em 4 horas.
2. **Mapa e triagem**: ocorrências no mapa, com a faixa do dano (a foto do drone pode virar um polígono). **Prioridade = gravidade do dano × vulnerabilidade** (CadÚnico, idosos, eletrodependentes).
3. **Logística**: lista de entrega agrupada por rota e por capacidade do caminhão (kg) e app do entregador que **funciona offline**.
4. **Comprovante e transparência**: a entrega é confirmada com foto, QR ou assinatura. Cada família consulta sua **posição na fila** pelo número de protocolo. Um **painel público** mostra, por bairro, o que foi pedido, o que foi entregue e o que vem de doação. Isso responde ao "ninguém passou na frente" e à rastreabilidade de recursos e doações.

**Módulo ANTES**
- **Cadastro de vulneráveis**: eletrodependentes (oxigênio), acamados e pessoas com mobilidade reduzida, a partir de UBS e agentes comunitários. Quando há alerta de evento, a lista de visitas prioritárias e o alerta para a distribuidora de energia saem automaticamente.
- **Alerta segmentado**: inscrição no bot por endereço; para cheia, entra a "cota por endereço" (seção 1).
- **NUPDECs e Agentes Mirins** como rede de campo: confirmam ocorrências e entregas sem internet (SMS) e cadastram vulneráveis.

**Por que essa combinação ganha:** a "solução para o problema" (20 pontos) responde à dor que eles descreveram. A "inovação" (20 pontos) vem de IA nas mensagens + prioridade por vulnerabilidade + fila pública verificável, algo que não encontramos nas ferramentas atuais (seção 7). Serve para qualquer evento: vento, granizo ou cheia. E escala para qualquer município (15 pontos).

### Perguntas para validar com a Defesa Civil hoje
1. O que a solução de WhatsApp que já está em andamento ("Green Bell"?) faz? Onde ela para?
2. Como é a lista de entrega hoje? É uma planilha? Quem decide a ordem?
3. Vocês têm acesso ao CadÚnico ou à lista de eletrodependentes da distribuidora?
4. Que comprovante de entrega existe hoje? Há prestação de contas pública das telhas e lonas?
5. Quantos veículos e quantas equipes de entrega existem? Qual é a capacidade de cada um?
6. Aceitariam uma "fila pública" por protocolo, sem expor nomes?

---

## 1. Resumo em 30 segundos (versão inicial, focada em cheia; ver a seção 0)

**Recomendação:** construir uma solução em que **cada casa tem um número**: a altitude do terreno daquele endereço, medida pelo LIDAR de 50 cm que veio no kit. Com esse número, o alerta de cheia vira uma comparação simples: "o canal vai chegar a 2,6 m; a sua casa está a 2,1 m". Isso funciona por WhatsApp, SMS, rádio, carro de som ou um ímã de geladeira, **inclusive sem internet nem energia**.

Por que isso ganha:
- **Resolve a pergunta exata da Defesa Civil** (slide 9): saber antes quem será atingido, avisar a pessoa certa e manter os serviços funcionando.
- **Já está validado com 2024**: fora do dique, 96% das casas abaixo de 3,13 m alagaram. Entre 3 e 4 m, só 14%.
- **Escala para o Brasil todo**: o cadastro de endereços (CNEFE) é nacional e existe modelo de terreno nacional. Dá para vender para qualquer cidade ribeirinha.
- **É demonstrável ao vivo**: um jurado digita o próprio endereço e recebe o número da casa dele.
- **Ocupa uma lacuna real**: o Estado (Sensemet) e a FURG (Digital Twin) já preveem o nível e a mancha de inundação, mas ninguém leva isso até o **endereço, a pessoa, o abrigo e a UBS**. Também não existe alerta local que funcione sem 4G. Somos o passo depois da previsão.

## 2. O que a banca premia (e o que isso implica)

| Critério | Peso | Implicação para nós |
|---|---|---|
| Solução para o problema proposto | 20 | Responder ao slide 9: **prevenir, alertar, responder, recuperar** |
| Inovação e criatividade | 20 | Precisa de um "nunca vi isso": a cota pessoal de cada casa e o alerta offline |
| Protótipo usável e testável | 15 | Algo que o jurado **mexe**: slider de nível + busca por endereço |
| Escalável e comercializável | 15 | Usar só dados nacionais (CNEFE, ANA, modelo de terreno) e mostrar o "plug em outra cidade" |
| Pitch (necessidade, solução, inovação) | 15 | Cronometrar. Abrir com um número forte e fechar com a demo |
| Modelo de negócio | 10 | SaaS municipal + CPSI (Marco Legal das Startups) + licença estadual |
| Título | 4 | O nome precisa dizer o que faz: "alerta de cheia por endereço" |
| Integrante feminina presente | 1 | Garantir presença no dia |

Em caso de empate contam relevância, usabilidade/design e completude. Ou seja: **interface simples e que funcione de ponta a ponta**.

## 3. O que os dados mostram (achados nossos, além dos slides)

Base: 165.896 domicílios particulares do CNEFE 2022. Cruzamos **a altitude do MDT de 50 cm em cada endereço** (mediana numa janela de 2,5 m). Todos os números do slide bateram: 10.680 alagados, 29.651 no mapa de risco, 7.410 entre 0 e 2 m, 38.166 abaixo de 4 m e 32.305 dentro do dique.

![Curva nível × domicílios](analise/curva_nivel_domicilios.png)

1. **A altitude explica quase tudo o que alagou pela lagoa.** Fora do dique, alagaram 96% das casas com terreno até 3,13 m (4.969 de 5.191). Entre 3 e 4 m, alagaram só 14%. Um modelo "nível do canal → casas abaixo dele" já está calibrado pelo evento de 2024.
2. **O dique é a diferença entre 5 mil e 30 mil casas.** No nível do pico de 2024 (3,13 m), 29.797 domicílios estão abaixo da água. Se o dique segura, são cerca de 5.200. **Cerca de 21.600 casas ficaram secas abaixo do nível da água só por causa do dique.** O alerta precisa de dois cenários: "dique segura" e "dique falha".
3. **O mapa de risco de 2024 era quase igual a "tudo abaixo de 3,13 m"** (29.651 contra 29.659). Ele alertou 21.744 casas que não alagaram, 18.216 delas dentro do dique. E não pegou **2.773 casas que alagaram** (26% dos alagados). Com cenários por nível e por dique, o alerta fica mais preciso e não "grita lobo".
4. **16% das casas alagadas não foram atingidas pela lagoa.** Foram 1.303 por chuva e drenagem (por exemplo, um polígono em Três Vendas e Vila Peres com terreno mediano de 19 m), 308 por retorno do esgoto e 110 por banhado atrás das casas. A régua do canal não avisa esse grupo, então precisa de alerta por chuva + **relato do morador** (o slide 20 diz que drone e satélite não viram).
5. **Ponto cego: a Baixada.** São 5.053 domicílios, 96% abaixo de 4 m, que não estavam no mapa de risco e não alagaram. São totalmente dependentes do dique e das bombas. O mesmo vale para Caieira e Cerquinha.
6. **O alerta cabe em poucas listas.** Todas as casas abaixo de 4 m estão em **625 ruas, 438 CEPs e 26.598 pontos** (prédios). É viável mandar alerta por rua e por CEP, e imprimir material casa a casa.
7. **Serviços essenciais.** O kit tem também **49 escolas estaduais** (o slide 10 não lista). Estão expostas 7 UBS, 6 escolas municipais, 10 estaduais e 1 particular, e nenhum hospital. Há **76 escolas seguras** (acima de 6 m e fora de risco). A mediana da distância de uma casa exposta até a escola segura mais próxima é **930 m** (p90: 1,9 km). Mas uma única escola seria a mais próxima de 6.138 casas: **sem planejamento de capacidade, o abrigo lota**.
8. **Microrregiões mais expostas (abaixo de 4 m):** Baixada (5.053), Navegantes (3.165), Village (2.540), Valverde (2.282, 100% alagado em 2024), Umuharama (2.125), Simões Lopes (1.944), Porto (1.862).

## 4. Ideias (brainstorm)

Notas de 1 a 5, estimadas por nós: **Imp** = resolve o problema, **Inov** = inovação, **36h** = viável no tempo, **Esc** = escala e negócio.

| # | Ideia | Eixo | Imp | Inov | 36h | Esc |
|---|---|---|---|---|---|---|
| 1 | **Simulador régua → rua** (painel da Defesa Civil) | Prevenir e alertar | 5 | 4 | 5 | 5 |
| 2 | **"Seu número": cota pessoal de cada casa** (cartão/ímã com QR + placas de cota nos postes) | Alertar sem internet | 5 | 5 | 4 | 4 |
| 3 | **Alerta segmentado multicanal** (WhatsApp/Telegram/SMS/rádio, texto gerado por rua) | Alertar | 5 | 3 | 4 | 4 |
| 4 | **Relato do morador** (bot com foto e localização, validado pela altitude) | Responder e recuperar | 4 | 3 | 4 | 4 |
| 5 | **Abrigo certo**: alocação de casas a escolas seguras por capacidade + plano de contingência das UBS | Responder | 4 | 3 | 4 | 3 |
| 6 | **Rastro da Reconstrução**: cada real de auxílio ou doação ligado a um endereço validado | Transparência | 4 | 4 | 3 | 4 |
| 7 | Rede mesh LoRa (Meshtastic) em abrigos e UBS | Sem energia | 3 | 3 | 2 | 2 |
| 8 | Monitor do dique: inspeção georreferenciada + "quantas casas cada trecho protege" | Prevenir | 4 | 3 | 3 | 3 |
| 9 | Previsão de nível do canal em 7–10 dias com ML (nível ANA + vento) | Antecipar | 5 | 4 | 2 | 4 |

Detalhes das mais fortes:

- **(1) Simulador régua → rua.** Um slider de nível de 1 a 5 m e uma chave "dique segura / dique falha" (e, depois, vento). O mapa pinta as casas atingidas e mostra contadores (domicílios, ruas, UBS, escolas), uma lista de ruas em **ordem de evacuação** (as mais baixas primeiro), os abrigos sugeridos e o botão **"gerar alerta"**: textos por rua + polígono para cell broadcast. Na demo, colocamos 3,13 m e o mapa reproduz 2024.
- **(2) Seu número.** É a parte mais inovadora. A Defesa Civil transmite **um único número** ("canal em 2,6 m") por rádio AM, carro de som, sirene ou SMS. Cada família já sabe o seu ("minha casa: 2,1 m"), porque ele está num ímã de geladeira, num adesivo com QR ou numa **placa de cota pintada no poste da rua** (como as placas de altura de tsunami no Japão). Sem internet, o alerta continua personalizado. Imprimir 38 mil cartões custa pouco. A página "Minha casa" é um PWA que funciona offline.
- **(4) Relato do morador.** Cobre os 16% que a lagoa não explica. O morador manda foto e localização. O sistema checa a altitude e o histórico: um relato a 19 m é chuva ou drenagem, não lagoa. Isso alimenta o mapa da próxima cheia, que é o "registrar e aprender" do slide 9.
- **(6) Rastro da Reconstrução.** Responde ao eixo de transparência. Cada recurso (auxílio, doação, obra) fica ligado a um endereço ou área com dano validado. A auditoria é automática: pedido de auxílio para uma casa a 19 m, fora de qualquer área atingida e sem relato, vai para revisão. Há um painel público por bairro: quanto chegou e para quantas casas. O kit não traz dados financeiros, então os valores seriam simulados.

## 5. Recomendação: um produto, uma história

Juntar **1 + 2 + 3** como núcleo, **4 e 5** como módulos, e **6** como visão de futuro no pitch (ou uma tela simples, se sobrar tempo). Os quatro módulos cobrem as quatro caixas do slide 9: Prevenir (simulador), Alertar (seu número + multicanal), Responder (abrigo certo) e Recuperar (relatos e rastro).

**Nomes candidatos** (o título vale 4 pontos):
- **Cota Certa**: alerta de cheia por endereço, com ou sem internet
- **Minha Cota**: cada casa sabe o seu número
- **Régua Viva**: do nível do canal à rua de cada morador

### Escopo do protótipo (36h)
1. **Dados**: já prontos em `dados_processados/pelotas.gpkg` e `enderecos.parquet`. Exportar para GeoJSON ou PMTiles para o front.
2. **Painel da Defesa Civil** (web, MapLibre ou deck.gl): slider de nível, chave do dique, contadores, lista de ruas em ordem de evacuação, equipamentos afetados, abrigos sugeridos e botão "gerar alerta".
3. **"Minha casa"** (PWA offline): busca por endereço, seu número, abrigo mais próximo com rota, e botão de **imprimir o cartão** (PDF com QR).
4. **Bot** (Telegram é o mais rápido de demonstrar; WhatsApp via sandbox): cadastro por endereço, recebimento do alerta personalizado e envio de relato com foto.
5. **Dado ao vivo** (APIs testadas, seção 7): nível da Lagoa dos Patos na Z3 (ANA 87953000) e no Laranjal (sensor FURG), mais chuva e vento de 16 dias (Open-Meteo). Mostrar "agora: X m". O vento sul empurrando a lagoa vira um alerta antecipado.
6. **Alerta autenticado**: cada alerta sai com um código do dia ou um QR assinado, verificável no site ou por SMS. Isso responde aos alertas falsos de jun/2026.
7. **Opcional**: tela "Rastro" com dados simulados.

### Divisão sugerida (time de 4 a 5 pessoas)
- **Dados e back**: API leve (FastAPI ou Supabase) ou arquivos estáticos; integração ANA e Open-Meteo.
- **Front do painel**: mapa, slider e listas.
- **Front do "Minha casa" + cartão PDF**: PWA offline.
- **Bot + pitch**: Telegram/WhatsApp, roteiro, slides e vídeo de backup da demo.

### Esqueleto do pitch
- **Necessidade**: "Em 2024 Pelotas teve de 7 a 10 dias de aviso. Mesmo assim, o mapa de risco alertou 21 mil casas que não alagaram e deixou de fora 2.700 que alagaram. E quando a luz e a internet caem, o alerta some."
- **Solução**: demo. Colocar 3,13 m no slider, o mapa reproduz 2024, e um jurado digita o próprio endereço e recebe o número da casa dele.
- **Inovação**: o alerta vira um número. Cada casa sabe o seu, e por isso funciona até no rádio a pilha. É calibrado com o evento real e roda em qualquer cidade com CNEFE e modelo de terreno.

## 6. Cuidados e perguntas para os mentores

- **Referência vertical**: os 3,13 m da régua do São Gonçalo usam o mesmo zero do MDT 2015? O ajuste com 2024 sugere que sim (fora do dique, quase tudo abaixo de 3 m alagou), mas **vale confirmar com a Defesa Civil**. Se não, aplicamos um deslocamento de calibração.
- **O MDT é de 2015**: aterros e obras posteriores não aparecem. O MDT não cobre a zona rural (10.353 domicílios ficaram sem altitude).
- **Vento**: o mesmo nível na régua pode alagar mais no Laranjal com vento sul. O modelo de "banheira" é a primeira versão; o vento entra como ajuste por região.
- **LGPD**: os relatos do KML original trazem nomes e telefones de cidadãos. Nos dados processados, eles foram removidos. Não exibir no protótipo.
- **Abrigos**: o kit não tem capacidade real nem abrigos oficiais. Usamos as vagas das escolas, quando existem, como aproximação.

## 7. Contexto externo (pesquisa de 12/12/2026)

> Levantamento feito na web. Os itens marcados **testado** foram chamados de verdade hoje. Os demais vêm das fontes citadas e não foram conferidos um a um.

### Por que agora
- A NOAA estimou em jun/2026 63% de chance de um El Niño muito forte, com pico entre nov/2026 e jan/2027. O hackathon acontece dentro dessa janela.
- O Estado lançou o Prepara RS (Decreto 58.838/2026). O material de Pelotas lista R$ 56,8 mi em projetos, dos quais R$ 42,85 mi são do Sistema Laranjal. [PDF](https://www.estado.rs.gov.br/upload/arquivos/202607/2026-07-03-dc-prepara-rs-pelotas-v4.pdf)

### Dados ao vivo para o protótipo
| Fonte | Como acessar | Situação |
|---|---|---|
| **ANA, estação 87953000 (Colônia Z3, Lagoa dos Patos)** | `https://telemetriaws1.ana.gov.br/ServiceANA.asmx/DadosHidrometeorologicos?codEstacao=87953000&dataInicio=DD/MM/AAAA&dataFim=DD/MM/AAAA` (XML, nível em cm, a cada 5 min, sem chave) | **testado**: 48 cm às 12h de hoje |
| ANA, outras estações | 87955001 Laranjal (UFPel, esparsa, última leitura em out/2026) · 88810100 Porto de Pelotas (sem dados desde set) · 88406000 São Gonçalo/Arroio Grande · 87920990 São Lourenço · 87979800 Rio Grande | usar como sinal antecipado da lagoa |
| **FURG/Portos RS, sensor_7 "Pelotas" (Laranjal)** | `https://api-medidas-porto-7bni.onrender.com/dados/sensor_7` (API não oficial, por trás de monitoramentolagoadospatos.com.br) | **testado**: responde. Pedir autorização à FURG antes de depender dela |
| Open-Meteo | previsão de 16 dias de chuva e vento (`api.open-meteo.com/v1/forecast?latitude=-31.77&longitude=-52.34&hourly=precipitation,wind_speed_10m,wind_direction_10m&forecast_days=16`), nível do mar na Barra (`marine-api`) e vazão GloFAS (`flood-api`) | grátis só para uso **não comercial**. O produto vendido precisa do plano pago |
| ANA HidroWebService (API nova) | token por e-mail para hidro@ana.gov.br | demora; não usar no hackathon |
| Digital Twin da Lagoa dos Patos (FURG/UFPel) | sem portal público; boletins em PDF da FURG trazem previsão para Pelotas (5 dias) | dá para citar como entrada futura do sistema |
| Sensemet (Estado) | gera manchas de inundação **por rua** em previsão e manchas de planejamento para 60 municípios, Pelotas incluída | sem URL pública. **Posicionamento: somos o passo depois da mancha** |
| SGB/SACE | não há sistema de alerta para a Lagoa dos Patos nem para Pelotas | lacuna confirmada |

⚠️ **Referência vertical**: a Z3 marca 48 cm e o sensor do Laranjal marca outro valor, cada um com seu zero. O produto precisa de uma **tabela de calibração por estação** (régua → altitude do MDT). Isso é mais um argumento para a pergunta aos mentores na seção 6.

### Canais de alerta hoje e as falhas deles
- **SMS 40199**: grátis, por adesão via CEP. É só por CEP, sem altitude nem rua.
- **Cell broadcast** (Defesa Civil Alerta): não exige cadastro, mas só é usado em alertas severos, **depende de 4G/5G** e pode vazar para cidades vizinhas. No RS começou em 30/11/2024.
- **IDAP**: a plataforma que dispara os alertas. Em 19–20/06/2026 houve **alertas falsos enviados com credenciais vazadas a cerca de 30 milhões de pessoas**, e o MIDR centralizou os envios no Cenad ([fonte](https://teletime.com.br/22/06/2026/defesa-civil-alerta-misantropia/)). Se o acesso não foi reaberto, a Defesa Civil de Pelotas **não dispara alerta sozinha**. **Oportunidade**: um canal local, com **autenticidade verificável** (assinatura ou código do dia).
- **Rede celular em 2024**: 53% dos municípios do RS tiveram interrupção. Em Porto Alegre, 25% dos sites caíram no pico, por água ou falta de energia. **O 2G (voz e SMS) foi o que mais resistiu**, e a recuperação levou mais de 120 dias ([Meyer et al. 2025](https://arxiv.org/html/2509.08595v1)). Conclusão: SMS e rádio são a espinha dorsal; app e internet são extras.

### Sem energia ou internet
- Rádio a pilha funcionou em 2024 (Rádio Nacional). A Anatel, a Defesa Civil RS e a LABRE-RS criaram em 2025 uma rede de radioamadores para emergências.
- Meshtastic/LoRa: um nó custa entre US$ 27 e 79. Não encontramos uso documentado no RS. Fica como plano B físico para abrigos e UBS, sem ser o núcleo.
- Bridgefy (mesh por Bluetooth): tem alcance de cerca de 100 m, vulnerabilidades e nenhum caso documentado em desastre. Descartar.
- **Isso reforça a ideia 2**: um número transmitido por rádio ou carro de som + o número de cada casa impresso. É a solução que não depende de nenhuma infraestrutura.

### Transparência de doações em 2024
- **PIX SOS RS**: arrecadou R$ 128,4 mi e pagou R$ 73,7 mi a 36.876 famílias. **Não encontramos prestação de contas final do saldo.** O Funrigs tem painéis estaduais (R$ 13,7 bi aprovados).
- **Desvios de donativos**: Palmares do Sul (vereadores investigados), Eldorado do Sul (o Exército assumiu a distribuição) e Cachoeirinha. O MP-RS abriu investigação para rastrear doações.
- Em Pelotas, não encontramos prestação de contas das doações municipais. A lacuna é o **rastreio item a item no nível municipal, ligado a endereço**, que é a ideia 6.

### O que já existe (e portanto não é inovação)
- Mapas colaborativos e de abrigos: SOS RS, com 536 abrigos e código aberto.
- Resgate: o app de Canoas.
- Doações: Meu Lar de Volta e Solidariedade RS.
- Previsão: Google Flood Hub com o SGB, e a IA do CEMADEN para enxurradas de 1–4 h.
- Pelotas em 2024 usou um mapa de risco em Google My Maps.
- Startups: Smart Flood e Uniteg.
- **Não se diferenciar** com "mapa de abrigos", "app de doação" ou "previsão do tempo".
- **Onde está a lacuna**: transformar a previsão de nível (de 5 a 10 dias) numa **lista por endereço**, com UBS, escolas e abrigos; a última milha offline; e a continuidade dos serviços essenciais. É exatamente a nossa proposta.

### Modelo de negócio e mercado
- **CPSI** (Marco Legal das Startups, LC 182/2021): contrato de teste de até **R$ 1,6 mi** (12+12 meses). Depois, fornecimento **sem nova licitação** de até R$ 8 mi. É o caminho de entrada na prefeitura.
- Referência de preço: Porto Alegre pagou R$ 350,7 mil em 2024 por um plano de preparação (ICLEI), mais totens e réguas.
- **Mercado**: o CEMADEN monitora 1.133 municípios (60% da população), e a Casa Civil lista 1.942 municípios suscetíveis a inundação (NT 1/2025). Só no RS, 478 municípios foram atingidos em 2024.
- Proposta: **SaaS por município** (faixa de preço por domicílios expostos) + implantação (calibração da régua, cartões e placas) + licença estadual para a Defesa Civil RS. Mais adiante, dados de nível calibrados por endereço servem de **gatilho de seguro paramétrico**: há um piloto ICLEI/CNseg/KfW em quatro capitais desde nov/2026.

## 8. Arquivos gerados

- `analise/preparar_dados.py`: consolida o kit, calcula a altitude de cada endereço e cruza com todas as camadas (cerca de 1 min).
- `dados_processados/pelotas.gpkg`: camadas `enderecos_cnefe`, `areas_alagadas_2024` (com causa e relato sem dados pessoais), `mapa_risco_2024`, `cotas_decreto_7072`, `microrregioes` (com nomes) e `equipamentos` (UBS, hospitais e escolas, com altitude e exposição).
- `dados_processados/enderecos.parquet`: os mesmos endereços em formato tabular (rápido para pandas e DuckDB).
- `analise/curva_nivel_domicilios.png`: gráfico para o pitch.
