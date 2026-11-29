# Carcaça de termostato em linha (mangueira de 3/4")

A moto (Agrale 27.5, 2 tempos a carburador, cilindro com Nikasil) está sem termostato e o original não é mais
encontrado. Esta carcaça vai no meio da mangueira de 3/4", no lugar da carcaça atual, e recebe um termostato
pequeno e padronizado, que se compra de novo quando gastar.

Gerar as peças (STEP para usinar, STL para imprimir, imagens):

```
./ferramentas.sh /opt/cad/bin/python mecanica/termostato/gerar_carcaca.py
```

Saída em `mecanica/termostato/saida/` (fora do git): `carcaca_entrada.step/.stl`, `carcaca_saida.step/.stl`,
`montagem.step`, `vista.png` e `corte.png`.

## Termostato

| Item | Escolha |
|---|---|
| Tipo | termostato de cera de **1,25"** (borracha da aba com ~32 mm), o mesmo usado nos Thermo-Bob 2/3/4 |
| Temperatura | **131 °F (55 °C)**: indicado para 2 tempos **a carburador sem aquecimento do carburador**; 140 °F (60 °C) se tiver aquecimento do carburador |
| Onde comprar | Watt-Man "S3: Spare Thermostat for Thermo-Bob 3 or 4" (US$ 24,95) ou Selkirk Snowbike (mesma peça) |

Um termostato de carro de 82 °C (os comuns) é quente demais para este motor; o menor comum de catálogo é 71 °C.

**Todas as medidas do termostato no script são provisórias** (o fabricante não publica o desenho). Com o
termostato em mãos, medir e corrigir no topo de `gerar_carcaca.py` antes de usinar:

| Parâmetro | O que medir |
|---|---|
| `T_ABA_D` / `T_ABA_E` | diâmetro externo e espessura da borracha da aba |
| `T_CERA_ALT` / `T_CERA_D` | altura e maior diâmetro do lado do elemento de cera (fica na entrada, lado do motor) |
| `T_VALV_ALT` / `T_VALV_D` | altura e diâmetro do disco da válvula (lado da saída, para o radiador) |
| `T_CURSO` | quanto a válvula sobe quando abre (medir na água fervendo) |

O script confere as folgas e recusa medidas que não cabem (comprimento máximo de 100 mm sem os bicos, válvula
sem espaço para abrir, pouca borracha apoiada, parafusos em cima do anel).

## Como é a carcaça

- **Duas metades** presas por **4 parafusos M4 inox**: furo passante na metade de entrada, rosca M4 na de saída.
- A **borracha da aba do termostato** fica comprimida ~20 % entre as metades e veda entrada e saída.
  Um **anel de borracha externo de 38 × 2 mm (EPDM)** veda a carcaça para fora.
- **Bicos para mangueira de 3/4"** (19,4 mm, com dois ressaltos), passagem interna de 15,5 mm.
- **Sangria de ~2 mm²**: um rasgo que contorna a borracha da aba e deixa passar um fio de líquido com o
  termostato fechado. O líquido do motor não fica parado e o termômetro do cabeçote lê a temperatura real.
- **Orelha com furo de 6,4 mm** para prender no quadro: a carcaça não deve ficar pendurada só na mangueira.
- Medidas atuais: 55 mm de comprimento (+ 28 mm de cada bico) e 66 mm de diâmetro nas abas, dentro do espaço de
  10 cm de comprimento e ~10 cm de diâmetro da carcaça original.

O termostato vai com o **elemento de cera virado para a entrada** (lado do motor), como nos motores originais.

## Fabricação

| Processo | Uso |
|---|---|
| **Alumínio 6061 ou 6082 usinado** (torno + fresa; torneiro local ou JLCCNC a partir dos STEP) | **peça definitiva** |
| **Náilon PA12 (MJF/SLS)**, de preferência com carga de vidro (JLC3DP e similares) | alternativa definitiva (as carcaças de fábrica são de náilon com fibra) |
| **Resina de impressora 3D** | só protótipo para conferir encaixe e medidas (não aguenta a temperatura, a pressão e a vibração) |
| Filamento comum (PLA, PETG) | não serve |

Com alumínio, usar líquido de arrefecimento com aditivo próprio para alumínio.

## Material para a montagem

- 1 termostato de 1,25" de 131 °F (55 °C)
- 1 anel de borracha EPDM 38 × 2 mm
- 4 parafusos M4 × 20 inox com arruela (ou o comprimento que sobrar 2 mm além da rosca)
- 2 abraçadeiras para mangueira de 3/4"
- 1 parafuso M6 para a orelha + suporte no quadro

## Montagem e teste

1. **Teste do termostato na panela**, antes de montar:
   - aqueça água com um termômetro de cozinha;
   - ele deve começar a abrir perto de 55 °C;
   - perto da fervura, deve estar bem aberto;
   - ao esfriar, deve fechar.
2. Imprima a carcaça em resina e confira o encaixe do termostato, do anel e da mangueira.
   Corrija as medidas no script se precisar.
3. Mande usinar. Monte o termostato com a cera para o lado da entrada, coloque o anel, aperte os parafusos em
   cruz e sem exagero (a borracha veda, não o aperto).
4. Na moto: complete o líquido e sangre o ar. Com o motor frio, a mangueira depois da carcaça fica fria até o
   motor esquentar; perto de 55 °C ela esquenta e o termômetro estabiliza.
