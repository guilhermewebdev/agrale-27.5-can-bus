# Versão com rede CAN

Duas caixas com a **mesma controladora genérica** (ESP32-S3-WROOM-1, projeto `kicad/controladora`, ver
[CONTROLADORA.md](CONTROLADORA.md)), ligadas por uma rede CAN. O que cada fio faz é configuração do firmware de cada
caixa; o chicote adaptador de cada uma liga os componentes da moto aos 4 conectores da placa (J1–J4 na traseira, J5–J8
na frente, folha Chicote do projeto `kicad/agrale`).

> As seções **Conectores** e **Pinos do ESP32-S3** abaixo descrevem as placas específicas de cada caixa (branch `main`).
> Nesta branch valem a pinagem e o mapa de GPIO de CONTROLADORA.md; a divisão de funções, o cabo CAN, as mensagens e os
> alertas continuam valendo.

- **Caixa traseira** (perto da bateria): ventoinha, sensores do motor e do tanque, luzes da rabeta (setas e freio),
  mostrador de combustível, buzina, ACC e AUX.
- **Caixa da frente** (atrás do farol, gira com o guidão): farol, posição, setas dianteiras, painel e leitura dos
  punhos, tudo pelo chicote adaptador da frente.

Objetivo: o mínimo de fios pela articulação do guidão. Passam (contagem em `chicote-montagem/passagens.tsv`):

| Pela articulação | Bitola | Para quê |
|---|---|---|
| BAT+ | 2,5 mm² | Alimentação da controladora da frente, direto da bateria (fusível próprio no porta-fusível do chicote) |
| GND | 1,5 mm² | Retorno da frente (emenda de terra) |
| CHAVE | 0,5 mm² | Ignição: acorda a controladora da frente (a placa só liga pela chave) |
| CDI_CORTE | 0,5 mm² | Corta-corrente: do punho direito direto ao CDI, sem passar por placa; desligar o motor não depende de eletrônica |
| MARCHA1–6, NEUTRO | 0,5 mm² | Sensor de marcha original → mostrador de marcha no painel (sem placa no caminho) |
| Cabo CAN (J2 ↔ J6) | cabo pronto | Rede CAN em cabo próprio, separado do tronco (ver abaixo) |

O tronco e o cabo CAN correm no mesmo conduíte, longe do cabo de vela e dos fios do estator.

## Quem faz o quê

| Função | Caixa | Como |
|---|---|---|
| Ignição (chave principal U3), fusíveis, bateria (J3, cabo próprio) | traseira | como antes |
| Ventoinha (PWM) + comparador de reserva a ~99 °C | traseira | o comparador continua independente do ESP32 |
| Termômetro, sensor de combustível, tensão da bateria, temperatura da caixa | traseira | leituras do ESP32 de trás, enviadas pela rede |
| Motor girando, rotação e carga da bateria | traseira | pulsos da fase do estator (ramal com resistor de proteção, entrada no GPIO8) + tensão da bateria; ver "Alertas" |
| Neutro (fio N do sensor de marcha) e sensor de óleo | traseira | entradas do ESP32 de trás, enviadas ao painel pela rede |
| Setas traseiras E/D, luz de freio | traseira | chaves PROFET comandadas pelo ESP32 de trás |
| Luz de freio pelo pedal traseiro | traseira | interruptor ligado direto na lâmpada (funciona sem eletrônica) |
| Mostrador de combustível (aba do tanque) | traseira | escada de 8 degraus (sensor virtual 0–190 Ω) por um 74HC595; a leitura do sensor nem passa pela rede. Sensor medido no tanque: **vazio = 190 Ω, cheio = 0 Ω** (montado invertido). Mostrador eletrônico de 52 mm (9–32 V, ≤100 mA) na escala 0–190 Ω com **0 Ω = vazio** (testado): o firmware inverte a leitura. Rabicho de 5 fios: preto massa, vermelho +12 V, azul sinal, amarelo iluminação (emendado no vermelho), branco ajuste de cor (isolado) |
| Buzina (no quadro, perto do mostrador) | traseira | chave PROFET U14; o botão do punho é lido pela frente e chega pela rede |
| Farol baixo / alto, posição | frente | chaves PROFET; o farol baixo fica **ligado por padrão** no hardware |
| Setas dianteiras E/D | frente | chaves PROFET; o ESP32 da frente faz o pisca e avisa a traseira a cada troca |
| Luzes do painel: reserva (só combustível), óleo, neutro | frente | 74HC595 + transistores |
| Luz de alerta vermelha (no painel) | frente | 74HC595 + transistores; falhas das duas caixas (ver "Alertas") |
| Indicadores de farol alto, posição e setas | frente | nas mesmas saídas das lâmpadas |
| Mostrador de marcha (perto do painel) | nenhuma | ligado direto no sensor de marcha original da Agrale, no câmbio (7 fios: N e 1ª–6ª, cada um fecha para a massa com a marcha engatada) e no ACC_F; o fio N é dividido com a caixa traseira (luz de neutro) |
| Comandos: seletor de farol, setas, freio dianteiro, buzina | frente | entradas do ESP32 da frente (o punho chaveia 12 V, com corrente de limpeza nos contatos) |
| ACC_F (punhos e painel) | frente | chave PROFET ligada por padrão, funciona como fusível eletrônico |

