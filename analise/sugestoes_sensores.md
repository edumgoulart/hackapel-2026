# Onde mais faltam medidores de nível (canais e arroios de Pelotas)

> Gerado por [`sugerir_sensores.py`](sugerir_sensores.py). Os pontos também estão em [`plataforma/sugestoes_sensores.json`](../plataforma/sugestoes_sensores.json). Só contagens agregadas.

## Pontos sugeridos

| # | Ponto | Coordenada | Prioridade | Casas até 1 m | Até 2 m | Alagadas em 2024 | Motivo |
|---|---|---|---|---|---|---|---|
| 1 | **Vala Juvenal F. Silva — Fragata Sul, cruzamento de rua** | -31,76413 / -52,36610 | 1 | 1830 | 2761 | 0 | 1830 domicílios até 1 m acima do leito neste trecho de ~1 km, 1708 deles fora do mapa de risco de 2024 e sem alagamento registrado; 1 escola ou unidade de saúde a até 2 m. Curso sem sensor. |
| 2 | **Canal Dunas - Arroio Pelotas — Bom Jesus, cruzamento com a Rua Francisco de Paula Carril** | -31,74037 / -52,31962 | 1 | 1512 | 3043 | 0 | 1512 domicílios até 1 m acima do leito neste trecho de ~1 km, 1512 deles fora do mapa de risco de 2024 e sem alagamento registrado; 4 escolas ou unidades de saúde a até 2 m. Casas do Dunas atingidas no ciclone de 09–10/12/2025 e alagamentos no tornado de 12/02/2026. |
| 3 | **Canal Lindóia — Cohab Lindóia, cruzamento com a Rua Açores** | -31,70830 / -52,35027 | 1 | 561 | 3156 | 232 | 561 domicílios até 1 m acima do leito neste trecho de ~1 km, 536 deles fora do mapa de risco de 2024 e sem alagamento registrado; 232 alagaram em 2024; 1 escola ou unidade de saúde a até 2 m. Água em casas da Cohab Lindóia em ago/2025 e ago/2026. Curso sem sensor. |
| 4 | **Arroio Pelotas — ponte da BR-116** | -31,63122 / -52,32627 | 1 | 0 | 0 | 0 | Montante do trecho urbano, entre a estação rural da DC-RS e a Av. Adolfo Fetter: deve dar horas de antecedência (inf.) para Vila Princesa e Santa Rita e redundância para a estação que parou de transmitir no meio da subida de 16/08/2026. |
| 5 | **Canal Ceval-Mauá — Simões Lopes** | -31,77528 / -52,35219 | 2 | 2013 | 2122 | 718 | 2013 domicílios até 1 m acima do leito neste trecho de ~1 km; 718 alagaram em 2024. Área da Ceval/Simões Lopes atingida com a Vila Farroupilha em mai/2024 (canal cheio com o São Gonçalo alto). Curso sem sensor. Linha oficial do canal desalinhada do relevo: conferir em campo. |
| 6 | **Canal São Francisco de Paula — Carpena, cruzamento de rua** | -31,74778 / -52,32279 | 2 | 1078 | 1811 | 0 | 1078 domicílios até 1 m acima do leito neste trecho de ~1 km, 1078 deles fora do mapa de risco de 2024 e sem alagamento registrado; 3 escolas ou unidades de saúde a até 2 m. Curso sem sensor. |
| 7 | **Arroio Fragata — régua de Passo dos Carros (ANA 88750000)** | -31,71390 / -52,47685 | 2 | 0 | 0 | 0 | Montante do Fragata (tempo de concentração de ~13 h; ponte da BR-116 caiu em 2009). Pôr telemetria na régua do SGB/ANA aproveita a série histórica para calibrar. |
| 8 | **Canal da Vila Princesa — Vila Princesa** | -31,65392 / -52,32852 | 3 | 770 | 1134 | 0 | 770 domicílios até 1 m acima do leito neste trecho de ~1 km, 770 deles fora do mapa de risco de 2024 e sem alagamento registrado; 2 escolas ou unidades de saúde a até 2 m. Curso sem sensor. |
| 9 | **Canal da casa de bombas Leste — Umuharama** | -31,76051 / -52,30103 | 3 | 665 | 1680 | 75 | 665 domicílios até 1 m acima do leito neste trecho de ~1 km; 75 alagaram em 2024. Canal que chega à Casa de Bombas Leste: o nível aqui mostra se a bomba está dando conta (bombas paradas por falta de luz alagaram a cidade em 1990 e 1997). Curso sem sensor. |
| 10 | **Arroio Corrientes — ponte da BR-116** | -31,48007 / -52,21284 | 3 | 0 | 0 | 0 | Sub-bacia do Corrientes (297 km²) sem nenhum sensor; enxurradas desses arroios já cortaram a BR-116 (1998, Turuçu). Mostra quando a BR-116 e as estradas rurais da bacia podem ser cortadas. |

