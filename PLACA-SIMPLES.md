# Placa simples (branch `placa-simples`)

Estudo de 2026-12-06. Objetivo: **uma placa só, atrás, sem ESP32 e sem caixa na frente**, abaixo de R$ 1.000 entregue
(a versão com ESP32, em `frente-simples`, saía por R$ 2.600–2.800 com três placas montadas). Mantém a ideia do projeto:
chaves eletrônicas protegidas no lugar dos relés, fios finos de comando na articulação, ventoinha por temperatura,
mostrador de combustível com a leitura invertida.

## Por que fica tão mais barata

| Item | `frente-simples` | Placa simples |
|---|---|---|
| Placas montadas (uma preparação de montagem cada) | 3 | 1 |
| Tipos de peça que pagam a taxa de US$ 3,09 (extended) | 28 | 3 (chave PROFET dupla, TVS e PTC) |
| Camadas / cobre | 4 + 4 + 2 camadas, 2 oz | 4 camadas, 2 oz (ver "Resultado") |
| Fonte de 5 V / 3,3 V | conversor LMR16006 + LDO | **nenhuma** (ver abaixo) |
| Pedido JLCPCB (5 placas, 2 montadas) | US$ 240 | **US$ 61** (gerado: `kicad/fabricacao/orcamento.md`) |
| Entregue no Brasil (frete US$ 20 + impostos) | R$ 2.600–2.800 | **R$ 674–876** |

Faixa do entregue: JLCPCB certificada no Remessa Conforme (R$ 674) ou não (R$ 876). Fora: conectores Mini-Fit, trimpot,
caixa e peças soldadas à mão (como hoje). A estimativa inicial (US$ 33–41) supunha 2 camadas; ver "Resultado".

## Chaves: BTS7008-2EPA e BTS7040-2EPA (duas saídas por chip)

**2026-12-09:** as setas (chip 2) e a ventoinha + ACC (chip 4) passaram para a BTS7040-2EPA (C534839, 2 × 19 mΩ,
3,5 A nominais, desarme 40–52 A), da mesma família, com a mesma pinagem e encapsulamento. Motivo nos "Testes de energia" abaixo.
Faróis e freio/buzina ficam na de 8 mΩ: a partida a frio da lâmpada de 55/60 W (~27 A) fica perto do desarme da menor.

PROFET+2 de dois canais (C534830, US$ 0,98, em estoque): 2 × 7,5 A nominais, limite de curto 65–99 A, desligamento
térmico, religamento automático. **A entrada IN tem grampo interno de ~7 V e aceita até 2 mA** (folha de dados, tabela 7
e "Absolute maximum"): o fio de 12 V do interruptor do punho liga direto no IN por um resistor de 15 kΩ
((29 V do TVS − 6,5 V) / 15 kΩ = 1,5 mA; em 6 V de partida ainda passa do limiar de 2 V). Sem lógica, sem fonte.

| Chip | Canal 0 | Canal 1 |
|---|---|---|
| 1 | farol baixo (2,9 A) | farol alto (2,9 A) |
| 2 | seta esquerda (1,7 A, dianteira + traseira) | seta direita (1,7 A) |
| 3 | luz de freio (1,75 A) | buzina (4,2 A, momentânea) |
| 4 | ventoinha (2,9 A) | posição + lanterna + placa + mostrador + painel (~1,4 A) |

- **Sem chave geral de ignição (BTS7004 sai):** todas as chaves ficam na BAT+ e "dormem" (µA) com os IN em zero. A
  chave de ignição só alimenta os comandos (fio fino, mA). O comutador baixo/alto do punho liga direto nos dois IN do
  chip 1: o farol baixo acende com a chave e troca pelo alto sem lógica nenhuma. **Desde 2026-12-10 o farol só acende
  com o motor girando** (ver "Farol pelo motor" no fim).
- **Freio:** a manete entra no IN do freio; o pedal traseiro continua ligando a lâmpada direto, como no original.
- **Pisca-alerta (decisão 2026-12-06: fica só a entrada):** o punho atual não tem o botão. A placa já traz a entrada
  J2.13 (liga as duas setas pelo mesmo pisca e alimenta a lógica, então funciona com a chave desligada se o botão for
  alimentado pelo AUX). Trocar pelo punho da Crosser mais nova (alerta + lampejador) acrescenta só 1 fio de comando
  (alerta; o lampejador usa o mesmo fio do farol alto). Custo na placa: 3 resistores e 2 diodos.

## Fonte: não precisa de nenhuma

Sem microcontrolador não sobra nada que peça 5 V ou 3,3 V:

| Parte | Alimentação |
|---|---|
| Entradas das PROFET | o próprio fio de 12 V do comando, por resistor (grampo interno) |
| Comparadores LM393, NE555 do pisca, portas | 5 V de um 78L05 (basic, centavos) alimentado pela chave (ou pelo alerta), com 330 Ω + zener de 27 V na frente para os picos |
| Referências da ventoinha e do combustível | divisores da própria linha da chave (medição proporcional: a tensão exata não importa) |
| Referência da luz de bateria | o próprio 78L05 (±4 %: a janela fica ~12,9 V / ~15,9 V com folga) |

Alternativas estudadas e descartadas:

| Opção | Custo | Por que não |
|---|---|---|
| Conversor na placa (LMR16006 + LDO, versão anterior) | ~US$ 3 + 3 taxas (~US$ 12 por pedido) | nada mais usa 5/3,3 V |
| Módulo pronto MP1584 / Mini-360 | R$ 11–24 | entrada máxima de 23–28 V: não aguenta o pico de carga da moto sem TVS; módulo solto vibra |
| Módulo XL7015 (até 80 V) | R$ 14–27 | aguenta, mas ocupa ~50×20 mm para alimentar nada |
| Conversor "à prova d'água" de carro | R$ 40–150 | só 22–32 V, sem especificação de pico |
| 78L05 (escolhido) | centavos, basic | serve de trilho e de referência da luz de bateria; a alternativa zener + resistor variava demais com a temperatura |

## Ventoinha

Comparador (½ LM393) entre o divisor do sensor de temperatura e a referência; histerese de ~3 °C por realimentação;
saída de coletor aberto puxa o IN da ventoinha. A outra metade do LM393 detecta **sensor aberto** e liga a ventoinha
(o defeito mais comum leria "motor frio").

| Ajuste | Custo (2 placas) | Observação |
|---|---|---|
| **Trimpot multivoltas 3296W, soldado à mão junto com os conectores** (escolhido) | ~R$ 3 | ajusta medindo a tensão num ponto de teste contra uma tabela (temperatura × tensão) no README; selado, até ~1 % sob 20 G (< 1 °C). Depois do ajuste, uma gota de trava-rosca fraca ou esmalte no parafuso (decisão 2026-12-06) |
| Fixo por resistor | ~R$ 0 | trocar a temperatura = trocar um resistor 0603 |
| Trimpot SMD montado pela JLCPCB (TC33X) | +US$ 3,30 (taxa) | sem vantagem sobre o soldado à mão |

## Mostrador de combustível contínuo (2026-12-13)

O mostrador comprado (ZMFJH 52 mm, eletrônico) aceita pelo manual a faixa americana **240 Ω vazio / 33 Ω cheio**, que tem
o mesmo sentido do sensor (resistência alta = vazio): não precisa inverter nada. **A escada de 8 degraus saiu** (4
comparadores, 8 MOSFETs, 10 resistores de potência e a proteção U16).

- **Ligação:** MOST_SIG → F3 (PTC 0,1 A, 1206L010) → R60 + R61 (2 × 18 Ω, 2512 de 2 W) → sensor → COMB_RET → F6. O
  mostrador mede com a própria corrente o sensor mais ~40 Ω: cheio ~40 Ω (**~96 %**), vazio ~230 Ω (**~5 %**), em linha
  reta e sem degraus. **Configurar o mostrador na faixa 240–33 Ω** (pelo manual dele).
- **Luz de reserva proporcional:** U10 (TLV333, offset de µV) compara 0,299 × V(sensor) com 0,242 × V(antes do R60);
  como as duas tensões vêm da mesma corrente, o limite não depende de quanto o mostrador manda. Acende com o sensor
  acima de ~157 Ω (~17 %) ou solto; acesa, Q10/R66 baixam o limite para ~121 Ω e ela só apaga ao abastecer (o
  combustível balançando não pisca a luz). Média de ~1–1,4 s (10 µF).
- **Fio do mostrador no 12 V:** 0,36 A por ~1,5 s até o F3 abrir; os dois 2512 dividem a potência (≤ 2,5× a nominal
  de 1 W cada pela regra dos testes; a peça é de 2 W). O simulador agora tem um modelo de PTC que desarma (só no F3).
