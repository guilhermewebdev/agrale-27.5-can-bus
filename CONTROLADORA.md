# Controladora genérica — especificação

> **Situação (2026-12-03): arquivada como possível produto futuro.** O projeto da moto segue na branch `main`, com uma
> placa específica para cada caixa. Motivo: para servir a qualquer função, cada controladora carrega o circuito completo
> de todos os fios. São 558 peças nas duas caixas, contra 270 das placas específicas, e ~27% mais área em 4 camadas. Ficou
> bem mais cara para uma moto só. Esta branch guarda o projeto como estava.

Branch `controladora-generica`. Objetivo: **a mesma placa (os dois andares) nas duas caixas**, sem saber o que está ligado
em cada fio: farol, mostrador, termômetro ou botão da buzina são só configuração do firmware (motor de regras editado pelo
app de Bluetooth). Por enquanto para esta moto; se ficar bom, pode virar produto (uma versão para carros usaria chaves
mais fortes da mesma família).

## 1. Conectores (iguais nas duas caixas)

| Conector | Vias | Conteúdo |
|---|---|---|
| **Alimentação** | Mini-Fit Jr. 2×3, terminais HCS | 2 × +BAT, 2 × terra (direto da bateria, com o fusível de cada caixa no chicote), **IGN** (chave de ignição), 1 reserva |
| **Rede CAN** | Micro-Fit 3.0 6 vias (rabicho do M12 de painel) | CAN_H, CAN_L, terra do CAN, malha |
| **Potência** | Mini-Fit Jr. 2×4 | 8 saídas de potência (chave positiva inteligente), só saída |
| **Sinais** | Mini-Fit Jr. 2×7 | 10 fios universais + 2 terras de retorno dos sensores + 1 × +5 V para sensores + 1 × +12 V (alimentação de punhos e chaves) |

Cada caixa recebe um **chicote adaptador**: dos 4 conectores genéricos para os conectores dos componentes da moto
(farol, setas, punhos, painel…). Os retornos de terra das lâmpadas e a passagem do corte do CDI ficam no adaptador.
Cada caixa vem **direto da bateria**: a traseira deixa de alimentar a frente.

## 2. Levantamento: o que cada caixa precisa

Fios que chegam hoje às caixas (conectores J1–J14 do projeto atual):

| Tipo | Traseira | Frente |
|---|---|---|
| **Potência** (lâmpada, motor, buzina, alimentação) | luz de freio, seta traseira E, seta traseira D, ventoinha, buzina, ACC (alimentação dos componentes da rabeta), AUX (sempre ligado, 0,5 A) | farol baixo, farol alto, posição, seta dianteira E, seta dianteira D, ACC_F (alimentação dos punhos e do painel) |
| **Entrada** | NTC do motor, boia de combustível, neutro, óleo, fase do estator (frequência) | punho: farol alto, seta D, seta E, buzina; freio dianteiro |
| **Saída fraca** | mostrador de combustível (resistência virtual) | luzes do painel: reserva, óleo, neutro, alerta |
| **Retorno de sensor** | NTC, boia | — |
| **Chave de ignição** | pino IGN do conector de alimentação | idem |

Cada caixa cuida das setas do seu lado (esquerda e direita); o pisca das duas é sincronizado pela rede CAN: nenhum fio de
seta atravessa a moto.

### Distribuição

**Traseira**

| Potência (8) | Sinais (10) |
|---|---|
| 1 freio · 2 seta E · 3 seta D · 4 ventoinha · 5 buzina · 6 ACC · 7 AUX · 8 livre | 1 estator (frequência) · 3 mostrador (resistência virtual) · 5 NTC · 6 boia · 7 neutro · 8 óleo · 2, 4, 9, 10 livres |

**Frente**