Casas = domicílios particulares do CNEFE cujo curso d'água mais próximo é esse e que caem no trecho de ~1 km onde está o ponto. Alagadas em 2024 = domicílios até 2 m acima do leito, no trecho, dentro das manchas de 2024. Nos pontos de montante e de sub-bacia rural o valor é baixo ou zero de propósito: eles servem para avisar antes, não para contar casas.

## Critério

Cada endereço foi projetado no trecho de ~1 km mais próximo do seu curso d'água (o mesmo usado em `exposicao_arroios.py`). A nota de cada trecho soma os domicílios até 1 m acima do leito, 0,3 × os de 1 a 2 m, 0,3 × os que alagaram em 2024 e 30 por escola ou unidade de saúde até 2 m. As casas até 1 m que já estão dentro do mapa de risco de 2024 contam metade, porque já ficam sob o aviso da cheia da lagoa: o foco é o risco escondido (seção 1.1). A nota é multiplicada por 1,25 se o curso ou o bairro aparece nos casos reais (seções 3.2 e 7 da pesquisa), por 1,15 se o canal chega a uma casa de bombas, por 1,2 se a sub-bacia não tem sensor e por 0,85 se a linha oficial do canal passa ao lado do canal real (seção 1.1). Ficam de fora os trechos a menos de 1 km de um sensor que já temos no mesmo curso (usamos 1,2 km de folga; ou a 400 m de qualquer sensor), e os pontos ficam a pelo menos 800 m um do outro (1,5 km no mesmo curso, no máximo 2 por curso e 3 por sub-bacia). Os 7 melhores viram pontos urbanos (prioridade 1 para os 3 primeiros). Somam-se pontos de **aviso antecipado** a montante e de **sub-bacia sem nenhum sensor**, que a contagem de casas não acha. O ponto final fica em cima da linha do curso, numa travessia de rua ou ponte a até 300 m quando existe (mais fácil de instalar e de manter, seção 5.6).

**Próximos da fila** (ficaram de fora só pelo limite de pontos): Arroio sem nome (Balneário dos Prazeres, 711 casas até 1 m, 711 fora do risco, 0 alagadas em 2024); Canal Espírito Santo (Valverde, 1049 casas até 1 m, 0 fora do risco, 1058 alagadas em 2024); Canal Pontal da Barra (Valverde, 738 casas até 1 m, 0 fora do risco, 1024 alagadas em 2024); Canal Pepino (Baixada, 500 casas até 1 m, 171 fora do risco, 0 alagadas em 2024).

## Domicílios por curso d'água (os 15 com mais casas até 1 m)