- **Testes:** como o mostrador mede por dentro não se sabe; os testes usam três modelos (5 V atrás de 470 Ω, 12 V
  atrás de 2,2 kΩ, 8 V atrás de 120 Ω) e dão o mesmo resultado: 97, 85, 74, 62, 51, 39, 28, 17, 5 % do cheio ao vazio.
  Monte Carlo (200 placas, PTC de 1,6 a 6 Ω): cheio 95,3–97,5 %, meio 49,4–51,6 %, vazio 3,6–5,8 %; reserva acesa em
  200/200 a 170 Ω e apagada em 200/200 a 140 Ω.
- **Falta confirmar a faixa (antes do pedido):** o manual (D1012E) é genérico, para combustível, temperatura e
  pressão. Ele lista "0-190 Ω / 240-33 Ω" para o de combustível, mas não diz como escolher a faixa: o fio branco
  (Adjust) e o botão de trás trocam a cor da luz. Nas lojas há modelos em que a faixa se escolhe no próprio mostrador e
  outros vendidos já numa faixa. Se o mostrador for fixo em 0–190 Ω, o ponteiro fica invertido: cheio ~20 %, vazio
  passa de 100 %. Teste de bancada: 12 V no vermelho, massa no preto e um resistor do azul à massa: ~40 Ω (deve marcar
  ~cheio), ~120 Ω (~meio), ~230 Ω (~vazio).
- **Falta medir:** a corrente de curto do mostrador (fio do sensor direto na massa). O F3 segura 0,1 A (0,05 A a
  85 °C); o modelo mais forte dos testes (50 mA) fica em 96 % disso a 85 °C. Mostradores eletrônicos costumam mandar
  poucos mA.
- **Placas:** sem a escada o andar de cima encolheu e puxava o de baixo para ~85 mm, e aí as trilhas de potência do J1
  não cabiam (4–8 sem rota em todas as disposições). O andar de baixo agora tem largura mínima (`TRASEIRA.largura_min`)
  e a luz de freio vai pré-roteada. Resultado: **92,4 × 74 e 92,3 × 61 mm** (eram 94,5 × 74 e 94,5 × 66). O roteamento
  também apaga trilhas finas de redes de potência que só fazem um caminho paralelo (`podar_finas_potencia`: a SETA_E
  tinha 1,1 A passando por 0,18 mm).
- **Custo:** US$ 102,01 (era US$ 104,46): saem LMV331 e a escada; entram o PTC de 0,1 A e o 2512 de 18 Ω (extended).

## Mostrador de combustível: opções estudadas antes (sensor 0 Ω cheio / 190 Ω vazio; mostrador 0 Ω vazio / 190 Ω cheio)

| Opção | Custo | Espaço | Conclusão |
|---|---|---|---|
| **Escada de 8 degraus por comparadores** (recomendado) | ~US$ 0,80 por placa (4 × LM393 + 8 × AO3400 + resistores, tudo basic) | ~20 × 30 mm | a mesma saída da versão anterior (8 resistores de ~23,7 Ω em série, cada um em curto por um MOSFET), trocando o 74HC595 + firmware por 8 comparadores com limiares num divisor do mesmo trilho do sensor. A inversão é só a ordem das ligações |
| Escada de 4 degraus (2 × LM393) | ~US$ 0,40 | ~15 × 20 mm | vazio, ¼, ½, ¾, cheio: grosseira |
| Mostrador programável (AutoMeter 0–280 Ω, calibra cheio/vazio) | ~US$ 144 | nenhum | resolve, mas custa mais que a placa |
| Conversor de resistência pronto (SAW-40131, Austrália) | AUD 54 + mostrador novo | caixa à parte | caro e difícil de trazer |
| Mostrador de 52 mm com faixa selecionável (US$ 26) | US$ 26 | nenhum | as faixas são fixas; nenhuma é 190 → 0 Ω |
| Sensor montado por cima | 0 | — | o tanque não permite (por isso está invertido) |

## Benefícios baratos (custo por placa, peças basic, sem taxa)

| Benefício | Peças | Custo | Vale? |
|---|---|---|---|
| Proteção contra curto em cada saída | já está nas PROFET | 0 | sim |
| Pisca com primeira piscada imediata | NE555 (já projetado e simulado) | US$ 0,15 | sim |
| ~~Pisca rápido com lâmpada queimada~~ | — | — | **não** (decisão 2026-12-06: é defeito do relé antigo, não recurso). O pisca tem ritmo fixo |
| **Luz de alerta** (uma lâmpada no painel, fio IND_ALERTA): bateria abaixo de ~12,9 V (não carrega) ou acima de ~15,9 V (regulador em curto), média de ~8 s; motor acima de ~100 °C; sensor de temperatura solto | 1½ LM393 + 2 MOSFET; com a chave ligada e o motor parado ela acende (teste da lâmpada, como nos carros) | US$ 0,10 | sim |
| Sensor de temperatura aberto liga a ventoinha | ½ LM393 | US$ 0,03 | sim |
| Pisca-alerta com a chave desligada | fio da BAT+ com fusível + 2 diodos | US$ 0,02 | sim |
| Neutro, óleo | **direto, como no original** (o sensor de marcha nem passa pela caixa) | 0 | — |
| Indicador de marcha, Bluetooth, diagnóstico, alerta por gesto, rede CAN | microcontrolador | ≥ US$ 104 (era o andar de cima inteiro) | fica para depois, se quiser (branch `frente-simples`) |

## Articulação (fios que passam do quadro para a frente)

- **Comandos (0,35 mm², mA):** setas E/D, alerta, buzina, baixo, alto, mais o 12 V da chave para o comum dos punhos.
- **Cargas (1 mm²):** farol baixo, farol alto, posição, seta dianteira E, seta dianteira D, mais a volta de terra da frente.
- **Painel:** luz de bateria e sinal do mostrador (neutro e óleo vêm direto dos sensores, como no original).

Fica parecido com o chicote original, sem o cabo grosso da bateria indo para a frente e voltando, que era o problema da
caixa de relés.

## Tamanho

- Placa única de 2 camadas, peças numa face só, estimada em ~80 × 70 mm. O que mais ocupa são os conectores.
- 4 chips de 5 × 6,4 mm, ~7 × LM393 SOIC-8, 1 × NE555.
- Caixa de ~90 × 80 × 30 mm (as caixas IP65 genéricas mais próximas: 100 × 68 × 40/50 mm, US$ 2–4).
- A caixa de relés atual da frente some.

## Montar em casa (o mais barato possível)

- Custo: placa nua da JLCPCB (US$ 2) e peças da LCSC (~US$ 15), em torno de R$ 150 entregue.
- Exige soprador de ar quente ou chapa para soldar o pad exposto das PROFET.
- Fica como alternativa: a montagem da JLCPCB custa ~US$ 20 a mais.

## Resultado da geração (2026-12-06)

- **Placa de 92 × 98 mm, 4 camadas (terra num plano interno), cobre externo de 2 oz**, 146 peças numa face só (142
  montadas pela JLCPCB, 4 soldadas à mão: J1, J2, J3 e o trimpot). DRC sem erros, nenhuma ligação sem rota, corrente
  aprovada em todas as trilhas (BAT+ pré-roteado em 1,5–3 mm) e junções das chaves entre 64 e 90 °C (60 °C na caixa).
- **2 camadas não fechou:** quatro rotas completas deixaram sempre 1 ligação sem rota (as áreas largas de cobre da BAT+
  e das saídas tomam a placa). 4 camadas custa ~US$ 12 a mais por pedido.
- **1 oz não serve:** com 1 oz as saídas de farol, buzina e ventoinha passam de +60 °C; trilhas com o dobro da largura
  não cabem.
- **Peças trocadas por basic (sem taxa):** resistores de excitação 2,2 kΩ em 0805; escada do mostrador com 22 Ω (24 Ω
  não existe como basic: com o tanque cheio o mostrador recebe 176 Ω, ~93 % do ponteiro; voltar a 24 Ω custa +US$ 3);
  TVS SMBJ36A (unidirecional: com a bateria invertida conduz e queima o fusível principal).
- Para baixar mais: cada placa a menos de área não muda o preço (oferta até 100 × 100 mm); o que pesa é o cobre de
  2 oz (US$ 15) e as peças (US$ 17). Montar em casa continua sendo a opção mais barata (ver acima).

## Resultado atual (correções da robustez + quadro impresso, 2026-12-10; ainda não na main)

Com as correções da robustez (abaixo) o andar de cima ganhou ~20 peças, e as placas passam a ser montadas num quadro
impresso dentro da caixa (ver "Quadro impresso"):

- **Andar de baixo 94,5 × 74 mm, andar de cima 94,5 × 66 mm** (o de cima dentro do de baixo). 2 camadas, 1 oz.
  Antes (mesmo dia) eram 91 × 82,5 e 75 × 82,5: o andar de cima saía estreito e comprido e o de baixo crescia 8,5 mm além
  da boca dos conectores, numa faixa vazia. Agora o de cima sai largo e baixo, e o de baixo só ganha 4 mm de largura.
