# Versão com rede CAN

Duas caixas, cada uma com uma placa ESP32-PICO-D4 (o mesmo modelo nas duas), ligadas por uma rede CAN.
No KiCad é um projeto só (`kicad/agrale`) com três folhas: Chicote, Caixa traseira e Caixa da frente; as peças da frente usam a série 200 (U202 = ESP32 da frente).
As placas são `kicad/agrale.kicad_pcb` (traseira) e `kicad/frente/frente.kicad_pcb` (frente).

- **Caixa traseira** (perto da bateria): alimentação geral, ignição, ventoinha, sensores do motor e do tanque,
  luzes da rabeta (setas e freio), mostrador de combustível e buzina (os dois no quadro, na aba do tanque).
- **Caixa da frente** (atrás do farol, gira com o guidão): farol, posição, setas dianteiras, painel e leitura dos
  punhos. Farol, setas dianteiras e punhos **encaixam direto na caixa** (conectores Deutsch na parede, sem chicote);
  só o painel tem um chicote curto (J4).

Objetivo: o mínimo de fios pela articulação do guidão. Antes eram 13 fios (~9 mm de feixe). Agora passam:

| Pela articulação | Bitola | Para quê |
|---|---|---|
| Tronco (J5): FRENTE_12V | 1,5 mm² | Alimentação da caixa da frente (fusível F3 15 A na caixa traseira, depois da ignição) |
| Tronco (J5): GND | 1,5 mm² | Retorno da frente (emenda de terra) |
| Tronco (J5): CDI_CORTE | 0,5 mm² | Corta-corrente: do punho direito, atravessa a placa da frente (só cobre) e vai ao CDI; desligar o motor não depende de eletrônica |
| Cabo CAN (J12 ↔ J6) | cabo pronto | Rede CAN em cabo próprio, separado do tronco (ver abaixo) |

O tronco e o cabo CAN correm no mesmo conduíte, longe do cabo de vela e dos fios do estator.

## Quem faz o quê

