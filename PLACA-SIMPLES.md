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

## Mostrador de combustível (sensor 0 Ω cheio / 190 Ω vazio; mostrador 0 Ω vazio / 190 Ω cheio)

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

## Resultado atual (v3, 2026-12-09)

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

Montagem: placas presas pelos furos com ilhós de silicone M3 e 1–2 mm de folga até a parede; tira de borracha de ~1,5 mm
(EPDM ou neoprene adesivo) nas paredes só como para-choque, com recorte na parede dos conectores. Placa apertada contra a
borracha passaria a vibração da caixa. Conferir na caixa comprada os ressaltos dos parafusos da tampa e a inclinação das paredes.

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