- DRC sem erros elétricos nos dois andares, nenhum pad sem ligação, placa igual ao esquema, corrente aprovada.
- Vibração no quadro (borda em borracha): 1º modo 1017 Hz embaixo e 905 Hz em cima (alvo 800), deslocamento 3σ máximo
  1,9 e 5,9 µm, pior peça bem abaixo do admissível. Furos: 2 comuns aos dois andares + 3 só no de baixo; nenhum poste.
- **Orçamento:** US$ 98,34 na JLCPCB (R$ 531); entregue R$ 1.076–1.278. São US$ 33 a mais que a v4, quase tudo taxa de
  peça estendida (US$ 3,09 por tipo): no andar de cima BZT52C8V2, 1,2M, 3,3k 1206, 2,2k 2010, SI2319CDS, TL431, LMV331 e
  TLV333 são estendidas. Trocar por básicas mexe nos limiares já conferidos; fica para decidir.
- Os conectores ficam a ~2 mm da borda do andar de baixo; com os plugues a área na caixa fica ~95 × 88 mm (a Hammond de
  120 × 120 tem ~113 × 113 por dentro).

O que mudou no gerador para fechar a rota:

- `folga_baixo` 2,5 → 3,0: com 2,5 o andar de cima passava do de baixo e SETA_E/SETA_D/ACC não chegavam ao J1.
- O contorno próprio do andar de cima cortava blocos que passavam do andar de baixo (peças fora da placa: eram os 6 erros
  `copper_edge_clearance` da rodada anterior); agora esse encaixe é descartado.
- Pré-roteamento: o GND da bateria (J3.2) vai ao TVS/capacitor da entrada e o desacoplamento do BAT+ (C1–C4) liga ao
  tronco **antes** das saídas largas, que cercavam o J3.2 e o C1.1 (`pre_gnd`, `pre_extra` em `kicad/gerar_pcb.py`).
- No quadro (`quadro = True`) o andar de cima pode passar do de baixo na escolha do encaixe: vale a área da união dos
  dois (o de baixo cresce depois para conter o de cima), não precisa de 3 furos (a borda em borracha segura a placa) e a
  placa estreita pela esquerda, mantendo a interligação no lugar (antes estreitava pela direita e a interligação saía).
- As setas (SETA_E, SETA_D) também vão pré-roteadas: com as placas de 94 × 74 o Freerouting deixava a SETA_E sem rota.
- Depois do Freerouting, `fechar_curtas` liga pedaços de rede separados por até 6 mm com um trecho reto, se o caminho
  estiver livre; e a aprovação passa a ser a DRC da placa final (o placar do Freerouting conta violações que a limpeza
  pela DRC resolve depois).

LTspice com a netlist nova (`potencia.py` sem os cenários da caixa da frente, `energia.py`, `consumo.py`,
`ltspice/robustez.py`): curto duro nas 6 saídas cortado pela chave (pico 105–118 A, Tj ≤ 176 °C, I²t ≤ 5,6 A²s), curtos
moles e buzina como antes; frio a −20 °C com tudo ligado: 46,7 A de pico; curto de 1 Ω por 30 s no farol ou na
ventoinha com fio de 1,5 mm²: 16,1 A, fio a 97 °C no feixe (ok); ACC e freio com 1,0 mm² a 75–79 °C. Consumo ligado
418 mW na placa (R40/R41 4,7k: 38 mW cada); repouso 2 µA. Com a bateria a 9 V o 5 V fica em 3,5–3,7 V (queda do 78L05);
os testes de comportamento de bateria baixa passam. Bateria invertida e dois curtos moles longos continuam sem convergir
no LTspice (já era assim; estimativa analítica acima).

Bateria repetida com as placas de 94,5 × 74 / 94,5 × 66 (o esquema não mudou, só a disposição): comportamento 17/17,
robustez (transientes, sem bateria, FMEA, temperatura, Monte Carlo de 200 placas: 0 fora da especificação) e LTspice com
os mesmos números acima. DRC com as regras do projeto: 0 erros nos dois andares.

## Temperatura de trabalho (2026-12-11)

**Chaves e trilhas** (`kicad/correntes.py`, corrente de projeto pessimista: os dois canais de cada chave no máximo, com
margem): junção a 73–102 °C com a caixa a 60 °C e a 98–127 °C com a caixa a 85 °C (limite absoluto 150 °C; o corte
térmico da chave fica em 150–200 °C); trilhas +16–18 °C sobre a caixa. A placa aquece pouco a caixa: ~3 W no pior caso
(+5–6 °C numa Hammond de 120 × 120), ~0,5 W no uso normal. Partida a −20 °C já simulada no LTspice.

**Peças:** os 7 LM393DR2G (U7–U13) e o NE555DR (U6) eram de **0 a 70 °C** (peça comercial). Trocados por **LM2903DR2G**
(onsemi, −40 a 105 °C, C57474) e **NA555DR** (TI, −40 a 105 °C, C128415): mesmo circuito e pinagem; os símbolos e os
modelos de simulação continuam com o nome antigo. Custo: +US$ 6,12 (as duas viram extended; o NE555 era "preferred").
Com a troca a placa inteira vale de **−40 a +85 °C** dentro da caixa; quem limita em 85 °C: PTCs 1812L050, cerâmicos
X5R (1 µF, 22 µF do temporizador, 47 µF), 78L05 e TL431.

**Conferência automática:** `kicad/temperatura_pecas.py` (roda no `gerar.py`) confere cada linha das listas contra −40
a +85 °C pela descrição da LCSC, pelo dielétrico dos cerâmicos ou pela folha de dados (tabela no script); escreve
`kicad/fabricacao/temperatura.md` e avisa as peças fora da faixa ou sem dado.

**Testes depois da troca:** comportamento 17/17; DRC 0 erros; corrente OK; LTspice igual. No Monte Carlo o offset
maior do LM2903 (±7 mV contra ±5 mV) espalhou a distância alerta − ventoinha para 7,6–10,7 °C (2 de 200 placas abaixo
dos 8 °C pedidos).

**Alerta preciso (2026-12-11):** ganho do amplificador do sensor 21 → 48 (R106 20k → 47k), escada R45/R52 510/1,2k →
1,5k/2,7k, histerese R46 1M → 470k (todos básicos, custo igual). O sinal nos comparadores fica 2,3× maior e o offset
pesa 2,3× menos em graus. Monte Carlo (200 placas): ventoinha liga 97,8–98,7 °C, desliga 92,7–93,7 °C, **alerta
108,0–109,6 °C** (antes 107,1–109,7), **alerta − ventoinha 9,8–11,2 °C** (antes 7,6–10,7), histerese 4,8–5,3 °C; tudo
dentro. Calibração RV1: ventoinha de 89 a 106 °C, alerta sempre ~10,5 °C acima. O simulador da robustez ganhou uma
3ª tentativa com tolerâncias apertadas: "sem bateria, rotação alta" divergia numericamente (ponto singular no
inversor do pisca) e passa com ela.

**Falta medir:** a temperatura real dentro da caixa no lugar da moto (registrador barato, moto parada ao sol num dia
quente). Se passar de ~80 °C, mudar a caixa de lugar.

## Resultado anterior (v3/v4, 2026-12-09)

Mudanças em relação à v2: chips 2 e 4 na BTS7040-2EPA, diodo de roda livre D9 (SS56) na buzina e saídas das chaves com
pelo menos 1,5 mm (eram 0,5 mm nas setas e no ACC). A placa fechou até menor:

- **89 × 80 mm** nos dois andares (eram 96 × 75), 6 furos de fixação, 1º modo 850 Hz embaixo e 958 Hz em cima.
- 2 camadas, 1 oz, DRC sem erros elétricos, nenhuma ligação sem rota, corrente aprovada.
- **Orçamento:** US$ 65,64 na JLCPCB (R$ 354); entregue R$ 722–925. São US$ 1,57 a mais: a BTS7040 é peça
  estendida (taxa de US$ 3 por tipo) e o SS56 é "preferred" (sem taxa).

## Resultado anterior: dois andares, 2 camadas, 1 oz (v2, 2026-12-08)

Substitui a placa única de 2 oz acima: o cobre de 2 oz tira a montagem econômica (montagem padrão: preparação mais cara
e taxa em todos os ~40 tipos de peça), e a placa única de 1 oz não fechava (BAT+ e saídas acima de +20 °C).

- **Andar de baixo:** os 3 conectores (todos numa borda), as 4 chaves e o BAT+ (37 peças, 33 pela JLCPCB). **Andar de
  cima:** pisca, fonte de 5 V, ventoinha, alerta e combustível (111 peças, 110 pela JLCPCB; o trimpot agora é o 3224W
  SMD, montado por eles). Ligados por barra de pinos 2 × 12 (J90/J91, 17 sinais + massas).
