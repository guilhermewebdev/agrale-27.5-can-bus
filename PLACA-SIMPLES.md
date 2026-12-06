# Placa simples (branch `placa-simples`)

Estudo de 2026-12-06. Objetivo: **uma placa só, atrás, sem ESP32 e sem caixa na frente**, abaixo de R$ 1.000 entregue
(a versão com ESP32, em `frente-simples`, saía por R$ 2.600–2.800 com três placas montadas). Mantém a ideia do projeto:
chaves eletrônicas protegidas no lugar dos relés, fios finos de comando na articulação, ventoinha por temperatura,
mostrador de combustível com a leitura invertida.

## Por que fica tão mais barata

| Item | `frente-simples` | Placa simples |
|---|---|---|
| Placas montadas (uma preparação de montagem cada) | 3 | 1 |
| Tipos de peça que pagam a taxa de US$ 3,09 (extended) | 28 | 2 (chave PROFET dupla e TVS) |
| Camadas / cobre | 4 + 4 + 2 camadas, 2 oz | 2 camadas, 1 oz (2 oz se a conferência de corrente pedir) |
| Fonte de 5 V / 3,3 V | conversor LMR16006 + LDO | **nenhuma** (ver abaixo) |
| Pedido JLCPCB (5 placas, 2 montadas) | US$ 240 | **~US$ 33** (1 oz) / ~US$ 41 (2 oz) |
| Entregue no Brasil (frete US$ 12–20 + impostos) | R$ 2.600–2.800 | **R$ 306–663** |

Faixa do entregue: JLCPCB no Remessa Conforme com frete barato (US$ 57) até não certificada, 2 oz e frete de US$ 20
(US$ 123). Com 1 oz e frete de US$ 12 a remessa fica abaixo de US$ 50 (sem imposto de importação, se a JLCPCB for
certificada; não há confirmação). Fora: conectores, caixa e peças soldadas à mão (como hoje).

## Chaves: 4 × BTS7008-2EPA (duas saídas por chip, um tipo de peça só)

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
  chip 1: o farol baixo acende com a chave e troca pelo alto sem lógica nenhuma.
- **Freio:** a manete entra no IN do freio; o pedal traseiro continua ligando a lâmpada direto, como no original.
- **Pisca-alerta (decisão 2026-12-06: fica só a entrada):** o punho atual não tem o botão. A placa já traz a entrada
  J2.11 (liga as duas setas pelo mesmo pisca e alimenta a lógica, então funciona com a chave desligada se o botão for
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
| **Trimpot multivoltas 3296W, soldado à mão junto com os conectores** (recomendado) | ~R$ 3 | ajusta medindo a tensão num ponto de teste contra uma tabela (temperatura × tensão) no README; selado, segura vibração |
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

## Estado

O gerador já produz essa placa (folha "Caixa", 147 peças, ERC sem erro, ligações conferidas contra `dados/chicote.json`):
`./ferramentas.sh python3 gerar.py`. Detalhes do circuito na nota da folha e nos comentários de `kicad/gerar_kicad.py`.
A firmware e as simulações de `simulacao/` são da versão com ESP32 (`frente-simples`) e não valem para esta placa.

Fontes: folha de dados BTS7008-2EPA, rev. 1.20 (2020-12-14); jlcsearch (tscircuit) para códigos e estoque da JLCPCB,
2026-12-06; pesquisa de preços de módulos, mostradores e caixas (eBay, Amazon, Mercado Livre, AliExpress), 2026-12-06.
