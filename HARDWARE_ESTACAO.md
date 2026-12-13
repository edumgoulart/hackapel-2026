# Hardware da estação — proposta e revisão

Proposta de hardware que recebemos em 13/12/2026, seguida da revisão do que faz sentido e do que cada peça
mede para a plataforma. Valores e modelos são os da proposta; os pontos marcados "conferir" ainda não foram
verificados.

## 1. Custo unitário — estação completa padronizada (Fase 1)

Todas as unidades usam a mesma placa, a mesma caixa e o mesmo conjunto de sensores, com reserva de energia e
comunicação para receber a Câmera Edge AI na Fase 2.

| Componente | Modelo / especificação | Interface na STM32 | Custo est. (nacionalizado) |
|---|---|---|---|
| Placa principal | STM32 NUCLEO-L476RG (ou PCB própria com STM32L476) | Core (Cortex-M4) | R$ 180 |
| Conectividade celular | Modem NB-IoT (Quectel BG95-M3 ou SIM7080G) + antena Banda 28 | UART 1 (comandos AT) | R$ 250 |
| Nível de água | Radar mmWave 80 GHz DFRobot SEN0676 (0,15 a 40 m) | UART 2 (Modbus) | R$ 600 |
| Chuva + clima | Pluviômetro DFRobot SEN0575 (0,28 mm por basculada) + BME280 (temperatura, umidade, pressão) | I2C 1 (3,3 V) | R$ 350 |
| Vento (velocidade e direção) | Anemômetro SEN0483 + biruta SEN0482 + transceiver MAX3485 | UART 3 (RS485 Modbus) | R$ 950 |
| Energia e estrutura | Painel solar 20 W + bateria 12 V LiFePO4 + MOSFET/buck + caixa IP65 e suporte | Alimentação autônoma | R$ 1.170 |
| **Total unitário (Fase 1)** | Estação completa pronta para campo | — | **R$ 3.500** |
| Expansão (Fase 2) | Câmera Edge AI: visão computacional local para lixo em canais, envia só o % de obstrução | Módulo acoplável | futuro |

## 2. CAPEX, OPEX e retorno — kit piloto de 18 estações

Cobertura NB-IoT da TIM na Banda 28 (700 MHz), sem gateways.

| Item | Qtd. | Custo unit. | Subtotal | Detalhe |
|---|---|---|---|---|
| Estação completa padronizada (água 80 GHz + chuva + vento + clima + NB-IoT + solar) | 18 | R$ 3.500 | R$ 63.000 | 6 nas macrorregiões urbanas (Centro, Fragata, Areal, Laranjal, Porto/Balsa, Três Vendas) + 12 em pontos hidrológicos e de drenagem críticos (Canal São Gonçalo, Arroio Pelotas, Colônia Z3, dique da Estrada do Engenho, canais da Balsa / Mário Meneghetti) |
| Conectividade NB-IoT TIM (ano 1) | 18 chips | R$ 180/ano | R$ 3.240 | Chips M2M na Banda 28 |
| Instalação, suportes e integração com a COINPEL | 1 lote | R$ 13.760 | R$ 13.760 | Fixação, calibração inicial e integração no painel (Defesa Civil + COINPEL + SANEP) |
| **CAPEX total (piloto)** | 18 estações | — | **R$ 80.000** | 33% abaixo da solução proprietária (R$ 120 mil) |
| OPEX anual (ano 2 em diante) | 18 estações | R$ 555/ano | R$ 10.000/ano | Chips (R$ 3.240) + manutenção preventiva (limpeza de pluviômetros, revisão de anemômetros) |
| Perdas evitadas (multiplicador da ANA, 2025) | 18x a 41x | — | R$ 1,44 Mi a R$ 3,28 Mi | R$ 18 a R$ 41 evitados por R$ 1 investido em previsão no RS |

Argumentos da proposta para a banca:

- Malha de clima 3x mais densa para o modelo (vento, chuva, pressão e nível nos 18 pontos, em vez de 6).
- Manutenção simples para a COINPEL: uma placa, um firmware, peças iguais em toda a cidade.
- Fase 2 sem retrabalho: a câmera é acoplada nas estações que já estão nos pontos de drenagem.

## 3. Conferência das contas

| Conta | Resultado |
|---|---|
| 180 + 250 + 600 + 350 + 950 + 1.170 | R$ 3.500 ✔ |
| 18 × R$ 3.500 | R$ 63.000 ✔ |
| 63.000 + 3.240 + 13.760 | R$ 80.000 ✔ |
| 80.000 / 120.000 | 67% → 33% abaixo ✔ |
| 18 × R$ 555 | R$ 9.990 ≈ R$ 10.000 ✔ |
| 80.000 × 18 e × 41 | R$ 1,44 Mi e R$ 3,28 Mi ✔ |

