# Versão com rede CAN

Duas caixas, cada uma com uma placa ESP32-PICO-KIT V4.1 (chip ESP32-PICO-D4, o mesmo modelo nas duas), ligadas por uma rede CAN.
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
| Neutro (fio N do sensor de marcha) e sensor de óleo | traseira | entradas do ESP32 de trás, enviadas ao painel pela rede |
| Setas traseiras E/D, luz de freio | traseira | chaves PROFET comandadas pelo ESP32 de trás |
| Luz de freio pelo pedal traseiro | traseira | interruptor ligado direto na lâmpada (funciona sem eletrônica) |
| Mostrador de combustível (aba do tanque) | traseira | escada de 8 degraus (sensor virtual 0–190 Ω) por um 74HC595; a leitura do sensor nem passa pela rede. Sensor medido no tanque: **vazio = 190 Ω, cheio = 0 Ω** (montado invertido). Mostrador eletrônico de 52 mm (9–32 V, ≤100 mA) na escala 0–190 Ω com **0 Ω = vazio** (testado): o firmware inverte a leitura. Rabicho de 5 fios: preto massa, vermelho +12 V, azul sinal, amarelo iluminação (emendado no vermelho), branco ajuste de cor (isolado) |
| Buzina (no quadro, perto do mostrador) | traseira | chave PROFET U14; o botão do punho é lido pela frente e chega pela rede |
| Farol baixo / alto, posição | frente | chaves PROFET; o farol baixo fica **ligado por padrão** no hardware |
| Setas dianteiras E/D | frente | chaves PROFET; o ESP32 da frente faz o pisca e avisa a traseira a cada troca |
| Luzes do painel: reserva, óleo, neutro | frente | 74HC595 + transistores |
| Indicadores de farol alto, posição e setas | frente | nas mesmas saídas das lâmpadas |
| Mostrador de marcha (perto do painel) | nenhuma | ligado direto no sensor de marcha do câmbio (7 fios: N e 1ª–6ª, cada um fecha para a massa com a marcha engatada) e no ACC_F; o fio N é dividido com a caixa traseira (luz de neutro) |
| Comandos: seletor de farol, setas, freio dianteiro, buzina | frente | entradas do ESP32 da frente (o punho chaveia 12 V, com corrente de limpeza nos contatos) |
| ACC_F (punhos e painel) | frente | chave PROFET ligada por padrão, funciona como fusível eletrônico |

## Conectores

| Caixa | Conector | Liga em |
|---|---|---|
| traseira | J1 DT04-12PA | sensores, luzes da rabeta, ventoinha, comando da ignição |
| traseira | J2 DT04-4P | alimentação da frente (FRENTE_12V), mostrador, buzina |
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
| ESP32 de trás trava | Ventoinha liga pelo comparador acima de ~105 °C. Ignição e freio pelo pedal funcionam. Setas traseiras, mostrador e buzina param |
| Corta-corrente | Fio direto até o CDI (só atravessa a placa da frente como cobre), nunca passa pela rede |

## Mensagens da rede (firmware, a escrever)

500 kbit/s.

| ID | De | Conteúdo | Período |
|---|---|---|---|
| 0x100 | trás | motor rodando, neutro, óleo, reserva, temperatura da água, tensão da bateria, avisos | 100 ms |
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

## Pendências desta versão

- Firmware das duas placas (não começado).
- Placa ESP32: é a **Espressif ESP32-PICO-KIT V4.1** nas duas caixas (footprint com as medidas reais: 52 × 20,3 mm, 2 × 17 pinos a 17,78 mm). Ela recebe 5 V da caixa: não ligar o USB com a caixa energizada (para gravar, desligar a chave ou tirar a placa). Pinos livres para o futuro: GPIO2, GPIO5, GPIO9, GPIO10, GPIO37 e GPIO38 (estes dois só entrada, com ADC1); evitar o GPIO12 (precisa estar em 0 ao ligar).
- Mostrador de marcha: comprar um que leia um fio por posição ligado à massa (N e 1–6); o comprado (2 sensores magnéticos na alavanca, conta as trocas) não lê o sensor de 7 fios. Confirmar que a entrada N aceita os 12 V da limpeza da caixa traseira (3,3 kΩ). Conferir o sensor com o multímetro (só o fio da marcha engatada fecha com a massa).
- Caixa da frente: vedação e fixação atrás do farol (ela gira com o guidão); 9 conectores na parede.
- Pino 3 do J9 (punho esquerdo) ligado ao ACC_F como no desenho original: confirmar a função no punho da Crosser 150.