| Potência (8) | Sinais (10) |
|---|---|
| 1 farol baixo · 2 farol alto · 3 posição · 4 seta E · 5 seta D · 6 ACC_F · 7–8 livres | 1 punho: farol alto · 2 punho: seta D · 3 luz de reserva · 4 luz de alerta · 5 punho: seta E · 6 punho: buzina · 7 freio dianteiro · 8 luz de óleo · 9 luz de neutro · 10 livre |

Folga: traseira 1 de potência e 4 de sinal; frente 2 de potência e 1 de sinal.

## 3. Circuito de cada canal

### Potência (8 por placa, só saída)

Maiores cargas da moto: farol 35 W (~2,9 A; pico de 6–10× ao acender, por milissegundos), ventoinha 35 W (~2,9 A;
2–3× na partida), buzina ~2,5 A (indutiva), freio 21 W (1,8 A), setas e posição < 1 A.

**Chave escolhida: Infineon BTS7008-2EPA** (PROFET+2 12 V, dois canais, LCSC C534830, ~US$ 0,97), conferida na folha de
dados (rev. 1.20, 2020-12-14):

| Item | Valor |
|---|---|
| Corrente nominal por canal (T<sub>A</sub> = 85 °C) | **7,5 A** |
| R<sub>DS(on)</sub> por canal | ~8 mΩ (16 mΩ a 150 °C) |
| Relação de medição de corrente k<sub>ILIS</sub> | 5450 (±4 % a 5,5 A) |
| Limiar das entradas digitais | 0,8–2,0 V: comandada direto por 3,3 V |
| Pinos (PG-TSDSO-14) | 1 GND · 2 IN0 · 3 DEN · 4 IS · 5 DSEL · 6 IN1 · 7, 11 n.c. · 12–14 OUT0 · 8–10 OUT1 · pad exposto = VS (bateria) |

Componentes recomendados (tabela 24 da folha de dados), por chip: R<sub>IN</sub>, R<sub>DEN</sub>, R<sub>DSEL</sub> = 4,7 kΩ;
R<sub>GND</sub> = 47 Ω; C<sub>VS</sub> = 100 nF; C<sub>VSGND</sub> = 47 nF; C<sub>OUT</sub> = 10 nF por saída; medição: R<sub>IS_PROT</sub> 4,7 kΩ,
R<sub>SENSE</sub> 1,2 kΩ, R<sub>ADC</sub> 4,7 kΩ, C<sub>SENSE</sub> 220 pF, zener de 7 V; TVS de 33 V na alimentação.

- 4 chips por placa = 8 canais iguais; qualquer função em qualquer canal; PWM (ventoinha, dimerização, pisca).
- Os pinos IS dos 4 chips vão juntos para um único R<sub>SENSE</sub> e uma entrada analógica: o firmware liga o DEN de um
  chip por vez e escolhe o canal pelo DSEL (lâmpada queimada acelera o pisca; consumo de cada carga).
