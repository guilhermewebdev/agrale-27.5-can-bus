# Guia de montagem do chicote

Complementa a montagem gerada (`chicote.html`, `chicote.bom.tsv`) e a tabela de emendas (`emendas.tsv`),
todas geradas de `dados/chicote.json` por `./ferramentas.sh python3 gerar.py`.

## Fio

- **Tipo:** GXL (SAE J1128): cobre multifilar, isolamento de polietileno reticulado (XLPE), 125 °C.
  Resiste a calor, óleo e combustível, e a parede encaixa bem na vedação dos conectores Deutsch.
- **Alternativas:**
  - TXL: mesmo material, parede mais fina; nas bitolas finas fica no limite da vedação Deutsch.
  - Longe do motor (painel, setas, traseira): cabo automotivo PVC de **105 °C** de fabricante conhecido.
- **Nunca:** alumínio cobreado (CCA), cabo rígido de instalação predial, silicone (rasga e incha com combustível).
- **Onde comprar (Brasil):**
  - Condvolt (SAE J1128 TXL/GXL/SXL, sob orçamento);
  - kits TXL importados (Amazon, AliExpress): confira "copper"/"tinned copper", não "CCA";
  - cabo automotivo 105 °C nacional para as áreas frias.
- **Cores:** cor base + listra no projeto. Fio listrado em pouca quantidade é difícil de achar; use a cor base e
  identifique cada fio com anilha ou etiqueta termorretrátil com o nome do circuito (coluna "notes" da montagem).

| Bitola do projeto | AWG | Uso |
|---|---|---|
| 0,5 mm² | 20 | sensores, mostrador, indicadores, chave, posição, corte do CDI, AUX |
| 0,75 mm² | 18 | lâmpadas, setas, freio, buzina, ramais do ACC e do terra |
| 1,0 mm² | 16 | farol, tronco do ACC |
| 1,5 mm² | 14 | ventoinha, estator, massa do motor |
| 2,0 mm² | 14 | saída e terra do regulador (entram no conector Deutsch DT) |
| 2,5 mm² | 12 | bateria, fusível principal, tronco do terra (só em olhal, parafuso ou DTP) |

Contatos Deutsch DT tamanho 16: 20–16 AWG (há versão para 14 AWG). Nada abaixo de 0,5 mm² nem acima de 2,0 mm² em conector DT.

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
2. Use `rabichos.tsv` para identificar o pino da placa, a rede e a seção prevista. Escolha um fio automotivo flexível cuja seção e **diâmetro externo medido** caibam nos dois terminais. Para o Micro-Fit, 43030-0007 atende 20–24 AWG. Para 0,75 mm² use o 43030-0038 com isolação de até 1,85 mm. A capa GXL típica da lista do chicote pode ultrapassar esse diâmetro, então confira um fio de isolação fina antes de encomendar o lote. No CAN use os terminais da bitola real do cabo e mantenha CAN_H e CAN_L trançados até perto dos contatos. [Molex 43030](https://www.molex.com/en-us/products/series-chart/43030)
3. Prefira fio contínuo quando a mesma seção couber nas duas pontas. Quando for necessária uma transição, mantenha a seção externa e use luva de crimpagem que aceite ambas as pontas com termorretrátil adesivo. Escalone emendas e coloque-as em trecho fixo, longe da articulação do guidão. Confira se a proteção protege a menor bitola de todo o circuito.
4. Etiquete os rabichos nas duas pontas. J8, J13 e J14 têm a mesma carcaça de duas vias, mas a luz de posição tem terra no pino 1 e as setas no pino 2. J5 e J7 compartilham a carcaça Mini-Fit de quatro vias, e J9 e J11 compartilham a carcaça Micro-Fit de quatro vias. Use comprimentos e caminhos que dificultem trocas e confira trava, retenção e continuidade pino a pino antes de energizar.

## Ferramentas e material

- **Alicates:**
  - de catraca para luvas sem isolamento e terminais olhal;
  - de crimpar contatos Deutsch (contatos de tamanho 16 e 12).
- **Termorretrátil:** com cola 3:1, em vários diâmetros.
- **Terminais e barra:** terminais olhal com termorretrátil; barra de terra de 6–10 pontos para a frente da moto.
- **Identificação:** anilhas ou etiquetas termorretráteis.
