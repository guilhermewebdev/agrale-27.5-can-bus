# Agrale — projeto elétrico

> **Versão atual:** duas caixas (traseira e frente) ligadas por rede CAN; ver [REDE-CAN.md](REDE-CAN.md). A versão anterior, com uma caixa só, é a tag `v1`. O projeto KiCad tem três folhas (chicote, caixa traseira, caixa da frente) e duas placas por caixa, empilhadas em dois andares (`kicad/agrale-baixo/-cima.kicad_pcb` e `kicad/frente/frente-baixo/-cima.kicad_pcb`; ver [Dois andares](#dois-andares)).

Tudo é gerado a partir das fontes com um comando:

```
./ferramentas.sh python3 gerar.py
```

`ferramentas.sh` roda o comando numa imagem Docker do projeto (`.docker/ferramentas.Dockerfile`: KiCad 9, WireViz, Graphviz, rsvg),
então nada precisa estar instalado no ambiente além do Docker. O `gerar.py` também confere a netlist do KiCad contra as fontes
(`kicad/verificar.py`) e roteia a placa com o Freerouting (num contêiner Java).

Imagens das placas (topo, baixo, 3D e trilhas de cada andar em `kicad/renders/{baixo,cima}` e `kicad/frente/renders/{baixo,cima}`): `./kicad/renderizar.sh`, depois do `gerar.py`.

Simulação dos circuitos analógicos (ngspice, valores tirados das tabelas das placas): `./ferramentas.sh python3 simulacao/simular.py` → `simulacao/RESULTADOS.md` e gráficos em `simulacao/resultados/`.

| Etapa | Fonte (editar aqui) | Saída |
|---|---|---|
| Dados do chicote: conectores, pinos, redes e cores dos fios | `dados/chicote.json` | usado pelas duas etapas abaixo |
| **1. Projeto (KiCad)**: chicote completo + as duas caixas (PCB), com verificação elétrica (ERC) do conjunto | `kicad/gerar_kicad.py` (tabela da PCB) + `dados/chicote.json` | `kicad/agrale.kicad_sch` (folhas `chicote.kicad_sch`, `caixa-traseira.kicad_sch` e `caixa-frente.kicad_sch`, esta gerada por `kicad/gerar_frente.py`; peças da frente na série 200) |
| **1b. PCBs (KiCad)**: dois andares por caixa, 2 camadas (4 só se alguma placa não fechar o roteamento), disposição por blocos, roteamento e DRC | `kicad/gerar_pcb.py` e `kicad/rotear_pcb.py` | `kicad/agrale-baixo.kicad_pcb`, `kicad/agrale-cima.kicad_pcb`, `kicad/frente/frente-baixo.kicad_pcb` e `kicad/frente/frente-cima.kicad_pcb` |
| **1c. Fabricação**: Gerbers, furação, BOM e posicionamento SMT | `kicad/gerar_fabricacao.py` | `gerbers-e-furacao.zip`, `bom-jlcpcb.csv` e `cpl-jlcpcb.csv` em `kicad/fabricacao/{baixo,cima}` e `kicad/frente/fabricacao/{baixo,cima}` |
| **1d. Painel**: as 4 placas num só arquivo (canal fresado, abas com picote, moldura), para pedir como um projeto único | `kicad/gerar_painel.py` (`./ferramentas.sh python3 kicad/gerar_painel.py`, depois do `gerar.py`) | `kicad/painel/painel.kicad_pcb`, `gerbers-e-furacao.zip` e imagens |
| **2. Montagem do chicote (WireViz)**: fios com cor e bitola, uma emenda por região (frente, centro, motor, traseira) ligada por tronco à região da PCB, conectores sugeridos e lista de materiais | `chicote-montagem/gerar_montagem.py` + `dados/chicote.json` | `chicote-montagem/chicote.html`, `.svg`, `.bom.tsv` e `rabichos.tsv` |

Os arquivos gerados: não edite à mão, edite as fontes e rode `gerar.py`.

## Dois andares

As quatro placas são de **2 camadas** (mais baratas, feitas por mais fabricantes): o gerador tenta 2 camadas em cada
placa e só passa para 4 se o roteamento não fechar (`CAMADAS_TENTATIVAS` em `kicad/gerar_pcb.py`). A placa nua precisa de
fábrica; a montagem (peças SMD numa face só de cada placa) pode ser feita em casa.

Cada caixa tem duas placas empilhadas (a caixa na moto precisa ser menor que 100 × 100 mm):

- **Andar de baixo** (potência): chaves PROFET/Wire Guard, proteção, fonte de 5 V e **todos os conectores do chicote**.
  As peças ficam **na face de baixo**, viradas para o fundo da caixa; os conectores pendem da borda com a boca para fora,
  todos do mesmo lado da pilha (nenhum plugue fica entre as placas nem do outro lado).
- **Andar de cima** (lógica): ESP32-S3 com a antena na borda, USB-C vertical (só para gravar; acessível com a tampa
  aberta), rede CAN, entradas e painel/mostrador. As peças ficam **na face de cima**. Pode ser menor que o de baixo.
- **Interligação de perfil baixo**: barra de pinos **torneada** (pinos redondos) 2,54 mm, 2 fileiras, na face de cima do
  andar de baixo e barra torneada fêmea na face de baixo do andar de cima: **~6 mm entre as placas** (conferir a soma das
  duas peças compradas e usar espaçadores dessa medida). Desencaixa para manutenção. Só passam sinais de comando, sensores,
  rede CAN e alimentação da lógica (+5 V, +3,3 V, terra em vários pinos); nenhuma corrente de carga.
- **Entre as placas** só ficam a interligação e as pontas dos pinos de furo passante (≤ ~2 mm de cada lado: cortar rente
  depois de soldar). Por isso as placas podem ficar tão próximas.
- **Fixação (uma coluna por furo)**, de baixo para cima:
  1. espaçador sextavado M3 × 15 mm fêmea–fêmea, parafusado no fundo da caixa;
  2. andar de baixo;
  3. espaçador M3 × 6 mm macho–fêmea: a rosca macho atravessa o andar de baixo e entra no espaçador de 15 mm;
  4. andar de cima;
  5. parafuso M3 × 6 com arruela de pressão (ou trava-rosca médio).

  Os furos ficam em vagas reservadas na disposição, onde se faz força nos plugues: no meio de cada coluna de
  conectores, no meio da fileira de baixo, depois de um conector sozinho e junto da interligação. A vaga vira furo das
  duas placas quando o andar de cima também está livre ali; senão é furo só do andar de baixo (espaçador de 15 mm
  embaixo e parafuso por cima, apertado antes de encaixar o andar de cima). Nenhum furo cai sobre uma peça (o gerador
  confere pelo contorno de cada uma). São os espaçadores que seguram a vibração e o esforço dos plugues; a interligação
  só faz o contato.
- **Alturas** (desenho em `kicad/renders/montagem.svg` e `kicad/frente/renders/montagem.svg`): fundo → 15 mm (peças e
  conectores da face de baixo, até ~13 mm, e 2 mm de folga) → andar de baixo 1,6 → 6 → andar de cima 1,6 → ~12 mm
  (USB-C vertical ~10 e folga) → tampa: **altura interna da caixa ~36 mm**. As alturas do Mini-Fit Jr. e do USB-C
  vertical ainda precisam ser conferidas no desenho do fabricante (não há modelo 3D deles na biblioteca).
- **Cabo da bateria (J3)**: dois fios de 2,5 mm² soldados direto na placa, entrando pela face de baixo; **a ancoragem fica no
  prensa-cabo da caixa**, não na placa. A antena da ESP32 fica na borda do andar de cima, com o andar de baixo sem cobre
  embaixo dela.

Qual andar recebe cada bloco está em `ANDAR_DE_CIMA` (`kicad/gerar_pcb.py`); os conectores do chicote ficam todos embaixo
(`CONECTORES_EM_CIMA = False`). A pinagem da interligação sai sozinha das redes que têm peças
nos dois andares (J90/J91 na traseira, J290/J291 na frente, desenhados na folha de cada caixa).

**O repositório guarda só as fontes.** Esquemas, placas, imagens, listas de fabricação, documento de montagem e resultados da simulação são gerados pelos comandos acima (a primeira execução baixa os footprints e modelos 3D da biblioteca oficial do KiCad 9.0.9 e o Freerouting) e ficam fora do git.


No KiCad, os conectores Jn da PCB correspondem aos Pn na folha do chicote. J3 representa a entrada da bateria soldada na placa. Os componentes do chicote são marcados como "fora da placa".


Pendências do projeto aparecem em vermelho nas folhas do KiCad (no chicote, dentro de cada bloco; na PCB, num quadro próprio).

Bluetooth (diagnóstico de falhas, parâmetros, horímetro e manutenção): especificação em [BLUETOOTH.md](BLUETOOTH.md).

Compras (tudo o que falta comprar, para um pedido único): [COMPRAS.md](COMPRAS.md). Firmware: **Rust** (esp-idf-hal), ainda não começado.

Requisitos: Docker (o resto vem na imagem de ferramentas).