- **Estado na partida / travamento:** em cada IN, um resistor escolhido por ponte de solda: puxa para cima ("seguro
  ligado": ventoinha, farol baixo, posição, luz traseira) ou para baixo (desligado). Vale sempre que o ESP32 não está
  comandando: partida, reinício pelo cão de guarda, queda de tensão.
- Versão para carro: chaves simples mais fortes da mesma família (BTS7004/BTS7002, mesmo encapsulamento) numa variante.

### Sinais universais (10 por placa)

Cada fio, conforme o firmware:

| Modo | Para quê | Circuito |
|---|---|---|
| Entrada analógica 0–20 V | tensão, sensores com saída de tensão | divisor + proteção contra 12 V e picos, multiplexador para o ADC |
| Entrada com pull-up | chave contra o chassi, NTC, boia | pull-up para 5 V ligado pelo firmware |
| Entrada com pull-down | chave contra o +12 V (punhos) | pull-down ligado pelo firmware |
| Frequência | fase do estator, velocidade | comparador com histerese para um pino de captura |
| Saída para o negativo (~1 A, com PWM) | luzes do painel, relés, LEDs | MOSFET canal N com proteção |
| **Resistência virtual** (só em 2 dos 10 fios) | mostrador de combustível, mostrador de temperatura (qualquer mostrador de boia ou de sensor resistivo) | amplificador operacional + MOSFET + resistor de medição: a placa se comporta como um resistor de verdade, de qualquer valor, ajustado pelo firmware; o MOSFET dissipa até ~1 W no meio da escala |

O circuito não sabe o que está ligado: só a configuração diz.

### Energia

- Alimentação 9–16 V; proteção contra pico de tensão e contra bateria invertida.
- **Liga pela chave de ignição** (pino IGN habilita a fonte da placa). Com a chave desligada, a placa fica desligada de
  verdade (só os microampères das chaves em repouso).
- **Manter ligado:** o firmware pode segurar a fonte ligada depois que a chave desliga (por exemplo, a ventoinha seguir
  rodando com o motor quente) e se desliga sozinho depois.

### Segurança

- **Cão de guarda externo** (supervisor com watchdog, independente do ESP32): se o firmware travar, reinicia o ESP32;
  durante o reinício as saídas assumem o estado de partida de cada canal (ponte de solda acima).
- A ventoinha é controlada pela temperatura por uma regra do firmware; sem firmware, o estado seguro dela é ligada.

### Pinos do ESP32-S3 (~33 livres)

| Função | Pinos |
|---|---|
| 10 sinais: leitura analógica (ADC1, uma por fio) | 10 |
| 8 comandos de potência (PWM, LEDC) | 8 |
| Medição de corrente compartilhada, tensão da bateria, temperatura da caixa (ADC2) | 3 |
| Frequência (2 dos 10 sinais) | 2 |
| CAN (2), I²C (2), chave de ignição, manter ligado, cão de guarda | 7 |
| **Total** | **30** |

Pelo I²C: **PCA9685** (16 PWM: 10 saídas para o negativo, 2 ajustes de resistência virtual, LED de estado) e **TCA9555**
(16 pinos: pull-up e pull-down de cada fio, DEN e DSEL das 4 chaves).

## 4. Implementação (branch controladora-generica)

É o projeto desta branch: `./ferramentas.sh python3 gerar.py` gera o chicote (`kicad/agrale`, com as duas
controladoras como conectores J1–J4 e J5–J8) e a controladora (`kicad/controladora/`: esquema, ERC, conferência da
netlist, as duas placas em 4 camadas com trilhas, DRC e arquivos de fabricação). As placas específicas de cada caixa
ficaram na branch `main`.

Decisões tomadas ao desenhar:
- **Seleção de canal (DSEL) comum às 4 chaves**: só uma tem o diagnóstico (DEN) ligado por vez, então um fio basta
  (menos pinos na interligação).
- **Pull-up para 3,3 V** (não 5 V), com diodo Schottky em série: o expansor de 3,3 V comanda o transistor direto e o
  diodo protege o 3,3 V quando o fio está em 12 V. Leitura de NTC e boia continua pelo ADC (o firmware compensa o
  diodo e o divisor de leitura).
- **Terminação CAN por resistor de 0 Ω (R7)**: montado só nas placas das pontas da rede (as duas, nesta moto).
- **Andares**: embaixo, conectores, entrada da bateria, as 4 chaves de potência, medição de corrente, rede CAN e os
  supressores de surto dos 10 fios; em cima, ESP32, fonte de 5 V, cão de guarda, expansores I²C e os circuitos dos
  10 fios de sinal.
- **Chicote adaptador** em `dados/chicote.json`, com a pinagem da seção 5. Os componentes que antes encaixavam direto
  na caixa da frente (farol, punhos, setas dianteiras) agora têm conector próprio (X_FAROL, X_PUNHO_E1/E2, X_PUNHO_D,
  X_SETA_DE/DD) e o adaptador da frente faz a ponte. A frente é alimentada direto da bateria (não mais pela traseira),
  então a chave (CHAVE) passa a cruzar a articulação do guidão: 12 fios no total, 7 deles do mostrador de marcha.

## 5. Chicotes adaptadores (pinagem proposta)

Fios de sinal com função especial: **1–2 leem frequência**, **3–4 fazem resistência virtual**; todos os 10 fazem o resto.

### Traseira

| Conector da controladora | Pino | Vai para | Fio do chicote atual |
|---|---|---|---|
| Alimentação (2×3) | 1, 2 / 3, 4 / 5 | bateria (+) / terra / chave de ignição | BAT+ / GND / CHAVE |
| Potência (2×4) | 1 | luz de freio | LUZ_FREIO |
| | 2 / 3 | seta traseira E / D | SETA_TE / SETA_TD |
| | 4 | ventoinha | COOLER |
| | 5 | buzina | BUZINA |
| | 6 | ACC (componentes da rabeta) | ACC |
| | 7 | AUX (sempre ligado) | AUX |
| | 8 | livre | — |
| Sinais (2×7) | 1 | fase do estator (frequência) | ESTATOR_SENS |
| | 3 | mostrador de combustível (resistência virtual) | MOST_SIG |
| | 5 / 6 | NTC do motor / boia de combustível | NTC / COMB_SENS |
| | 7 / 8 | neutro / óleo | NEUTRO / OLEO |
| | 2, 4, 9, 10 | livres | — |
| | 11 / 12 | retorno do NTC / retorno da boia | NTC_RET / COMB_RET |
| | 13 / 14 | +5 V de sensor / +12 V | (sem uso) |
| Rede CAN | — | M12 de painel (como hoje) | CAN_H, CAN_L, terra, malha |

A alimentação da caixa da frente (FRENTE_12V) deixa de sair da traseira: a frente vai direto à bateria, com fusível próprio.

### Frente

| Conector da controladora | Pino | Vai para | Fio do chicote atual |
|---|---|---|---|
| Alimentação (2×3) | 1, 2 / 3, 4 / 5 | bateria (+, fusível próprio) / terra / chave de ignição | — / GND / (novo fio da chave) |
| Potência (2×4) | 1 / 2 | farol baixo / farol alto | FAROL_BAIXO / FAROL_ALTO |
| | 3 | luz de posição | POSICAO |
| | 4 / 5 | seta dianteira E / D | SETA_E / SETA_D |
| | 6 | ACC_F (alimentação dos punhos e do painel) | ACC_F |
| | 7, 8 | livres | — |
| Sinais (2×7) | 1 / 2 | punho: farol alto / seta D | SEL_ALTO / SW_SETA_D |
| | 3 / 4 | luz de reserva / luz de alerta (saída para o negativo) | RESERVA / IND_ALERTA |
| | 5 / 6 | punho: seta E / buzina | SW_SETA_E / SW_BUZINA |
| | 7 | freio dianteiro | FREIO_D |
| | 8 / 9 | luz de óleo / luz de neutro (saída para o negativo) | IND_OLEO / IND_NEUTRO |
| | 10 | livre | — |
| | 11, 12 / 13 / 14 | terra / +5 V de sensor / +12 V | — |
| Rede CAN | — | M12 de painel (como hoje) | CAN_H, CAN_L, terra, malha |

O corte do CDI (CDI_CORTE) passa pelo adaptador, sem entrar na placa; os terras das lâmpadas vão ao chassi pelo
adaptador. As luzes do painel que hoje recebem o +12 V e voltam pela caixa continuam assim (saída para o negativo).

## 6. Pontos em aberto

1. ~~Modelo das chaves duplas~~: BTS7008-2EPA (acima).
2. Teste do mostrador de combustível com a resistência virtual (curva da boia: 0 a ~190 Ω).
3. ~~Pinos do ESP32-S3~~: plano acima (a fechar no esquema).
4. Tamanho dos dois andares com 4 conectores no lugar de 13 (deve encolher).
5. Chicotes adaptadores das duas caixas (dados/chicote.json).
6. Firmware (Rust): motor de regras e configuração pelo app.