## Conectores

| Caixa | Conector | Liga em |
|---|---|---|
| traseira | J1 Mini-Fit Jr. 12 vias | sensores, luzes da rabeta, ventoinha, comando da ignição |
| traseira | J2 Mini-Fit Jr. 6 vias | alimentação da frente (FRENTE_12V), mostrador, buzina, sinal do estator e AUX (pino 4: sensor de presença e botão de ignição, pelo PTC F7 de 0,5 A da caixa; pino 6 livre) |
| traseira | J3 soldado (2,5 mm²) | cabo da bateria (BAT+ pelo fusível principal, GND) |
| traseira | J6 M12 5 pinos na parede → Micro-Fit 3.0 6 vias na placa | cabo CAN |
| frente | J4 Mini-Fit Jr. 12 vias | chicote do painel e luz de alerta (pinos 10, 11 e 12 livres) |
| painel | X_ALERTA DT04-2P | luz de alerta (+ ACC_F, − alerta) |
| frente | J5 Mini-Fit Jr. 4 vias | tronco: FRENTE_12V, GND, corta-corrente |
| frente | J7 Mini-Fit Jr. 4 vias | farol alto/baixo |
| frente | J8 Mini-Fit Jr. 2 vias | luz de posição |
| frente | J9 / J10 Mini-Fit Jr. 4 / 6 vias | punho esquerdo |
| frente | J11 Mini-Fit Jr. 4 vias | punho direito |
| frente | J12 M12 5 pinos → Micro-Fit 3.0 6 vias | cabo CAN |
| frente | J13 / J14 Mini-Fit Jr. 2 vias | setas dianteiras esquerda / direita |

Os conectores Molex ficam dentro das caixas. Os rabichos dos componentes atravessam prensa-cabos e terminam nas contrapartes dos conectores existentes. O M12 do CAN fica na parede e usa um rabicho interno curto. Veja o guia do chicote para pinagem e crimpagem.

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
| Rede CAN cai ou rompe | Cada caixa segue sozinha. Frente: farol baixo (ou alto, pelo seletor) e setas dianteiras funcionam; luzes do painel que dependem de trás apagam e a luz de alerta pisca (código: rede perdida). Trás: setas traseiras, freio pelo manete e buzina param; freio pelo pedal funciona |
| ESP32 da frente trava | Farol baixo liga sozinho (hardware). Painel e setas dianteiras param; buzina para (o botão é lido pela frente) |
| ESP32 de trás trava | Ventoinha liga pelo comparador acima de ~99 °C. Ignição e freio pelo pedal funcionam. Setas traseiras, mostrador e buzina param |
| Corta-corrente | Fio direto até o CDI (só atravessa a placa da frente como cobre), nunca passa pela rede |

## Mensagens da rede (firmware, a escrever)

500 kbit/s.