| Função | Caixa | Como |
|---|---|---|
| Ignição (chave principal U3), fusíveis, bateria (J3, cabo próprio) | traseira | como antes |
| Ventoinha (PWM) + comparador de reserva a ~105 °C | traseira | o comparador continua independente do ESP32 |
| Termômetro, sensor de combustível, ajuste (trimpot), tensão da bateria, temperatura da caixa | traseira | leituras do ESP32 de trás, enviadas pela rede |
| Sensores de neutro e de óleo | traseira | entradas do ESP32 de trás, enviadas ao painel pela rede |
| Setas traseiras E/D, luz de freio | traseira | chaves PROFET comandadas pelo ESP32 de trás |
| Luz de freio pelo pedal traseiro | traseira | interruptor ligado direto na lâmpada (funciona sem eletrônica) |
| Mostrador de combustível (aba do tanque) | traseira | escada de 8 degraus (sensor virtual 0–190 Ω) por um 74HC595; a leitura do sensor nem passa pela rede |
| Válvula termostática elétrica (VW/Audi 5Q0906457, no lugar do termostato, na mangueira de 3/4") | traseira | chave PROFET U15 fecha a válvula com o motor frio e abre perto da temperatura do termostato original; acima de ~106 °C o comparador força a abertura (trava Q55), mesmo com o ESP32 travado |
| Buzina (no quadro, perto do mostrador) | traseira | chave PROFET U14; o botão do punho é lido pela frente e chega pela rede |
| Farol baixo / alto, posição | frente | chaves PROFET; o farol baixo fica **ligado por padrão** no hardware |
| Setas dianteiras E/D | frente | chaves PROFET; o ESP32 da frente faz o pisca e avisa a traseira a cada troca |
| Luzes do painel: reserva, óleo, neutro | frente | 74HC595 + transistores |
| Indicadores de farol alto, posição e setas | frente | nas mesmas saídas das lâmpadas |
| Comandos: seletor de farol, setas, freio dianteiro, buzina | frente | entradas do ESP32 da frente (o punho chaveia 12 V, com corrente de limpeza nos contatos) |
| ACC_F (punhos e painel) | frente | chave PROFET ligada por padrão, funciona como fusível eletrônico |

## Conectores

| Caixa | Conector | Liga em |
|---|---|---|
| traseira | J1 DT04-12PA | sensores, luzes da rabeta, ventoinha, comando da ignição |
| traseira | J2 DT04-4P | alimentação da frente (FRENTE_12V), mostrador, buzina, válvula termostática |
| traseira | J3 DTP04-2P | cabo da bateria (BAT+ pelo fusível principal, GND) |
| traseira | J6 M12 5 pinos | cabo CAN |
| frente | J4 DT04-08PA | chicote do painel |
| frente | J5 DT04-3P | tronco: FRENTE_12V, GND, corta-corrente |
| frente | J7 / J8 | farol (alto/baixo) / luz de posição — encaixe direto |
| frente | J13 / J14 | setas dianteiras esquerda / direita — encaixe direto |
| frente | J9 / J10 | punho esquerdo (Crosser 150) — encaixe direto |
| frente | J11 | punho direito (freio dianteiro, corta-corrente) — encaixe direto |
| frente | J12 M12 5 pinos | cabo CAN |

## Cabo da rede CAN

Para ~1,5 m dentro da moto o que importa eletricamente é o **par trançado**; a blindagem é opcional (o CAN é
diferencial e a norma J1939/15 usa par sem blindagem). O que decide o cabo é a parte mecânica: ele dobra na
articulação do guidão, pega água, óleo e vibração. Por isso a escolha é um **cabo CAN pronto, padrão
CANopen/DeviceNet/NMEA 2000**:

- conector **M12 código A, 5 pinos**, moldado e vedado (IP67/IP68), com conector de painel nas duas caixas;
- capa de **PUR** própria para esteira porta-cabos (aguenta dobrar milhões de vezes), blindado, par de dados trançado;
- pinagem padrão: 1 malha, 2 V+ (sem uso aqui), 3 V− (terra de referência), 4 CAN_H, 5 CAN_L;
- exemplos: Lapp UNITRONIC BUS CAN M12, Phoenix Contact SAC-5P-M12MS…-920, Belden/Lumberg 0935 253…, ou cabos
  NMEA 2000 "Micro-C" de loja náutica (mesmo padrão físico).

A malha e o terra do cabo vão ao GND só na caixa traseira (R180/R181); na frente, o terra do cabo vai ao GND (R380)
e a malha só por um capacitor (C380), para não fechar laço de terra.

Alternativa barata: dois fios GXL 0,5 mm² trançados (~1 volta a cada 3 cm) num conector Deutsch DT de 2 vias.
Como os fios do cabo são soldados na placa, trocar o tipo de conector da parede não muda a placa.

## Se algo falhar

| Falha | Comportamento |
|---|---|
| Rede CAN cai ou rompe | Cada caixa segue sozinha. Frente: farol baixo (ou alto, pelo seletor) e setas dianteiras funcionam; luzes do painel que dependem de trás apagam e a de reserva pisca avisando. Trás: setas traseiras, freio pelo manete e buzina param; freio pelo pedal funciona |
| ESP32 da frente trava | Farol baixo liga sozinho (hardware). Painel e setas dianteiras param; buzina para (o botão é lido pela frente) |
| ESP32 de trás trava | Ventoinha liga e a válvula termostática abre pelo comparador acima de ~106 °C (se o ESP32 reiniciar, a válvula abre na hora: é normalmente aberta). Ignição e freio pelo pedal funcionam. Setas traseiras, mostrador e buzina param |
| Corta-corrente | Fio direto até o CDI (só atravessa a placa da frente como cobre), nunca passa pela rede |

## Mensagens da rede (firmware, a escrever)

500 kbit/s.

| ID | De | Conteúdo | Período |
|---|---|---|---|
| 0x100 | trás | motor rodando, neutro, óleo, reserva, temperatura da água, estado da válvula termostática, tensão da bateria, avisos | 100 ms |
| 0x200 | frente | seletor de farol, setas E/D, freio dianteiro, botão da buzina, pisca aceso agora (sincroniza as setas traseiras) | 50 ms e a cada mudança |
| 0x7xx | ambas | diagnóstico (lâmpada queimada, temperatura das caixas, versão do firmware) | 1 s |

Cada caixa considera a rede perdida se ficar 300 ms sem mensagem da outra e entra no comportamento de falha acima.

## Pinos do ESP32

Mesmos 19 sinais disponíveis na placa (GPIO6–11, 16 e 17 não existem no PICO-D4).

| GPIO | Traseira | Frente |
|---|---|---|
| 0 | CAL (botão, BOOT) | CAL (botão, BOOT) |
| 4 | SETA_TE_CTL | SETA_E_CTL |
| 13 | SETA_TD_CTL | SETA_D_CTL |
| 14 | FREIO_CTL | POSICAO_CTL |
| 15 | TEMP_CAIXA | ENT_BUZINA |
| 18 | ENT_NEUTRO | 595_CLK |
| 19 | ENT_OLEO | 595_LATCH |
| 21 | CAN_TX | CAN_TX |
| 22 | CAN_RX | CAN_RX |
| 23 | 595_DADOS (mostrador e buzina) | 595_DADOS (painel) |
| 25 | 595_CLK | ALTO_CTL |
| 26 | FAN_CTL | BAIXO_CTL (desliga o farol baixo) |
| 27 | 595_LATCH | ENT_SETA_D |
| 32 | ADC_COMB | ENT_ALTO |
| 33 | NTC_RAW | ENT_SETA_E |
| 34 | ADC_NTC | SETA_IS (corrente das setas) |
| 35 | ADC_SET | ADC_VBAT_F |
| 36 | ADC_VBAT | TEMP_CAIXA_F |
| 39 | SETA_SENSE (corrente das setas) | ENT_FREIO_D |

## Válvula termostática

- Peça: **VW/Audi 5Q0906457** (válvula de controle de líquido de arrefecimento da plataforma MQB: Golf 7, Jetta, Tiguan, A3 8V, A1; não confundir com a bomba auxiliar 5Q0965567). Solenoide 12 V, ~1,3 A, versão de **2 bicos**.
- **Normalmente aberta**: sem energia o líquido passa (falha segura: o motor esfria). A caixa traseira só energiza (fecha) com o motor frio.
- Firmware: fecha abaixo de ~75 °C e abre acima de ~82 °C, em pulsos à medida que esquenta (imita a abertura gradual do termostato); abre se o sensor de temperatura falhar ou a leitura sair da faixa.
- Trava no hardware: TERMO_OUT do comparador U8 (o mesmo da ventoinha) liga Q55 e zera a entrada da U15 acima de ~106 °C (simulado: abre a 105,9 °C, libera a 102,5 °C).
- Diagnóstico: o IS da U15 divide o resistor de leitura das setas; o ESP32 liga o DEN (U13 QC) só com as setas apagadas para medir a bobina.
- Conector: a válvula tem 2 pinos chatos; no chicote vai o **plugue VW 8K0973702** (carcaça de 2 vias com vedação) com **2 fios de reparo VW 000979025E** (terminal já crimpado), emendados nos fios do chicote. É o mesmo plugue de várias válvulas e sensores VW de 2 vias, fácil de achar em autopeças pelo código. Conferir o encaixe na válvula antes de montar.
- Montagem: no lugar do termostato, na mangueira de 3/4"; manter um furo de sangria de 2–3 mm (ou desvio fino) para o líquido do motor não ficar parado.

## Pendências desta versão

- Firmware das duas placas (não começado).
- Placa ESP32 real: medidas e posição dos pinos (footprint provisório nas duas caixas).
- Mostrador: se for do tipo térmico, a escada vira 1 transistor com PWM.
- Caixa da frente: vedação e fixação atrás do farol (ela gira com o guidão); 9 conectores na parede.
- Válvula termostática: antes de instalar, teste do sopro (sem energia passa ar, com 12 V fecha), medir o diâmetro do bico e confirmar a corrente da bobina.
- Pino 3 do J9 (punho esquerdo) ligado ao ACC_F como no desenho original: confirmar a função no punho da Crosser 150.