| Curso d'água | Sub-bacia | Domicílios até 1 m | Até 2 m | Alagados em 2024 (até 2 m) | Até 1 m fora do risco e não alagados | Escolas/saúde até 2 m |
|---|---|---|---|---|---|---|
| Canal Dunas - Arroio Pelotas | Bacia do Arroio Pepino | 2185 | 5050 | 178 | 1990 | 4 |
| Canal Ceval-Mauá | Bacia Arroio Stá.Barbara | 2013 | 2122 | 718 | 0 | 0 |
| Vala Juvenal F. Silva | Bacia do Arroio Fragata | 1830 | 2761 | 0 | 1708 | 1 |
| Canal São Francisco de Paula | Bacia do Arroio Pepino | 1703 | 2792 | 0 | 1703 | 3 |
| Arroios sem nome (vários, somados) | Bacia Arroio Stá.Barbara | 1151 | 1691 | 2 | 1149 | 1 |
| Canal da casa de bombas Leste | Bacia do Arroio Pepino | 1068 | 2834 | 215 | 0 | 2 |
| Canal Espírito Santo | Bacia Laranjal | 1049 | 1058 | 1058 | 0 | 0 |
| Canal Vila Peres | Bacia Arroio Stá.Barbara | 838 | 969 | 861 | 106 | 0 |
| Canal Sitio Floresta - Rural | Bacia Arroio Stá.Barbara | 822 | 988 | 0 | 822 | 0 |
| Canal Santa Bárbara | Bacia Arroio Stá.Barbara | 791 | 2028 | 722 | 108 | 2 |
| Canal Pontal da Barra | Bacia Laranjal | 777 | 1106 | 1063 | 0 | 0 |
| Canal da Vila Princesa | Bacia do Arroio Pelotas | 770 | 1134 | 0 | 770 | 2 |
| Vala Cond. Granada | Bacia Arroio Stá.Barbara | 708 | 773 | 0 | 708 | 0 |
| Canal região 8 | Bacia do Arroio Pelotas | 694 | 900 | 0 | 694 | 3 |
| Canal Rua 29 de Julho | Bacia Laranjal | 664 | 667 | 667 | 0 | 1 |

Sub-bacias oficiais sem nenhum sensor da plataforma: Bacia do Arroio Contagem, Bacia do Arroio Corrientes. A Bacia do Arroio Contagem continua sem ponto sugerido: a ponte da BR-116 sobre o Arroio Contagem (-31,57211 / -52,26284).

## Cuidados

- **MDT de 2015** (LIDAR 50 cm): aterros, obras e canais posteriores não aparecem.
- **Distância em linha reta** até o curso mais próximo, não o caminho real da água (não é um HAND completo). A altura sobre o leito diz quem fica embaixo d'água *se* o canal subir, não a chance de subir.
- Nos canais largos e com água (Arroio Pelotas, Santa Bárbara) o LIDAR mede a lâmina d'água de 2015, não o fundo.
- Algumas linhas oficiais passam ao lado do canal real (Granada, Ceval–Mauá, região 8, Sanga Funda, Verona 2 etc.): nesses trechos os números são os menos firmes e o ponto precisa ser conferido em campo.
- Casas = endereços de domicílio particular do CNEFE (Censo 2022), não pessoas; as coordenadas do CNEFE têm erro de alguns metros.
- Escolas e saúde herdam a cota do leito do endereço do CNEFE mais próximo (até 60 m).
- O trecho de ~1 km é uma divisão geométrica da linha, não a área de contribuição do ponto.
- Só 2 das 8 casas de bombas do SANEP têm coordenada, e as duas já ficam a menos de 1 km de sensores da plataforma (Anglo: Porto e Pepino; a sem nome: saída da barragem do Santa Bárbara). O nível do poço e a energia das outras 6 (Castilho, Doquinhas, Farroupilha, Leste, Olvebra, Pontal da Barra) continuam sendo prioridade, mas dependem da localização do SANEP.
- Travessias de rua vêm do OpenStreetMap: confirmar em campo se é ponte, bueiro ou galeria e se o órgão dono (Prefeitura, SANEP, DNIT) autoriza a instalação.
- Captação da ETA Moreira (Arroio Moreira, parou no ciclone de dez/2025): vale um sensor, mas não temos a coordenada da captação nos dados.