| ID | De | Conteúdo | Período |
|---|---|---|---|
| 0x100 | trás | motor girando e rotação (estator), carga da bateria (normal / sem carga / sobrecarga), neutro, óleo, reserva, temperatura da água, tensão da bateria, falhas ativas | 100 ms |
| 0x200 | frente | seletor de farol, setas E/D, freio dianteiro, botão da buzina, pisca aceso agora (sincroniza as setas traseiras) | 50 ms e a cada mudança |
| 0x7xx | ambas | diagnóstico (lâmpada queimada, temperatura das caixas, versão do firmware) | 1 s |
| 0x7E0–0x7EF | ferramenta ↔ caixa | serviço: pedido e resposta de diagnóstico e atualização do firmware (ISO-TP: o arquivo vai em blocos para a partição livre; só com o motor parado) | sob demanda |

Cada caixa considera a rede perdida se ficar 300 ms sem mensagem da outra e entra no comportamento de falha acima.

## Pinos do ESP32-S3

Módulo ESP32-S3-WROOM-1 nas duas caixas. Leituras analógicas no ADC1 (GPIO1–10, funciona com o Bluetooth ligado); GPIO19/20 são o USB nativo e o cabo USB-C também alimenta a placa. Para primeira gravação em flash vazia ou recuperação, a Espressif especifica forçar o modo de download pelo GPIO0 durante o reset. A revisão atual precisa prever acesso a GPIO0 e EN; GPIO3, 45 e 46 configuram a partida e ficam livres. Livres para o futuro: GPIO35–37, 39–42, 47 e 48.

| GPIO | Traseira | Frente |
|---|---|---|
| 0 | Strap de boot, sem acesso de serviço | Strap de boot, sem acesso de serviço |
| 1 | ADC_NTC (termômetro) | SETA_SENSE (corrente das setas) |
| 2 | ADC_COMB (combustível) | ADC_VBAT_F |
| 4 | NTC_RAW | TEMP_CAIXA_F |
| 5 | ADC_VBAT | ENT_ALTO |
| 6 | SETA_SENSE (corrente das setas) | ENT_SETA_E |
| 7 | TEMP_CAIXA | ENT_SETA_D |
| 8 | ENT_ESTATOR (pulsos da fase do estator) | ENT_FREIO_D |
| 9 | ENT_NEUTRO | ENT_BUZINA |
| 10 | ENT_OLEO | SETA_E_CTL |
| 11 | SETA_TE_CTL | SETA_D_CTL |
| 12 | SETA_TD_CTL | ALTO_CTL |
| 13 | FREIO_CTL | BAIXO_CTL (desliga o farol baixo) |
| 14 | FAN_CTL | POSICAO_CTL |
| 15 | CAN_TX | CAN_TX |
| 16 | CAN_RX | CAN_RX |
| 17 | 595_DADOS (mostrador e buzina) | 595_DADOS (painel) |
| 18 | 595_CLK | 595_CLK |
| 19 | USB D− | USB D− |
| 20 | USB D+ | USB D+ |
| 21 | 595_LATCH | 595_LATCH |
| 38 | LED_ST | LED_ST |

## Alertas (luz vermelha)

Uma **luz vermelha genérica** (sinaleiro LED 12 V de 12 mm, IP67, liso ou com "!", **de alto brilho**) no painel,
comandada pela caixa da frente com as falhas que chegam das duas caixas. A luz diz **o quão grave**; o que é,
com os valores, aparece no **diagnóstico por Bluetooth**.

| Situação | Luz |
|---|---|
| Teste ao ligar a chave | acesa 2 s |
| **Falha grave — pare agora** | **acesa fixa** |
| Falha leve — atenção | piscando (0,5 s) |
| Falha que some sozinha | apaga (fica no histórico) |

| Falha | Gravidade | Detecção |
|---|---|---|
| Temperatura da água muito alta (> limite do firmware) ou ventoinha sem efeito com o motor quente | **grave** | termômetro + corrente da ventoinha |
| Sobrecarga: bateria acima de ~15,2 V (regulador com defeito) | **grave** | tensão da bateria |
| Sem carga: motor girando e bateria abaixo de ~13 V por mais de ~10 s (estator ou regulador) | leve | pulsos do estator + tensão |
| Estator sem pulsos com a chave ligada depois da partida (estator queimado ou ramal rompido) | leve | pulsos do estator |
| Sensor de temperatura aberto ou em curto (ventoinha forçada ligada) | leve | termômetro (NTC_RAW) |
| Rede CAN perdida | leve | 300 ms sem mensagem |
| Caixa muito quente (> ~80 °C) | leve | NTC da caixa |
| Lâmpada queimada (setas, válvula) | leve | corrente das chaves (IS) |

