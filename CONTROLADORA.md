# Controladora genérica — especificação (rascunho para discussão)

Branch `controladora-generica`. Objetivo: **a mesma placa (os dois andares) nas duas caixas**, sem saber o que está ligado
em cada fio: farol, mostrador, termômetro ou botão da buzina são só configuração do firmware (motor de regras editado pelo
app de Bluetooth). Por enquanto para esta moto; se ficar bom, pode virar produto.

## 1. Conectores (iguais nas duas caixas)

| Conector | Vias | Conteúdo |
|---|---|---|
| **Alimentação** | Mini-Fit Jr. 2×2, terminais HCS | 2 × +BAT, 2 × terra (direto da bateria, com o fusível principal no chicote) |
| **Rede CAN** | Micro-Fit 3.0 6 vias (rabicho do M12 de painel) | CAN_H, CAN_L, terra do CAN, malha |
| **Potência** | Mini-Fit Jr. 2×4 | 8 saídas de potência (chave positiva inteligente) |
| **Sinais** | Mini-Fit Jr. 2×6 | 8 fios universais + 2 terras de retorno dos sensores + 1 × +5 V para sensores + 1 reserva |

Cada caixa recebe um **chicote adaptador**: dos 4 conectores genéricos para os conectores dos componentes da moto
(farol, setas, punhos, painel…). Os retornos de terra das lâmpadas e a passagem do corte do CDI ficam no adaptador.

## 2. Levantamento: o que cada caixa precisa

Fios que chegam hoje às caixas (conectores J1–J14 do projeto atual):

| Tipo | Traseira | Frente |
|---|---|---|
| **Potência** (lâmpada, motor, buzina, alimentação) | luz de freio, seta TE, seta TD, ventoinha (~5–8 A), buzina, ACC (alimentação dos componentes da rabeta), AUX (sempre ligado, 0,5 A), alimentação da caixa da frente (~10 A) | farol baixo (~5 A), farol alto (~5 A), posição, seta E, seta D, ACC_F (alimentação dos punhos e do painel) |
| **Entrada** | NTC do motor, boia de combustível, neutro, óleo, chave de ignição, fase do estator (frequência) | farol alto (punho), seta D, seta E, buzina, freio dianteiro |
| **Saída fraca** | mostrador de combustível (sinal virtual) | luzes do painel: reserva, óleo, neutro, alerta |
| **Retorno de sensor** | NTC, boia | — |

### Distribuição proposta

**Traseira**

| Potência (8) | Sinais (8) |
|---|---|
| 1 freio · 2 seta TE · 3 seta TD · 4 ventoinha · 5 buzina · 6 ACC · 7 AUX · 8 **livre** | 1 NTC · 2 boia · 3 neutro · 4 óleo · 5 chave · 6 estator · 7 mostrador · 8 **livre** |

A alimentação da caixa da frente **sai da traseira**: com o conector de alimentação genérico, cada caixa vem direto da
bateria (cada uma com seu fusível no chicote), o que libera um canal.

**Frente**

| Potência (8) | Sinais (8) |
|---|---|
| 1 farol baixo · 2 farol alto · 3 posição · 4 seta E · 5 seta D · 6 ACC_F · 7 luz de reserva · 8 luz de alerta | 1 punho: farol alto · 2 seta D · 3 seta E · 4 buzina · 5 freio dianteiro · 6 luz de óleo · 7 luz de neutro · 8 **livre** |

A frente precisaria de 9 sinais (5 entradas + 4 luzes do painel); duas luzes do painel vão para os canais de potência
livres (no adaptador, a lâmpada passa a voltar pelo terra). **Conclusão: 8 + 8 atende as duas caixas**, com 1–2 canais
de folga em cada.

## 3. Circuito de cada canal

### Potência (8 por placa)

- Chave positiva inteligente da família PROFET+2/Wire Guard em todos os canais: proteção contra curto e
  sobretemperatura, medição de corrente (lâmpada queimada, consumo), PWM (ventoinha, dimerização, pisca).
- Canais iguais, ~7–10 A cada (dois em paralelo pelo chicote para cargas maiores), para qualquer função ir em qualquer
  canal. A ventoinha e os faróis cabem num canal.
- Medição de corrente dos 8 canais por uma entrada analógica (os pinos de diagnóstico se revezam).
- **A decidir:** se cada canal de potência também lê a tensão da saída (aí serve de entrada quando desligado).

### Sinais universais (8 por placa)

Cada fio, conforme o firmware:

| Modo | Para quê | Circuito |
|---|---|---|
| Entrada analógica 0–20 V | tensão, sensores com saída de tensão | divisor + proteção contra 12 V e picos, multiplexador para o ADC |
| Entrada com pull-up | chave contra o chassi, NTC, boia | pull-up para 5 V ligado pelo firmware |
| Entrada com pull-down | chave contra o +12 V (punhos) | pull-down ligado pelo firmware |
| Frequência | fase do estator, velocidade | comparador com histerese para um pino de captura |
| Saída para o negativo (~1 A, com PWM) | luzes do painel, relés, **mostrador virtual** (PWM com filtro; a curva fica no firmware) | MOSFET canal N com proteção |

O circuito não sabe o que está ligado: só a configuração diz.

### Segurança e energia

- Alimentação 9–16 V; proteção contra pico de tensão e contra bateria invertida.
- **Sempre ligada na bateria**: em repouso, consumo baixíssimo (meta < 1 mA); acorda pela chave de ignição (entrada de
  sinal), pela rede CAN ou pelo Bluetooth.
- Cão de guarda: se o firmware travar, as saídas vão para um estado seguro.
- Proteção térmica da ventoinha que não dependa do firmware: **a decidir** (antes era um comparador fixo no NTC; numa
  placa genérica vira uma regra configurável, ou um comparador ligado a um canal escolhido).

## 4. Pontos em aberto

1. Corrente por canal de potência: todos iguais (~7–10 A) ou 2 fortes (~15 A) + 6 médios.
2. Os canais de potência também lerem tensão (servirem de entrada).
3. Proteção da ventoinha independente do firmware.
4. Teste do mostrador de combustível com PWM no lugar da escada de resistores.
5. Consumo em repouso e como acordar.
6. Tamanho: com 4 conectores no lugar de 13, os dois andares devem encolher (a conferir).
