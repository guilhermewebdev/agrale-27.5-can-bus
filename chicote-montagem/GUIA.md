# Guia de montagem do chicote

Complementa a montagem gerada (`chicote.html`, `chicote.bom.tsv`) e a tabela de emendas (`emendas.tsv`),
todas geradas de `dados/chicote.json` por `./ferramentas.sh python3 gerar.py`.

## Por onde começar

O guia de trabalho é **`guia-bancada.html`** (abre no celular ou imprime). Ele traz, zona por zona da moto, os componentes
a ligar, cada conector pino a pino (circuito, cor, seção, número do fio, terminal e para onde vai) e as emendas. No fim
vêm a lista de corte com comprimentos, o cabo pronto da marcha, as passagens, o teste de continuidade e a folha de
etiquetas. O diagrama `chicote.html` (WireViz) usa a mesma numeração de fios (W…) e serve de referência.

Os comprimentos começam estimados. Meça na moto com um barbante e anote em `dados/chicote.json` → `"comprimentos"`:
por fio (`"W12": 1.35`) ou entre zonas (`"frente-direita": 1.6`). O guia gerado de novo passa a usar as medidas.

## Fio

- **Tipo:** FLRY-B (ISO 6722, parede fina): cobre multifilar, isolação de PVC, 105 °C.
  Perto do escapamento, use FLR2X-B (XLPE, 125 °C). A parede fina reduz o feixe em ~20 % e cabe nos terminais Molex.
- **Nunca:** alumínio cobreado (CCA), cabo rígido de instalação predial, silicone (rasga e incha com combustível).
- **Cores:** cor base + listra no projeto. Fio listrado em pouca quantidade é difícil de achar; use a cor base e
  identifique cada fio pela etiqueta (número W… e circuito) da folha de etiquetas.
- **Bitolas:** calculadas por `bitolas.py` (corrente × 1,5, motor com partida 2×, queda ≤ 0,3 V ida e volta,
  mínimo 0,5 mm² nos sinais e 0,75 mm² nos circuitos de carga).

| Bitola | AWG | Uso |
|---|---|---|
| 0,5 mm² | 20 | sinais (punhos, chave, sensores, mostradores), luzes do painel |
| 0,75 mm² | 18 | ACC, luz de freio, buzina, ramais do terra |
| 1,0 mm² | 16 | faróis, setas, ventoinha |
| 1,5 mm² | 14 | estator, massas no quadro, tronco do terra |
| 2,0–2,5 mm² | 14–12 | bateria, fusível principal, regulador (olhal, Mega-Fit) |

**Terminais:**
- **Caixa:**
  - J1: Mini-Fit HCS, até 1,0 mm²;
  - J2: Micro-Fit 43030, até 0,5 mm²;
  - J3: Mega-Fit, 12–14 AWG.
- **Componentes:** Deutsch DT com contato tamanho 16, 0,5–1,0 mm². Nada abaixo de 0,5 mm² em contato Deutsch.

**Cabo da marcha:** multivias PUR 8 × 0,5 mm², contínuo do sensor de marcha (motor) ao mostrador (frente), com
contatos Deutsch nas duas pontas. As cores do cabo não são as do projeto: anote a correspondência no guia de bancada.

## Emendas e derivações

A estratégia de cada emenda está em `emendas.tsv` e no campo de cada emenda na montagem. Ela é calculada pela quantidade de fios e pela soma das seções:

| Situação | Estratégia |
|---|---|
| 3–6 fios, soma até 6 mm² | **emenda de ponta**: todos os fios entram pelo mesmo lado de uma luva sem isolamento, crimpada com alicate de catraca, e a ponta é fechada com **termorretrátil com cola 3:1** |
| terras grandes (soma > 6 mm²) | **parafuso de massa** com terminais olhal (máx. ~3 por parafuso), ou **barra de terra** quando há mais de 6 fios |
| BAT+ (bateria, regulador, AUX, caixa) | **pino de distribuição** na saída do fusível principal, com terminais olhal |
| derivação 1 → 2 no meio do feixe | luva em "Y" (um fio de um lado, dois do outro), mesma regra de tamanho |

**Tamanho da luva:** pela soma das seções dos fios que entram nela.