- **Tamanho:** as duas placas com 96 × 75 mm, altura interna da caixa ~30 mm. Caixa externa estimada ~105 × 110 × 38 mm
  (o lado dos conectores com ~30 mm para os plugues e a curva dos fios até o prensa-cabo).
- **Vibração:** 8 furos (7 nos dois andares, com espaçador; 1 só no de baixo). 1º modo 1082 Hz no de baixo e 1295 Hz no
  de cima (alvo 800 Hz); os furos a mais ficam numa faixa de ~9 mm fora das bordas sem conector.
- **2 camadas e 1 oz nos dois**, DRC sem erros, nenhuma ligação sem rota, corrente aprovada nos dois andares.
- **Orçamento (5 de cada, 2 montadas):** US$ 63 na JLCPCB (R$ 338); entregue R$ 690–892 com frete e impostos
  estimados. A placa única de 2 oz daria ~US$ 158 só na JLCPCB (~R$ 1.720–1.920 entregue).
- O que fez fechar: blocos de potência mais espaçados no andar de baixo (folga × 2,5); BAT+ pré-roteado alargado até
  6 mm onde cabe; margem de 10 % na largura das saídas; e três correções do gerador (vias do pré-roteamento apagadas pela
  limpeza e pela restrição de camada; trilhas ligadas por sobreposição e grupos de vias no cálculo de corrente).

## Vibração (kicad/vibracao.py, 2026-12-06)

Elementos finitos no CalculiX (o mesmo tipo de análise dos programas de estrutura): a placa como chapa de FR-4 de
1,6 mm presa nos furos de fixação, cada peça como massa (conectores com o plugue encaixado); validado contra a fórmula
da placa quadrada engastada (921 × 923 Hz). Entrada: perfil de vibração aleatória medido no quadro de uma moto
(Hooper et al., J. Power Sources 557, 2023, eixo Z, 1,5 g rms, 5–200 Hz), até termos o espectro desta moto
(celular com phyphox preso no lugar da caixa → `dados/vibracao-moto.csv`, colunas Hz;g²/Hz). Roda no fim do `gerar.py`.

Primeira rodada (disposição com os conectores separados): 1º modo em 578 Hz, 3σ máximo de 19 µm, todas as peças abaixo
de 4 % do admissível de Steinberg; conectores e trimpot com ~1,5 g rms (pico 3σ ~4,5 g, contra os 20 g do 3296W). Só a
regra da oitava não passa: o motor chega a 12 mil rpm (2ª ordem em 400 Hz, regra pede 800 Hz). Na 1ª ordem (200 Hz)
a placa amplifica 1,14×, na 2ª 1,92×. O 1º modo é o canto sem furo balançando; um furo nesse canto subiria bem a frequência.

Dois andares (2026-12-08): andar de baixo com 5 furos, 1º modo 525 Hz, 3σ máximo 12,5 µm, pior peça J2 com 3 % do
admissível. Furos a mais só no andar de baixo (6–7) chegaram a 566–785 Hz (o ventre fica sob peças) e tiraram espaço
das trilhas (deixou de fechar em 2 camadas): desligado (`TRASEIRA.vibracao_baixo`). Alternativas se a regra da oitava
for exigida: placa de baixo com 2 mm (~+25 %) ou apoio de borracha no meio, entre a placa e o fundo da caixa.

## Estado

O gerador já produz essa placa (folha "Caixa", 147 peças, ERC sem erro, ligações conferidas contra `dados/chicote.json`):
`./ferramentas.sh python3 gerar.py`. Detalhes do circuito na nota da folha e nos comentários de `kicad/gerar_kicad.py`.
A firmware é da versão com ESP32 (`frente-simples`) e não vale para esta placa. As simulações de `simulacao/ltspice/`
leem o esquema atual: `energia.py` (curtos e buzina) e `consumo.py` (para onde vai a energia).

Fontes: folha de dados BTS7008-2EPA, rev. 1.20 (2020-12-14); jlcsearch (tscircuit) para códigos e estoque da JLCPCB,
2026-12-06; pesquisa de preços de módulos, mostradores e caixas (eBay, Amazon, Mercado Livre, AliExpress), 2026-12-06.

## Caixa de alumínio (2026-12-08)

Medidas internas das Hammond de alumínio fundido (desenhos da Hammond nos distribuidores; as cópias do AliExpress seguem
as mesmas medidas). Os plugues ficam dentro da caixa (~25 mm do lado dos conectores: plugue encaixado + curva dos fios).

| Caixa | Por fora | Por dentro (aprox.) | Placa v2 (96 × 75 mm) |
|---|---|---|---|
| **Hammond 1590, 120 × 120 × 38** (recomendada) | 120 × 120 × 38 | ~113 × 113 × 33,5 | cabe com os plugues dentro (97 × 100 mm), ~6 mm por lado |
| Hammond 1590BB2 | 120 × 94 × 38 | ~113 × 87 × 33,5 | só com os conectores passando pela parede (plugues por fora) |
| Hammond 1590N1 / 1590B | 121 × 66 × 35 / 112 × 60 × 31 | 116 × 60 × 34 / ~103 × 53 × 27 | não cabem |

Tentativa de caber na 1590BB2 com os plugues dentro (`caixa_max = (107, 59)` em `kicad/gerar_pcb.py`): só a menor folga
coube (102 × 57 mm) e não fechou em 1 oz (14–16 violações no andar de baixo, BAT+ +43 °C, ventoinha +39 °C). Ficou a v2.

Montagem (até 2026-12-10): placas presas pelos furos com ilhós de silicone M3 e 1–2 mm de folga até a parede. Substituída
pelo quadro impresso (abaixo), que não fura a caixa.

## Testes de energia (2026-12-09)

`python3 simulacao/ltspice/energia.py`: LTspice com os modelos da Infineon, com a BTS7008-2EPA simulada como dois canais da
1EPP (8 mΩ por canal, os mesmos limites) e com bateria a 14,2–14,4 V. Os dados vêm da folha de dados da 2EPA (rev. 1.20):

- grampo de 35–44 V;
- E_AS de 75 mJ (pulso único a 15 A, Tj 150 °C) e E_AR de 25 mJ (repetitivo a 7,5 A);
- disparo de sobrecarga de 77–99 A (65–85 A a 150 °C);
- corte térmico a 150–200 °C ou com 80 K de salto;
- 5 religamentos, depois 2 ciclos com intervalo de 70 ms, e então trava até a entrada ficar baixa por 70 ms.

Para as trilhas, aquecimento adiabático ΔT = I²t·ρ/(A²·c) com 1 oz. Uma trilha de 0,5 mm sobe 16 K por A²s e derrete
com ~26 A²s; uma de 1,7 mm sobe 1,4 K por A²s e derrete com ~295 A²s.

| Teste | Resultado | |
|---|---|---|
| Curto direto (10 mΩ na ponta do fio), nas 6 saídas | pico de 104–116 A, a chave corta em µs e trava depois dos religamentos; Tj máx. 158–169 °C; I²t ≤ 2 A²s (trilha de 0,5 mm: +25 K) | ok |
| Curto de 0,15 Ω | 70–74 A, abaixo do disparo; corta por temperatura com I²t de 5–11 A²s | ok |
| Curto de 0,3 Ω | ~42 A, cortes térmicos repetidos; I²t de ~130 A²s em 0,35 s | **derrete a trilha de 0,5 mm** (SETA_E/D, ACC) |
| Curto de 0,6–1 Ω, 4 s | ventoinha: 16 A **contínuos**, Tj 89 °C, **nunca corta**; seta (piscando): 7–11 A médios, Tj 71–150 °C, até 1160 A²s em 4 s | **a trilha vira o fusível** |
| Ventoinha desligando (2 mH, 3 A) | 15 mJ no grampo, abaixo dos 25 mJ repetitivos | ok |
| Buzina desligando (3 Ω + 10/20/50 mH) | 0,19/0,37/0,93 J no grampo, contra os 75 mJ da folha; Tj simulada de 178/229/312 °C | **acima do limite** |
| Surto: SMBJ36A (600 W em 10/1000 µs ≈ 0,9 J; conduz a partir de 40 V) | o load dump suprimido (≤ 35 V) nem chega a fazê-lo conduzir. O load dump sem supressão (ISO 16750 5a: 65–87 V, 2 Ω, 40–400 ms) passa da capacidade dele | o TVS entra em curto e queima o fusível principal (falha segura); o regulador da moto é quem segura |

Duas simulações não convergiram (0,45 Ω na seta e 0,6 Ω na ventoinha, de 4 s); os pontos vizinhos cobrem os dois casos.

**Conclusão.** Contra curto direto a placa está protegida. O ponto fraco é o curto com resistência: um fio esfolado
encostando no quadro, conector oxidado ou motor da ventoinha travado. A corrente fica em 10–40 A, abaixo do disparo de
77–99 A, e a BTS7008 (8 mΩ) quase não esquenta, então não corta ou demora segundos. As trilhas de saída foram
dimensionadas para a corrente normal (correntes.py) e não para essa falha.

