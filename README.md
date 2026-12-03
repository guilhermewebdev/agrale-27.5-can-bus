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
| **1b. PCBs (KiCad)**: dois andares por caixa, quatro camadas, disposição por blocos, roteamento e DRC | `kicad/gerar_pcb.py` e `kicad/rotear_pcb.py` | `kicad/agrale-baixo.kicad_pcb`, `kicad/agrale-cima.kicad_pcb`, `kicad/frente/frente-baixo.kicad_pcb` e `kicad/frente/frente-cima.kicad_pcb` |
| **1c. Fabricação**: Gerbers, furação, BOM e posicionamento SMT | `kicad/gerar_fabricacao.py` | `gerbers-e-furacao.zip`, `bom-jlcpcb.csv` e `cpl-jlcpcb.csv` em `kicad/fabricacao/{baixo,cima}` e `kicad/frente/fabricacao/{baixo,cima}` |
| **2. Montagem do chicote (WireViz)**: fios com cor e bitola, uma emenda por região (frente, centro, motor, traseira) ligada por tronco à região da PCB, conectores sugeridos e lista de materiais | `chicote-montagem/gerar_montagem.py` + `dados/chicote.json` | `chicote-montagem/chicote.html`, `.svg`, `.bom.tsv` e `rabichos.tsv` |

Os arquivos gerados: não edite à mão, edite as fontes e rode `gerar.py`.

## Dois andares

Cada caixa tem duas placas do mesmo tamanho, uma sobre a outra (a caixa na moto precisa ser menor que 100 × 100 mm):

- **Andar de baixo** (potência): chaves PROFET/Wire Guard, proteção, fonte de 5 V e os conectores que levam corrente de carga.
  As peças ficam **na face de baixo**, viradas para o fundo da caixa; os conectores pendem da borda com a boca para fora.
- **Andar de cima** (lógica): ESP32-S3 com a antena na borda, USB-C vertical (acessível com a tampa aberta), rede CAN, entradas,
  painel/mostrador e os conectores só de sinal. As peças ficam **na face de cima**.
- **Interligação**: barra de pinos 2,54 mm (2 fileiras) na face de cima do andar de baixo e soquete fêmea de 8,5 mm na face de
  baixo do andar de cima: **11 mm entre as placas**, desencaixa para manutenção. Só passam sinais de comando, sensores e
  alimentação da lógica (+5 V, +3,3 V, terra em vários pinos); nenhuma corrente de carga.
- **Fixação**: os 4 furos M3 são os mesmos nas duas placas: espaçadores sextavados M3 × 11 mm entre elas (seguram a
  vibração; os pinos só fazem contato) e espaçadores mais altos entre o andar de baixo e o fundo da caixa (≥ 15 mm, para as
  peças da face de baixo e os conectores).
- Os conectores dos dois andares podem ficar na mesma borda: os de baixo pendem para baixo e os de cima saem para cima,
  com ~14 mm entre eles. Nada do andar de cima passa da borda.

Qual andar recebe cada bloco está em `ANDAR_DE_CIMA` (`kicad/gerar_pcb.py`); cada conector vai para o andar do seu
circuito, e o que leva saída de potência fica sempre embaixo. A pinagem da interligação sai sozinha das redes que têm peças
nos dois andares (J90/J91 na traseira, J290/J291 na frente, desenhados na folha de cada caixa).

**O repositório guarda só as fontes.** Esquemas, placas, imagens, listas de fabricação, documento de montagem e resultados da simulação são gerados pelos comandos acima (a primeira execução baixa os footprints e modelos 3D da biblioteca oficial do KiCad 9.0.9 e o Freerouting) e ficam fora do git.


No KiCad, os conectores Jn da PCB correspondem aos Pn na folha do chicote. J3 representa a entrada da bateria soldada na placa. Os componentes do chicote são marcados como "fora da placa".


Pendências do projeto aparecem em vermelho nas folhas do KiCad (no chicote, dentro de cada bloco; na PCB, num quadro próprio).

Bluetooth (diagnóstico de falhas, parâmetros, horímetro e manutenção): especificação em [BLUETOOTH.md](BLUETOOTH.md).

Compras (tudo o que falta comprar, para um pedido único): [COMPRAS.md](COMPRAS.md). Firmware: **Rust** (esp-idf-hal), ainda não começado.

Requisitos: Docker (o resto vem na imagem de ferramentas).
