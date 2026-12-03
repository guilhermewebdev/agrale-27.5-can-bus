# Controladora genérica — especificação (rascunho para discussão)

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
| 1 freio · 2 seta E · 3 seta D · 4 ventoinha · 5 buzina · 6 ACC · 7 AUX · 8 livre | 1 NTC · 2 boia · 3 neutro · 4 óleo · 5 estator · 6 mostrador (resistência virtual) · 7–10 livres |

**Frente**

| Potência (8) | Sinais (10) |
|---|---|
| 1 farol baixo · 2 farol alto · 3 posição · 4 seta E · 5 seta D · 6 ACC_F · 7–8 livres | 1 punho: farol alto · 2 seta D · 3 seta E · 4 buzina · 5 freio dianteiro · 6 luz de reserva · 7 luz de óleo · 8 luz de neutro · 9 luz de alerta · 10 livre |

Folga: traseira 1 de potência e 4 de sinal; frente 2 de potência e 1 de sinal.

## 3. Circuito de cada canal

### Potência (8 por placa, só saída)

Maiores cargas da moto: farol 35 W (~2,9 A; pico de 6–10× ao acender, por milissegundos), ventoinha 35 W (~2,9 A;
2–3× na partida), buzina ~2,5 A (indutiva), freio 21 W (1,8 A), setas e posição < 1 A.

- **8 canais iguais de ~5 A contínuos**, em **4 chaves duplas** da família PROFET+2 (modelo exato a pesquisar): proteção
  contra curto e sobretemperatura, medição de corrente (lâmpada queimada acelera o pisca, consumo), PWM (ventoinha,
  dimerização, pisca). Qualquer função em qualquer canal.
- Medição de corrente dos 8 canais por uma entrada analógica (os pinos de diagnóstico se revezam).
- Versão comercial / carro: chips mais fortes da mesma família.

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

- **Cão de guarda externo**, independente do ESP32: se o firmware travar, aciona direto os canais de potência marcados
  como "seguros" (ponte de solda em cada canal). Na moto: ventoinha, farol baixo, posição e luz traseira. Com o firmware
  parado, a ventoinha fica sempre ligada (lado seguro).
- A ventoinha é controlada pela temperatura por uma regra do firmware; a proteção sem firmware é o estado seguro acima.

## 4. Pontos em aberto

1. Modelo exato das chaves duplas (~5 A por canal, PROFET+2) e o equivalente mais forte para a versão comercial.
2. Teste do mostrador de combustível com a resistência virtual (curva da boia: 0 a ~190 Ω).
3. Pinos do ESP32-S3: 8 comandos de potência com PWM, 10 sinais (comando, pull-up/pull-down, multiplexador, frequência),
   CAN, IGN, manter ligado, cão de guarda; expansor de saídas para o que não precisa de PWM.
4. Tamanho dos dois andares com 4 conectores no lugar de 13 (deve encolher).
5. Chicotes adaptadores das duas caixas (dados/chicote.json).