| Soma das seções | Luva |
|---|---|
| até 1,5 mm² | 0,5–1,5 mm² |
| até 2,5 mm² | 1,5–2,5 mm² |
| até 6 mm² | 4–6 mm² |

**Regras:**
1. **Bitolas diferentes na mesma luva:** enrolar os fios finos em volta do grosso antes de crimpar, ou usar luva de redução. Dobrar o fio fino sobre ele mesmo resiste pior à vibração.
2. **Sem solda pura** nas emendas: o ponto rígido trinca com a vibração. Se soldar, use termorretrátil longo para aliviar o esforço.
3. **Teste de puxão** em cada fio antes de fechar o termorretrátil.
4. **Nunca emendar em trecho que dobra:** os fios que passam pela coluna de direção, da caixa para o guidão, são contínuos.
5. **Escalonar emendas** do mesmo feixe alguns centímetros, para não formar calombo.
6. **Abraçadeira dos dois lados** de cada emenda; a derivação sai do feixe já na direção certa, sem dobra forte junto da luva.
7. **Termorretrátil** cobrindo a luva e alguns diâmetros de fio para cada lado.
8. **Fio da bobina de pulso do estator** (sem uso com o CDI digital): isolar a ponta com termorretrátil com cola.

## Proteção do feixe

- Malha expansível de poliéster no chicote em geral.
- Conduíte corrugado bipartido de poliamida (~125 °C) perto do motor e onde houver atrito.
- Use prensa-cabos com inserto dimensionado para o diâmetro real do cabo ou dos fios. Deixe folga para destravar os plugues e fixe o feixe dentro da caixa. J3 usa cabo de bateria soldado na placa; a ancoragem é feita no prensa-cabo da caixa. Aplique verniz protetor fora das áreas de contato.
- Os conectores da moto ficam no farol, na luz de posição, nos punhos e nas setas. Faça rabichos com a contraparte correspondente de um lado e o Molex da placa do outro.

## Rabichos da caixa

1. Identifique a carcaça pelo passo medido entre cavidades, trava, polarização e número de vias. Confira os pinos pela numeração moldada e por continuidade no componente. A pinagem dos punhos deve ser confirmada no conjunto instalado. As cores da moto podem diferir das cores do projeto.
2. Use `rabichos.tsv` para identificar o pino da placa, a rede e a seção prevista. Escolha um fio automotivo flexível cuja seção e **diâmetro externo medido** caibam nos dois terminais. Para o Micro-Fit, 43030-0007 atende 20–24 AWG. Para 0,75 mm² use o 43030-0038 com isolação de até 1,85 mm. O FLRY-B de 0,5 mm² tem ~1,6 mm de diâmetro e cabe; confira uma amostra antes de encomendar o lote. [Molex 43030](https://www.molex.com/en-us/products/series-chart/43030)
3. Prefira fio contínuo quando a mesma seção couber nas duas pontas. Quando for necessária uma transição, mantenha a seção externa e use luva de crimpagem que aceite ambas as pontas com termorretrátil adesivo. Escalone emendas e coloque-as em trecho fixo, longe da articulação do guidão. Confira se a proteção protege a menor bitola de todo o circuito.
4. Etiquete os fios nas duas pontas. Os conectores da caixa têm carcaças diferentes (J1 Mini-Fit 12, J2 Micro-Fit 16, J3 Mega-Fit 2) e não se trocam; nas contrapartes Deutsch de mesmo número de vias (setas, buzina, sensores), use comprimentos e caminhos que dificultem trocas e confira trava, retenção e continuidade pino a pino antes de energizar.

## Ferramentas e material

- **Alicates:**
  - de catraca para luvas sem isolamento e terminais olhal;
  - de crimpar contatos Deutsch (tamanho 16);
  - de crimpar terminais Molex Mini-Fit/Micro-Fit (ex.: Molex 63819 ou similar para 16–24 AWG).
- **Termorretrátil:** com cola 3:1, em vários diâmetros.
- **Terminais e barra:** terminais olhal com termorretrátil; barra de terra de 6–10 pontos para a frente da moto.
- **Identificação:** anilhas ou etiquetas termorretráteis.