Opções, em ordem de preferência:

1. **Chaves menores onde a carga é pequena.** A família PROFET +2 2EPA tem a mesma pinagem e o mesmo encapsulamento.
   - U2 (setas, 1,7 A) e U4 (ACC 0,6 A + ventoinha 3 A) passariam para uma versão de resistência maior, como a
     BTS7040-2EPA (40 mΩ). O disparo de sobrecarga dessa versão ainda precisa ser confirmado na folha de dados.
   - Com mais resistência, a corrente de curto cai e a chave esquenta mais rápido: corta por temperatura em
     milissegundos.
   - Custa mais um tipo de peça (US$ 3 de taxa).
2. **Alargar as saídas finas**, de 0,5 mm (SETA_E/D, ACC) e 0,75 mm (LUZ_FREIO) para ≥ 1,5 mm. Melhora 9×, mas não
   resolve o curto de 1 Ω contínuo (16 A em 1,5 mm de 1 oz é uns +300 K em regime).
3. **Fusível de lâmina por saída no chicote**, como nas motos originais. Protege o fio. Para proteger também a trilha,
   precisa da opção 2.
4. **Buzina:** um diodo de roda livre (SS54 ou similar) entre BUZINA e GND, com o catodo em BUZINA, na placa ou nos
   terminais da buzina. A energia da bobina passa a ficar no diodo e não na chave. A buzina para uns milissegundos mais
   tarde, o que não se nota. A indutância real da buzina ainda precisa ser medida: com um multímetro com escala de
   indutância, ou ligando-a e medindo o tempo de queda.

### Depois das mudanças (v3)

| Teste | Antes | Depois |
|---|---|---|
| Buzina desligando (10/20/50 mH) | Tj 178/229/312 °C, 0,2–0,9 J na chave | **Tj 35 °C**: a energia fica no D9 |
| Curto direto na buzina | Tj 158 °C | Tj 80 °C (o diodo também segura o pico indutivo do fio) |
| Curto de 0,3–1 Ω nas setas, ventoinha e ACC | 15–42 A sem desarmar; trilha de 0,5 mm derretendo com ~26 A²s | desarme a partir de 40–52 A; a chave de 19 mΩ esquenta 2,4× mais e corta antes; trilha de 1,5 mm aguenta ~230 A²s (9×) |

A BTS7040-2EPA ainda não tem modelo LTspice aqui: na simulação ela aparece como a 7008. Por isso, os números de curto
dela vêm da folha de dados (rev. 2.00). O modelo pode ser baixado na Infineon (página da peça, Simulation Models) e
posto em `simulacao/ltspice/modelos-infineon/`.

Um curto contínuo de ~1 Ω (14–16 A) ainda pode ficar abaixo de tudo, até da proteção térmica da chave de 19 mΩ: com
~5 W ela corta em segundos, não em milissegundos. Para cobrir também isso, só um fusível de lâmina por saída no chicote
(5 A nas setas, 7,5 A na ventoinha/ACC), como na moto original.

## Para onde vai a energia ("ladrão de joules", 2026-12-09)

`python3 simulacao/ltspice/consumo.py`: corrente da bateria e potência média de cada peça da placa.

**Chave desligada:** a placa puxa **~2 µA** da bateria (folhas de dados: chaves dormindo a 0,03–0,6 µA, fuga das
saídas ≤ 0,5 µA por canal, TVS em nA a 12,8 V). Uma bateria de 5 Ah levaria décadas para esvaziar só pela placa. O
único consumo permanente que a placa não controla é o **sensor de presença**, alimentado pelo AUX (BAT+ pelo F1). O
gasto dele é desconhecido: vale medir com o multímetro em série no fio AUX, com a moto desligada.

**Chave ligada** (14,2 V, farol baixo, ACC e ventoinha; 6,8 A da bateria, ~97 W nas cargas): **~0,56 W ficam na
placa**, ou seja, 99,4 % vai para as cargas. Não há ladrão; os maiores gastos são:

| Peça | Potência | Por quê | Dá para tirar? |
|---|---|---|---|
| R40 + R41 (2 × 2,2 kΩ) | 178 mW | alimentam o sensor de temperatura do motor (~13 mA): o sensor original tem poucos ohms a quente (3,1 Ω a 90 °C), e com menos corrente o sinal some | não sem perder leitura. Cada um trabalha a ~71 % dos 125 mW do 0805; com 85 °C dentro da caixa ainda fica abaixo do limite reduzido (~100 mW) |
| R60 (2,2 kΩ) | 82 mW | alimenta o sensor de combustível (0–190 Ω) | idem |
| U5 (78L05) + R28 | 116 mW | 5 V da lógica tirados de 14 V (linear, ~10 mA) | uma fonte chaveada economizaria ~0,1 W, mas custa mais peças: não compensa |
| chaves (condução) | ~155 mW | farol 2,9 A × 8 mΩ; ventoinha 3 A × 19 mΩ (na v3 ~0,17–0,3 W) | é o normal; +18 °C no chip |
| resto (resistores de entrada, comparadores, pisca) | < 30 mW | | |

## Farol pelo motor e mostrador em 100 % (2026-12-10)

- **Farol só com o motor girando.** O CTB (art. 40 § 1º) obriga farol baixo aceso de dia e de noite; a UN R53 (base
  das resoluções do CONTRAN) diz que, sem luz diurna, o farol acende sozinho com o motor funcionando. Assim a partida
  não divide a bateria com a lâmpada de 55 W e a moto parada com a chave ligada não drena.
- **Posição, lanterna e placa continuam com a chave**, também com o motor girando: a diretiva 93/92/CEE manda a
  posição dianteira, a lanterna e a luz da placa ligarem e desligarem juntas (o farol só substitui a posição se não
  houver uma), e na placa elas dividem o canal do ACC. Apagar a posição na partida apagaria a lanterna traseira.
- **Como a placa sabe:** um fio de 0,5 mm² emendado numa fase do estator (amarelo, antes do regulador) vai ao J2.16,
  que estava livre. A metade sem uso do U9 (U9B) compara o pico dessa fase com ~1,6 V: parado, Q20/Q21 seguram em zero
  as entradas do farol baixo e do alto. Acende ~0,1–0,3 s depois do motor pegar e apaga se ele morrer. 13 peças basic.
  Ler a tensão da bateria evitaria o fio, mas o próprio farol derruba a tensão ao acender e pode ficar piscando.
- **Mostrador marca 100 % cheio.** 23,75 Ω (190 Ω / 8) não existe em basic 1206 (só 10, 20 e 22 Ω): degraus de
  20, 32, 22, 20, 22, 22, 32, 20 Ω (os de 32 = 22 + 10 em série, R100/R101) somam 190 Ω; nessa ordem cada degrau fica
  no máximo 4,5 Ω (2,4 % da escala) fora do ideal, abaixo da precisão do mostrador. Sem taxa de extended.

## Ventoinha: calibração e pós-funcionamento (2026-12-10)

- **Limites:** liga a ~98 °C, desliga a ~93 °C (como os interruptores térmicos de moto), luz de alerta a ~108 °C
  (o líquido com tampa pressurizada ferve por volta de 120 °C). Antes: ponto de ligar no trimpot (57–104 °C),
  histerese de 3 °C e alerta fixo a 100 °C.
- **O trimpot RV1 (50 kΩ, 11 voltas) agora calibra o sensor**, em vez de escolher onde a ventoinha liga. Ele fica no
  topo da escada de onde saem os limites, então os três (liga, desliga, alerta) andam juntos: compensa um sensor que
  lê ±25 % fora (ponto de ligar de ~89 a ~106 °C, ~1,5 °C por volta). A diferença de 5 °C e o intervalo até o alerta
  ficam fixos em resistores. Com o RV1 no meio, os limites são os de cima.
- **Calibrar na garagem:**
  1. Tirar o sensor (com o líquido drenado) e deixá-lo ligado ao chicote, mergulhado numa panela d'água com um
     termômetro de cozinha digital (±1 °C).
  2. Chave ligada. Esquentar a água até uma temperatura T estável entre ~85 e ~95 °C (abaixo da fervura do lugar,
     que cai ~1 °C a cada 300 m de altitude).
  3. Girar o RV1 devagar até a ventoinha ligar. Nesse ponto a placa está lendo T como 98 °C.
  4. Voltar (98 − T) / 1,5 voltas no sentido contrário. Exemplo: T = 89 °C → 6 voltas.
  5. Conferir: aquecer até 98 °C, a ventoinha liga; deixar esfriar, ela desliga perto de 93 °C. Travar o parafuso
     com uma gota de esmalte.