## 4. O que cada peça mede e o que a plataforma faz com isso

| Peça | Mede | Na plataforma hoje | Vale? |
|---|---|---|---|
| Radar 80 GHz | Distância até a superfície; nível = altura de montagem − distância | `nivel_m`: curva, previsão de quando chega nas casas, mancha no mapa | **É o coração.** Sem contato com a água: não suja, não entorta com lixo. Como o modelo de canal usa a subida acima do normal (mediana de 7 dias), não precisa nivelar o zero de cada estação. |
| Pluviômetro | Chuva no ponto | `chuva_mm`: entra na previsão de subida | **Sim.** Hoje a previsão usa a chuva do Open-Meteo (modelo); chuva medida no local melhora. |
| BME280 | Temperatura, umidade, pressão | Ainda não recebe; vem do Open-Meteo | **Barato, ajuda pouco.** Dentro da caixa IP65 mede a caixa, não o ar: precisa de abrigo ventilado. Queda de pressão serve de sinal de temporal. |
| Anemômetro + biruta | Velocidade, rajada, direção | Ainda não recebe; vem do Open-Meteo | **Só nas estações de lagoa** (ver 5.1). |
| Modem NB-IoT | Envia os dados; informa o sinal | `sinal_dbm`: cartão Sensor | Sim. |
| Bateria + solar | Carga | `bateria_pct`: cartão Sensor | Sim. |
| Câmera (Fase 2) | % de obstrução por lixo | Já existe a fonte `ia_camera` com `confianca`; o "% obstruído" precisa de campo novo | Faz sentido como fase 2. |

## 5. O que mudar

### 5.1 Vento só nas estações de lagoa

É o item mais caro (R$ 950) e o menos ligado a alagamento de canal.

- O vento importa no São Gonçalo, no Laranjal, no Pontal e na Z3: vento sul/sudoeste represa a Lagoa dos
  Patos e a água sobe. O cartão Vento já mostra esse aviso.
- Num canal urbano, preso a uma ponte a 2–3 m de altura entre casas, o anemômetro mede turbulência de rua.
  O padrão meteorológico é 10 m de altura em área aberta. Isso enfraquece o argumento de prever destelhamento
  e queda de árvore, que a plataforma também não faz (a banca pode cobrar).
- Proposta: mesma placa e mesma caixa em todas, conector RS485 pronto, anemômetro montado só nas 4–6
  estações de lagoa. A padronização continua de pé.
- Economia: 12 × R$ 950 ≈ **R$ 11.400** (cerca de 4 estações de nível e chuva a mais).

### 5.2 Outros pontos

- **Radar (conferir):** se a saída do SEN0676 for RS485, como a do anemômetro, também precisa de transceiver
  (MAX3485). A especificação veio cortada depois de "0,15 a 40 m" (faltou a precisão).
- **Modem:** preferir o BG95-M3, que tem 2G de reserva; o SIM7080G não tem. Confirmar com a TIM a
  cobertura NB-IoT Banda 28 nos pontos rurais (Z3, Arroio Pelotas).
- **Queda de rede:** na enchente de 2024 faltou luz nas torres. O firmware deve guardar as leituras com a
  hora e mandar tudo junto quando a rede voltar. A plataforma já aceita: a ingestão recebe lote de até
  10 mil leituras com horário.
- **Pluviômetro fora da ponte:** embaixo de árvore ou junto de estrutura mede errado, e entope com folha
  (por isso a limpeza no OPEX é necessária).
- **Colônia Z3:** a Defesa Civil do RS já tem estação de nível, chuva e vento lá (DCRS-00039 / ANA 87953000,
  ver `dados_processados/sensores_pelotas.csv`). Vale usar os dados dela e pôr a nossa em outro ponto.

## 6. Antes da banca

- **OPEX:** tirando os chips, sobram ~R$ 6.760/ano para 18 estações (~R$ 375 por estação). Pouco se cada
  visita precisa de equipe e carro; deixar margem.
- **Multiplicador da ANA (R$ 18 a R$ 41 por R$ 1):** ter a fonte exata (documento e página). Sem ela, a
  conta de R$ 1,44 a 3,28 Mi perde força.
- **"Malha 3x mais densa para o ML":** vale para chuva e nível; para vento, não (ver 5.1).

## 7. O que falta na plataforma para receber tudo

Hoje a leitura tem `nivel_m`, `chuva_mm`, `sinal_dbm` e `bateria_pct`. Para gravar o que a estação mede de
clima seriam 6 campos opcionais a mais: temperatura, umidade, pressão, vento, rajada e direção.
