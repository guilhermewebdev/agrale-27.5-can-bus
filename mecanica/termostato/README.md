# Carcaça de termostato em linha (mangueira de 3/4")

A moto (Agrale 27.5, 2 tempos a carburador, cilindro com Nikasil) está sem termostato e o original não é mais
encontrado. Esta carcaça vai no meio da mangueira de 3/4", no lugar da carcaça atual, e recebe um termostato
de motor de popa vendido no Brasil, que se compra de novo quando gastar.

Gerar as peças e o desenho:

```
./ferramentas.sh /opt/cad/bin/python mecanica/termostato/gerar_carcaca.py
```

Saída em `mecanica/termostato/saida/` (fora do git):

| Arquivo | Para quê |
|---|---|
| `desenho_torno.pdf` | **desenho técnico cotado das duas metades (para o torneiro)** |
| `carcaca_entrada.step`, `carcaca_saida.step`, `montagem.step` | modelo 3D (abre em FreeCAD, Fusion, Onshape, SolidWorks; serve para CNC) |
| `carcaca_entrada.stl`, `carcaca_saida.stl` | impressão 3D (protótipo para conferir encaixe) |
| `vista.png`, `corte.png` | imagens |

O desenho é feito em CAD por código (CadQuery, mesmo motor geométrico do FreeCAD): as medidas ficam no topo do
script, e o script confere as folgas e recusa medidas que não cabem.

## Termostato

| Item | Escolha |
|---|---|
| Peça | termostato de **motor de popa Yamaha 2 tempos** (15/25/30/40 HP): **6E5-12411-30** |
| Equivalentes | Yamaha 688-12411 e 6H3-12411; Sierra 18-3622; GHmarine 18-3540; Parsun T15-04000010 (Hidea) |
| Temperatura | **abre a 50 °C**: faixa certa para 2 tempos a carburador |
| Medidas (anúncio) | 34 mm de aba, 27 mm de passagem, 17 mm de altura |
| Junta | Yamaha **688-12414** (vem junto em alguns kits) ou recortada de papelão hidráulico de 0,8 mm |
| Onde comprar | lojas náuticas, Mercado Livre (~R$ 114), Amazon Brasil |

A passagem do termostato (573 mm²) é maior que a da mangueira (285 mm²): não estrangula o fluxo.

**Medidas a conferir na peça antes de usinar** (marcadas PROVISÓRIO no script):

| Parâmetro | O que medir |
|---|---|
| `T_ABA_D` | diâmetro externo da aba (anúncio: 34 mm) |
| `T_ABA_E` | espessura da aba metálica |
| `T_CERA_ALT` / `T_CERA_D` | altura e maior diâmetro abaixo da aba (elemento de cera, fica na entrada, lado do motor) |
| `T_ALTURA` | altura total (anúncio: 17 mm) |
| `T_CURSO` | quanto a válvula se move ao abrir (medir na panela, com a água a ~70 °C) |
| `JUNTA_E` | espessura da junta |

## Como é a carcaça

- **Duas metades de revolução** (torno manual) presas por **4 parafusos M4 inox**: furo passante na metade de
  entrada, rosca M4 na de saída. Os furos são feitos na furadeira, com as duas metades presas juntas.
- A **aba do termostato** fica num rebaixo da metade de entrada, **sobre a junta**, e a face da metade de saída a
  aperta. Um **anel EPDM 40 × 2 mm** veda a carcaça para fora.
- **Bicos para mangueira de 3/4"** (19,4 mm, dois ressaltos), passagem interna de 15,5 mm.
- **Sangria de ~2 mm²**: um rasgo de lima na parede do rebaixo e na face da metade de saída, mais um **recorte de
  ~2 mm na junta** no mesmo ponto. Com o termostato fechado passa um fio de líquido: o líquido do motor não fica
  parado e o termômetro do cabeçote lê a temperatura real.
- **Fixação no quadro**: abraçadeira tipo "P" com borracha em volta do corpo (a carcaça não fica pendurada só na mangueira).
- Medidas atuais: **41,6 mm de comprimento** (+ 28 mm de cada bico) e **66 mm de diâmetro** nas abas.

O termostato vai com o **elemento de cera virado para a entrada** (lado do motor).

## Fabricação

| Processo | Uso |
|---|---|
| **Torno manual** + furadeira + lima, em **alumínio 6061 ou 6082** | **peça definitiva** (desenho em `desenho_torno.pdf`) |
| Torno/fresa CNC (JLCCNC ou outro), a partir dos STEP | alternativa |
| Náilon PA12 (MJF/SLS), de preferência com carga de vidro | alternativa definitiva (carcaças de fábrica são de náilon com fibra) |
| Resina de impressora 3D | só protótipo para conferir encaixe |
| Filamento comum (PLA, PETG) | não serve |

Com alumínio, usar líquido de arrefecimento com aditivo próprio para alumínio.

## Material para a montagem

- 1 termostato Yamaha 6E5-12411-30 (ou equivalente) e 1 junta 688-12414 (ou papelão hidráulico 0,8 mm)
- 1 anel de borracha EPDM 40 × 2 mm
- 4 parafusos M4 × 20 inox com arruela
- 2 abraçadeiras para mangueira de 3/4"
- 1 abraçadeira tipo "P" com borracha para ~Ø53 mm + parafuso no quadro

## Montagem e teste

1. **Teste do termostato na panela**, antes de montar:
   - aqueça água com um termômetro de cozinha;
   - ele deve começar a abrir perto de 50 °C;
   - a ~70 °C, deve estar bem aberto (meça o curso);
   - ao esfriar, deve fechar.
2. Meça o termostato, corrija as medidas no script, gere de novo e, se quiser, imprima um protótipo para conferir.
3. Mande tornear. Recorte a junta com o furo do centro e o recorte da sangria alinhado com os rasgos.
4. Monte o termostato com a cera para o lado da entrada, coloque o anel, aperte os parafusos em cruz e sem exagero.
5. Na moto: complete o líquido e sangre o ar. Com o motor frio, a mangueira depois da carcaça fica fria até o
   motor esquentar; perto de 50 °C ela esquenta e o termômetro estabiliza.