- **Pós-funcionamento:** depois de desligar a chave, a parte da ventoinha (termômetro, escada, entrada da chave
  eletrônica e o 5 V da lógica) continua alimentada pela bateria (AUX) por ~4,5 min (2,7 a 8 min nos extremos das peças). A ventoinha gira se passar de
  98 °C nesse tempo (logo depois de desligar a temperatura sobe, porque a bomba d'água para) e para a 93 °C ou no fim.
  Luz de alerta, mostrador e reserva continuam apagados (dependem do ACC, que segue a chave).
  - Temporizador: C21 (22 µF) carrega pela chave (limitado a 5 V por D16) e descarrega por 10 MΩ; Q23 (AO3400)
    mantém Q22 ligado enquanto ele não esvazia. O tempo varia com o capacitor cerâmico (perde capacidade com a tensão)
    e com o limiar do AO3400 (0,65–1,45 V); com o 2N7002 (1,0–2,5 V) ia de 1,6 a 8 min.
  - A entrada da ventoinha (R18) vem do 5 V da lógica: no fim do intervalo, com a alimentação caindo, a ventoinha não
    liga sozinha.
  - Consumo: ~25 mA durante o intervalo (~2 mAh por desligada) e no máximo ~0,25 Ah se a ventoinha girar o tempo
    todo. Depois, Q22 desligado: < 1 µA a mais, nenhum consumo novo.
  - R105 (0 Ω) é o jumper: tirá-lo com o ferro desliga o pós-funcionamento.
  - Peças: 12 basic e o trimpot trocado de 1 kΩ para 50 kΩ (mesma família, continua um tipo extended só).

## Testes de comportamento (2026-12-10)

`simulacao/testes_comportamento.py` simula no ngspice o circuito inteiro da caixa, montado a partir da mesma tabela
que gera o KiCad (`kicad/gerar_kicad.py`): um valor errado ou um fio trocado no esquema aparece no teste. Os chips
entram como modelos de comportamento (PROFET com os limites da entrada IN da folha de dados: ligado só com ≥ 2,0 V,
desligado só com ≤ 0,8 V; LM393, NE555, 78L05), e em volta fica a moto: bateria, chave, punhos com o comum no ACC,
estator, termômetro, sensor de combustível, lâmpadas e o mostrador. Roda no `gerar.py` (~9 s) e para a geração se
algo falhar; à mão: `./ferramentas.sh python3 simulacao/testes_comportamento.py [nomes]`.

| Teste | Especificação | Medido |
|---|---|---|
| chave_desligada | nada liga, nem com os punhos; consumo novo < 5 µA | 1,1 µA (fugas do modelo) |
| chave_ligada_motor_parado | ACC aceso, farol apagado (mesmo no alto), de 9 a 16 V | ok |
| farol_com_motor | acende ≤ 0,5 s depois da partida, alto troca e volta, apaga ≤ 1 s com o motor parado (10–16 V, 40–300 Hz) | 22–28 ms / ~250 ms |
| setas | 1ª piscada ≤ 50 ms, 80–100 por minuto, 40–60 % aceso, outro lado apagado | 1 ms, 90/min, 50 % |
| pisca_alerta | as duas juntas, com e sem chave | ok |
| freio_buzina | enquanto apertados | ok |
| ventoinha_limites | liga 98 ± 2 °C, desliga 93 ± 2 °C, alerta 108 ± 2,5 °C | 98,4 / 94,5 / 108,4 °C |
| calibracao | RV1 de ≤ 91 a ≥ 104 °C, alerta acompanha | 88,5–106 °C |
| sensor_solto | solto ou em curto: ventoinha e alerta | ok (corrigido: antes não ligava) |
| alerta_bateria | teste da lâmpada parada; acende ≤ 20 s acima de ~15,9 / abaixo de ~12,9 V; quedas de 2 s não | 12 s |
| chave_com_motor_morno | ligar a chave entre 93 e 98 °C não liga a ventoinha | ok (corrigido com C22) |
| pos_funcionamento | segue e para em 2,5–8,5 min nos extremos; depois < 5 µA | 2,7 / 4,5 / 8,1 min |
| pos_funcionamento_aquece | liga se a temperatura subir depois da chave; fria não liga até o fim | ok |
| jumper_pos_funcionamento | sem R105 desliga com a chave | ok |
| mostrador | cheio 190 Ω ± 3 %, vazio ≤ 5 Ω, sempre caindo | 190 / 0 Ω |
| reserva | acesa ≤ ~19 %, apagada ≥ 30 % | ok |
| partida_bateria_baixa | a 8 V o ACC segue ligado e o farol apagado | ok |

Os testes acharam três defeitos, corrigidos no mesmo dia: o sensor solto não ligava a ventoinha (já vinha de antes),
a ventoinha ficava presa ligada ao ligar a chave com o motor entre 93 e 98 °C, e o temporizador do pós-funcionamento
variava demais com o 2N7002.

## Energia, consumo e vibração depois do farol pelo estator (2026-12-10)

LTspice com os modelos da Infineon (`simulacao/ltspice/energia.py`, `consumo.py`). O gerador agora põe uma fase do estator em J2.16 (chave `motor` do cenário, padrão girando) e o sensor do motor a 101 °C (ventoinha ligada).

- Curto duro (10 mΩ) em farol, setas, freio, buzina, ventoinha e ACC: a chave do canal corta em todos (pico 103–116 A, I²t ≤ 7,1 A²s, Tj ≤ 170 °C), e os outros canais seguem normais.
- Curto mole de 0,15–0,3 Ω: corta (Tj até 194 °C, o limite de proteção térmica). Com 0,6 Ω (~24 A) a chave não dispara e fica a 91–100 °C nos 0,45 s simulados; nos 4 s do curto longo de 1 Ω a ventoinha fica em 16 A e Tj 89 °C (estável). Dois cenários longos (seta 0,45 Ω e ventoinha 0,6 Ω) não convergem no LTspice ("Iteration limit reached").
- Buzina indutiva (10–50 mH): 4,6 A de pico, sem sobretensão (D9).
- Chave desligada: 2 µA da bateria (pós-funcionamento parado). Chave ligada, farol e ACC acesos: 3,85 A, 0,5 W na placa. R40/R41 dissipam 86 mW cada (0805, 125 mW).
- Vibração: andar de baixo 963 Hz, andar de cima 854 Hz (5 furos nos dois andares), alvo 800 Hz.

## Tentativas de reduzir a placa (2026-12-10)

Disposição só (sem rota, `kicad/.rota/varrer_disp.py`), depois rota completa das melhores:

| Variante | Placa (baixo) | Rota |
|---|---|---|
| Atual: folga 1,0, embaixo 2,5 mm, disposição 2 | 94,5 × 73,2 mm | fecha, DRC limpo |
| Pisca (SETAS) no andar de baixo | 89,2 × 80,5 mm | maior: não tentada |
| Folga 0,8 (embaixo 2,0 mm), disposição 1 | 91,6 × 70,6 mm (cima 90 × 64) | cima fecha; embaixo 6 sem rota |
| Folga 0,8 (embaixo 2,24 mm), disposição 3 | 91,6 × 71,3 mm | cima fecha; embaixo 4 sem rota (SETA_D, LUZ_FREIO, ACC: U2/U3 longe do J1) |

O tamanho vem da fileira de conectores (~82 mm) mais os furos que a vibração pede nas bordas. O ganho possível em 2 camadas é de ~3 mm por lado (−6 % de área), e o andar de baixo deixa de fechar. Fica a atual.

## Testes de robustez (2026-12-10)

Scripts: `simulacao/testes_robustez.py` (ngspice, mesmo circuito dos testes de comportamento; partes `transientes`,
`sem_bateria`, `fmea`, `temperatura`, `monte_carlo [n]`) e `simulacao/ltspice/robustez.py` (LTspice com os modelos
Infineon: bateria invertida, partida a frio, curto parcial longo + temperatura do fio). Cada peça é conferida contra o
máximo absoluto do datasheet (tensões, VGS, tensão reversa dos diodos, potência dos resistores com sobrecarga de 2,5×
por até 2 s). Nada foi mudado no projeto: os achados abaixo esperam decisão.

### Achados que pedem mudança (por gravidade)

| # | Achado | Teste | Proposta |
|---|---|---|---|
| 1 | **Pós-funcionamento não desliga a quente**: a 85 °C a fuga do BAT54 (D16, ~3 µA) segura TMR em ~5 V; FAN_V fica viva e puxa **17 mA da bateria para sempre** (bateria de 7 Ah vazia em ~2 semanas) | temperatura, fuga do BAT54 a 85 °C | tirar D16 (sem ele TMR ≤ CHAVE/2 ≈ 8 V, VGS do AO3400 ok) e D15 → 1N4148W (C81598, básica, fuga de nA): 3,1–9,1 min nos extremos |
| 2 | **Limites da ventoinha e do alerta dominados pelo offset do LM393**: o sensor dá só ~1 mV/°C perto de 100 °C e o LM393 tem até ±5 mV; em 200 placas, ligar de 95,7 a 105 °C e **alerta − ligar de −1 a +22 °C** (o alerta pode acender antes da ventoinha) | Monte Carlo | RV1 calibra só um comparador. Comparador de offset ≤ 1 mV ou um amplificador ×10 antes da escada; ou mais corrente no sensor |
| 3 | **Mostrador de combustível depende da corrente de entrada do LM393**: 8 entradas pendem em COMB_F atrás de 220 kΩ (R62); com Ib > 40 nA o tanque cheio mostra ~170 Ω em vez de 190 (o LM393 pode ter até 250 nA) | Monte Carlo | R62 220k → 22k com C15 de 10 → 100 µF (mesma média de ~2 s) |
| 4 | **Alerta de bateria preso à precisão do 78L05 (±4–5 %)**: limite baixo de 12,25 a 13,4 V, alto de 15,1 a 16,6 V | Monte Carlo | referência TL431A (0,5–1 %, SOT-23) no lugar do 5 V como referência dos comparadores |
| 5 | **Load dump de 35 V (ISO 16750-2) estoura peças de 30 V**: Q23 AO3400 e Q8 AO3401A com 34 V (máx. 30); D3/D6/D7 BAT54 com 34 V reversos (máx. 30); pulso 2a (+50 V/2 Ω): 46 V nelas | transientes | Q23 → BSS138 (50 V, C40912); Q8 → P-MOS ≥ 40 V; BAT54 → 1N4148W (75 V, C81598 básica) |
| 6 | **Resistores pequenos demais para sobretensão**: com 24 V (partida auxiliada, 60 s) R40/R41/R60 ~0,24 W (0805: 0,125 W) e R21–R24 3,3k 0603 0,17 W (0,1 W); no load dump 0,5 W e 0,36 W | transientes | R40/R41/R60 em 1206 ou 2512; R21–R24 → 10k ou 0805 |
| 7 | **Farol acende na partida**: a partida dá 5–10 V de pico no estator e o detector liga com ~3,5–4 V | partida_iso | limiar mais alto (~12 V de pico) ou detectar pela frequência (bomba de carga) |
| 8 | **Retorno do termômetro (NTC_RET) encostado no 12 V**: curto direto à massa pelo R42 0 Ω, ~200 A (queima a trilha ou o fusível principal) | fmea | PTC (como F1–F4) ou resistor de 10 Ω no lugar do R42 |
| 9 | **Fio do mostrador (MOST_SIG) encostado no 12 V**: tanque vazio → 18 A pela escada; R80 com 9,5 W de pico (1206: 0,25 W) antes do F3 abrir; meio tanque: R80–R83 com 0,5 W por tempo indefinido (abaixo do disparo do PTC) | fmea | diodo série na saída do mostrador (só fecha para a massa) ou resistores em 2512 |
| 10 | **Curto parcial de ~1 Ω no farol ou na ventoinha não desliga nada**: 16 A contínuos (abaixo do disparo de sobrecarga da BTS7008/7040), Tj 117 °C aos 30 s sem desligar; o fio de 1 mm² no chicote enrolado chega a ~148 °C (FLRY-B: 105 °C) — derrete a isolação antes de a chave se proteger. Com 1,5 Ω: 11,8 A, ~90 °C (ok); ACC e freio (0,75 mm²) com 1,5 Ω: 95–101 °C (no limite) | LTspice, curto longo + modelo térmico do fio | fio de 1,5 mm² no farol e na ventoinha (16 A no feixe → ~96 °C), ou comparador na corrente de diagnóstico (IS) que trava a saída acima de ~12 A |

### O que passou

- **Transientes**: 14,4 V normal ok; pulso 1 (−100 V/10 Ω): entradas do LM393 até −1,2 V, corrente limitada, aceitável.
  PROFETs aguentam todos (grampo interno), TVS segura o load dump.
- **Sem bateria (motor carregando direto pelo regulador)**: nenhum limite estourado; em marcha lenta a lógica reinicia
  (5 V cai a 0,5 V) e o farol pisca; em giro médio e alto funciona, com a luz de alerta acesa parte do tempo (correto: tensão sem bateria).
- **FMEA** (15 casos): fio do estator solto apaga o farol, sem aviso próprio; estator no 12 V acende o farol parado
  (13 A pelo fio, ok); regulador desligado (80 V de pico no estator) ok; sensor de combustível aberto ou no 12 V mostra
  vazio e acende a reserva (seguro); em curto mostra cheio (inerente ao sensor); NTC no 12 V liga a ventoinha e o alerta;
  fios das lâmpadas de alerta e reserva em curto: 17–18 A até o PTC abrir (AO3400 aguenta 30 A pulsado);
  seletor de farol ou CHAVE–AUX em curto: só muda a função.
- **Temperatura**: PTCs a 85 °C (manutenção cai a 0,26 A): F3 a 74 %, F4 a 65 %, F1 23 %, F2 8 %; R40/R41 a 92 % da
  potência a 85 °C (justo: mais um motivo para o item 6). Os outros 16 testes de comportamento passam com a fuga dos
  BAT54 a 85 °C (só o pós-funcionamento falha, item 1).
- **Monte Carlo** (200 placas: R 1 %, C 10 %, 78L05 ±4 %, offset e Ib do LM393, VGS(th) dos MOSFETs): setas 82–98
  piscadas/min, ciclo 50 %; pós-funcionamento 2,8–7,5 min (especificação 2,5–8,5); vazio e reserva a 170 Ω sempre certos.
- **Partida a frio (−20 °C, 14,4 V, LTspice)**: farol 28 A de pico, setas/freio 16–17 A, buzina 11 A; bateria 47 A de
  pico com tudo junto: abaixo do disparo das chaves (BTS7008 ~77 A) e do fusível principal (25 A só por centenas de ms).
- **Choque de 50 g** (meio seno de 11 ms, quase estático porque o 1º modo é ≫ 1/11 ms): 13 µm no andar de baixo
  (963 Hz) e 17 µm no de cima (854 Hz), menos de 7 % do deslocamento admissível de Steinberg.
- **Vibração pela ISO 16750-3** (veículo a combustão, além do perfil de moto elétrica): teste IV, carroceria
  (2,8 g rms): pior peça a 12–13 % do admissível nos dois andares — ok. Teste I, montado no motor (18 g rms): 149–162 %
  (J90/J91, o par de pinos entre andares) — **a caixa não pode ficar presa ao motor**; no quadro, sob o banco, está no
  caso IV.
- **ESD** (8 kV, 150 pF/330 Ω): todas as entradas do J2 passam por ≥ 2,2 kΩ ou por PTC antes de um semicondutor; só as
  saídas de lâmpada (IND_ALERTA, RESERVA, MOST_SIG) chegam ao dreno de um AO3400 por um PTC: aceitável (energia ~5 mJ, quase
  toda no 330 Ω), mas um capacitor de 10 nF/50 V em cada uma é barato se for refazer a placa.

### Bateria invertida

O SMBJ36A (D1, unidirecional) e o SS56 da buzina (D9, pelo diodo de corpo da chave) conduzem direto e abrem o fusível
principal de 25 A. Corrente estimada ~250–300 A (bateria 15 mΩ + fios): o fusível precisa de ~500 A²s para fundir, e o
SMBJ36A suporta ~40 A²s (100 A por 8,3 ms) — **o TVS provavelmente morre em curto** (falha segura: o fusível abre, mas a
placa precisa de reparo). O LTspice não converge nesse caso, então a conta é analítica. Mitigação sem mudar a placa: o cabo da
bateria entra pelo Mega-Fit de 2 vias (polarizado); o risco fica só na troca da bateria (terminais vermelho/preto).

### Estoque (LCSC, 2026-12-10)

O jlcsearch não traz mais o estoque das peças passivas básicas (só preço). Com estoque informado: PTC 13 484, AO3401A
785 340, AO3400 876 487, 78L05 303 874, NE555 174 420, LM393 217 158, 2N7002 5,1 milhões, 3224W 3 119, BTS7008-2EPA 4 966,
BTS7040-2EPA 2 381 — todos ≫ as 2 placas. Conferir o resto na tela do pedido.

## Correções da robustez (2026-12-10)

As dez correções da tabela acima, aplicadas em `kicad/gerar_kicad.py` (e o item 10 no chicote):

| # | Mudança | Resultado nos testes |
|---|---|---|
| 1 | D16 tirado; D13, D15 → 1N4148W; C26 (1 µF) + R113 (1 kΩ) de FAN_V a TMR: realimentação positiva que corta o pós-funcionamento seco (com o BSS138, de ganho menor, FAN_V descia em ~10 s e o 5 V passava pela faixa em que a entrada da ventoinha fica indefinida) | 3,1–7,6 min em todos os cantos (85 °C com fuga do BAT54, −20 °C, limiar 0,8–1,5 V, C21 50–110 %); depois 1,1 µA |
| 2 | U14 (TLV333, deriva zero) amplifica 21× a tensão do sensor medida contra o próprio retorno; R40/R41 2,2k 0805 → 4,7k 1206 (metade da corrente); escada R45/R52 51/120 → 510/1,2k; histerese R46 10M → 1M | Monte Carlo (200 placas): liga 98,6–99,8 °C (antes 95,7–105), alerta − liga 8,5–10,3 °C (antes −1 a +22), histerese 4,6–5,0 °C |
| 3 | R62 220k → 22k; C15 10 µF → 2 × 47 µF/10 V (C15, C27); D17 (1N4148W) grampeia COMB_F no 5 V com o sensor aberto | Mostrador cheio 189–190 Ω em todas as placas, com até 250 nA de corrente de entrada (antes 169–190) |
| 4 | U15 TL431 (±1 %) como referência do alerta de bateria; R53 1M → 1,2M; R55 43k → 2,2k | Limite baixo 12,6–13,2 V, alto 15,6–16,2 V (antes 12,25–13,4 e 15,1–16,6) |
| 5 | Q23 AO3400 → BSS138 (50 V); Q8 AO3401A → SI2319CDS (40 V, VGS ±20 V); D2/D3/D14 → B5819W (40 V); D5–D7 → 1N4148W (75 V); R98 47k → 27k (VGS do Q22 ≤ 10,6 V no pulso 2a) | Load dump de 35 V e partida com 24 V sem nenhuma peça acima do máximo |
| 6 | R20–R25 3,3k 0603 → 1206; R60 0805 → 2010 | 24 V por 60 s e 35 V por 0,4 s dentro da potência |
| 7 | D18 (BZT52C8V2) em série na leitura do estator: liga com ~11–12 V de pico | Partida ISO (bateria a 6,5 V, fase ≤ 7,2 V): farol apagado; motor funcionando de 11,5 a 16 V: acende em 0,1–0,25 s |
| 8 | R42 e R61 (0 Ω) → F5 e F6 (PTC 0,5 A) nos retornos do termômetro e do combustível | Retorno do termômetro no 12 V: o PTC abre (antes ~200 A pela placa); a queda no PTC não entra na medida |
| 9 | U16 (LMV331) compara MOST_Q com a ACC: acima de ~92 % (impossível com a bobina do mostrador em série) derruba ESC_V, os pull-ups dos portões da escada; R72–R79 vão a ESC_V (R112 1 kΩ do 5 V) | Fio do mostrador no 12 V (cheio, meio, vazio): escada inteira em série, 70 mA, nenhum resistor acima da potência (antes até 9,5 W) |
| 10 | Chicote (`chicote-montagem/bitolas.py`, critério CURTO_MOLE): farol baixo/alto e ventoinha 1,0 → 1,5 mm²; ACC, freio e buzina 0,75 → 1,0 mm². No J1 a ponta fica em 1,0 mm² (terminal Mini-Fit) | Com 16 A contínuos o fio de 1,5 mm² no feixe fica em ~96 °C (FLRY-B: 105 °C) |

Peças novas: TLV333 (C473369), TL431AIDBZR (C23892, pinagem DBZ = símbolo do KiCad), LMV331 (C34731), BSS138
(C7420339, preferred), SI2319CDS (C146287), BZT52C8V2S (C2932770); básicas: B5819W (C8598), 1N4148W (C81598), mais um
PTC 1812 e um 47 µF que já estavam na lista. Os 17 testes de comportamento passam nominais e com a fuga dos diodos a 85 °C.

Fica como está, de propósito:

- **Pulso 2a (+50 V, 50 µs)**: as PROFETs (grampo interno, ensaiadas pela Infineon), o Q8 e o D3 passam de 40 V por
  50 µs; a corrente é limitada (lâmpada de 85 Ω, R25 3,3k) e a energia fica em ~1 mJ.
- **Pulso 1 (−100 V)**: entradas do LM393 até −1,2 V, com corrente limitada pelos resistores de entrada.
- **Sem bateria em marcha lenta**: a lógica reinicia e o pisca recomeça a cada queda (não estava na lista; rodar sem bateria
  não é uso normal).
- **Bateria invertida**: continua queimando o fusível principal pelo SMBJ36A (ver acima).

## Quadro impresso (2026-12-10)

Para não furar a caixa de alumínio (umidade), as placas ficam num quadro impresso que entra inteiro na Hammond:

- **Cartucho:** base, anel do meio e anel de cima, empilhados com as duas placas e presos por 4 parafusos M3 nos cantos,
  fora das placas, com insertos de latão prensados a quente na base. A tampa aperta o cartucho contra o fundo: o quadro
  apoia duro no fundo e, em cima, almofadas de borracha dão a pré-carga (~100 N para segurar choques de ~50 g). Abas no
  piso encostam nas paredes e encaixam nos ressaltos dos parafusos da tampa. **O único furo é o do prensa-cabo.**
- **Borracha só nas bordas** das placas (tira de EPDM ou silicone de 1,5 × 3 mm, comprimida ~25 %), e não entre o
  cartucho e a caixa: com ~150 g sobre borracha o conjunto ressoaria perto de 300 Hz, na faixa do motor.
- **Faixa de 3 mm sem peças** em volta de cada placa (menos os conectores), para a borracha apertar; trilha com máscara
  passa por baixo (`vibracao.FAIXA_BORDA`).
- **Poste do quadro** (`Apoio_Pilar`, ponta de silicone encostando numa área sem peças, sem furo) entra automaticamente
  no ventre do 1º modo do andar de baixo se a vibração não passar do alvo; nesta placa não foi preciso.
- Modelo de vibração (`kicad/vibracao.py`, `MONTAGEM = "quadro"`): borda como mola em Z (2 × 2,5 MPa × 3 mm / 1,5 mm =
  10 N/mm por mm de borda, menos sob os conectores) e postes com Z fixo. Estudo de apoios na placa v4: só 4 furos davam
  470/691 Hz; com a borda em borracha 686/1299 Hz; com borracha e um poste 849/1560 Hz.
- Não comprei guia de borda pronta: as guias de cartão comerciais são de náilon com nervuras (sem amortecimento) e a
  Hammond não tem onde prendê-las. TPU impresso também não serve no lugar da borracha (deformação permanente sob
  compressão constante e calor).
- **Berço dos soquetes (2026-12-11).** Encaixar o plugue pede até 14,7 N por via no Mini-Fit (J1: ~175 N no máximo do
  catálogo) e 8 N por via no Micro-Fit (J2: ~130 N); sem apoio essa força ia toda para as soldas e as ilhas. Na base,
  cada soquete tem um bloco embaixo do corpo (0,3 mm de folga: a placa continua só na borracha e a vibração não muda) com
  um **lábio de 1,5 mm atrás do canto de baixo do corpo** (encaixar empurra o corpo contra o lábio, e a força vai para a
  base e dali para a parede da caixa oposta aos conectores, onde as abas encostam), **bochechas** nos lados e **orelhas**
  de 0,7 mm sobre a borda da face (seguram quando puxam o plugue ou o fio). Os 7 mm da frente ficam sem bloco: ali fica a
  rampa da trava, onde o braço do plugue engata. Uma **barra com vão por baixo**, a 22 mm da face dos soquetes, recebe as
  abraçadeiras do chicote, para a vibração dos fios não balançar os soquetes. Medidas do corpo: contorno de fabricação
  dos footprints; alturas 13,0 (Mini-Fit), 9,9 (Micro-Fit) e 14,0 mm (Mega-Fit, **conferir**: com 14 mm o Mega-Fit
  passa da altura reservada às peças, 13 mm, e o bloco dele vira um rebaixo de 0,3 mm no piso). **Conferir na peça** que
  o lábio fica abaixo da saída da fileira de terminais mais longe da placa. Cortes em `quadro-bercos.png`.
- Defeito corrigido: o lado dos conectores era escolhido só pelo primeiro conector da lista (o J3, no canto esquerdo), e
  os recortes dos plugues saíam na parede errada; agora vale o centro médio de todos.
- Umidade sem furo: verniz de proteção nas placas, sachê de sílica no quadro, placas longe do fundo e drenos no piso do
  quadro. Se aparecer condensação, um respiro com membrana (tipo Gore, M12) resolve, mas é um furo.

Gerador: `./ferramentas.sh python3 kicad/quadro.py` lê as placas e escreve `kicad/fabricacao/quadro/quadro.scad`
(parâmetros da caixa no topo, modelo em `kicad/quadro_modelo.scad`); com `--stl` gera os STL (base, meio, topo,
espaçadores) pela imagem `openscad/openscad` e a vista explodida em PNG. Impressão em ASA (PETG se a caixa não passar de
~60 °C), 4 perímetros, 40 % de preenchimento. **É uma primeira versão:** as medidas da caixa são as do desenho da Hammond
1590 (120 × 120 × 38); conferir na caixa comprada a altura interna, a inclinação das paredes, os ressaltos da tampa e a
posição do prensa-cabo antes de imprimir.