- **Temperatura de trabalho do motor** (Agrale M190W, projeto Cagiva da Aletta Rossa/Elefant 200: 190 cc, 67 × 54 mm,
  cilindro de alumínio com Nikasil): a faixa boa para um 2 tempos é **60–75 °C** na água. Referências: Cagiva Mito 125
  (termostato a ~65 °C), Yamaha DT125R (63–67 °C), Aprilia RS250 (50 °C), Rotax 125 MAX (líquido entre 35 e 85 °C).
  Frio demais (< ~45 °C) com carga forte: o pistão dilata antes do cilindro e pode engripar; quente demais (> ~85–90 °C):
  detonação e engripamento a quente. Por isso: ventoinha 82/75 °C, alerta 92 °C, comparador de hardware ~99 °C
  (os dois primeiros ajustáveis pelo app depois de medir a moto rodando).
- **Motor frio:** abaixo de ~45 °C depois da partida o app mostra "motor frio, não acelerar forte" (não é falha: a luz
  de alerta não acende). Lido pelo canal direto do sensor (NTC_RAW), porque o canal amplificado só cobre de 60 a 130 °C.
- **Luz do óleo continua separada** (sensor direto; num 2 tempos, sem óleo o motor trava). A **reserva** volta a ser só combustível.
- **Farol:** depois da primeira partida (primeiros pulsos do estator) o farol fica aceso até desligar a chave; só antes
  da partida fica a luz de posição. Nenhuma falha de carga ou do estator apaga o farol.
- **Histórico de falhas** guardado na memória do ESP32 (sobrevive a desligar): falha, valores no momento, duração.
- **Diagnóstico por Bluetooth** ([BLUETOOTH.md](BLUETOOTH.md): falhas, parâmetros, horímetro e manutenção) no ESP32 da frente (BLE "serial", lido em qualquer app de terminal Bluetooth no começo;
  depois um app próprio): falhas ativas, histórico, leituras ao vivo (temperatura, tensão, rotação, carga).
- **Parâmetros no firmware** (sem trimpot): temperatura de ligar a ventoinha, limites de tensão.
  Mudanças só com o motor parado, com limites conferidos; as proteções de hardware (comparador a ~99 °C) não dependem deles.

**Sem buzzer:** os buzzers à venda (inclusive os que já vêm com luz) têm som de alarme de ré, alto demais para um
aviso; a luz de alto brilho no campo de visão basta. Se um dia quiser som, a caixa da frente ainda tem saídas livres
no 74HC595 e o J4 tem pinos livres.

## Pendências desta versão

- Firmware das duas placas (não começado); os alertas acima são a especificação.
- Comprar o sinaleiro LED vermelho de 12 mm (12 V, IP67) de alto brilho; definir o lugar no painel (no campo de visão).
- ESP32: **módulo ESP32-S3-WROOM-1-N8** soldado pela JLCPCB nas duas caixas, com a antena na borda de cima da placa (área sem cobre embaixo dela) e **USB-C vertical** na placa: um cabo USB-C comum alimenta e grava, sem botão (USB nativo do ESP32-S3). Firmware no dia a dia pelo **Bluetooth**; pela rede CAN, opcional, na oficina. Códigos LCSC a conferir. As duas ESP32-PICO-KIT servem para começar o firmware; para os pinos e o USB finais, uma placa de desenvolvimento ESP32-S3.
- Mostrador de marcha: comprar um que leia um fio por posição ligado à massa (N e 1–6); o comprado (2 sensores magnéticos na alavanca, conta as trocas) não lê o sensor de 7 fios. Confirmar que a entrada N aceita os 12 V da limpeza da caixa traseira (3,3 kΩ).
- Caixa da frente: vedação e fixação atrás do farol (ela gira com o guidão); 9 conectores na parede.
