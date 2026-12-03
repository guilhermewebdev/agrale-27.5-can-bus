# Agrale — projeto elétrico

> **Versão atual:** duas caixas (traseira e frente) ligadas por rede CAN; ver [REDE-CAN.md](REDE-CAN.md). A versão anterior, com uma caixa só, é a tag `v1`. O projeto KiCad tem três folhas (chicote, caixa traseira, caixa da frente) e duas placas (`kicad/agrale.kicad_pcb` e `kicad/frente/frente.kicad_pcb`).

Tudo é gerado a partir das fontes com um comando:

```
./ferramentas.sh python3 gerar.py
```

`ferramentas.sh` roda o comando numa imagem Docker do projeto (`.docker/ferramentas.Dockerfile`: KiCad 9, WireViz, Graphviz, rsvg),
então nada precisa estar instalado no ambiente além do Docker. O `gerar.py` também confere a netlist do KiCad contra as fontes
(`kicad/verificar.py`) e roteia a placa com o Freerouting (num contêiner Java).

Imagens da placa (topo, baixo, 3D e trilhas em `kicad/renders`): `./kicad/renderizar.sh`, depois do `gerar.py`.

Imagens do estudo de dois andares: `./kicad/renderizar.sh --andares` e [galeria dos quatro andares](kicad/visualizar_andares.html).

Estudo mecânico em dois andares: `./ferramentas.sh python3 kicad/estudar_andares.py`, depois de gerar a biblioteca de footprints com `gerar.py`. Os arquivos de posicionamento e as redes que cruzam entre os andares saem em `kicad/.rota/andares/`. O footprint J900 representa uma interligação preliminar de 24 pinos com pinagem no arquivo TSV. É preciso definir o par macho e fêmea, fixação, altura entre placas e capacidade de corrente. As medidas são dos contornos das PCBs. A caixa, a saída e curvatura dos cabos, o conector entre placas e os espaçadores precisam ser definidos antes do roteamento.

Simulação dos circuitos analógicos (ngspice, valores tirados das tabelas das placas): `./ferramentas.sh python3 simulacao/simular.py` → `simulacao/RESULTADOS.md` e gráficos em `simulacao/resultados/`.

| Etapa | Fonte (editar aqui) | Saída |
|---|---|---|
| Dados do chicote: conectores, pinos, redes e cores dos fios | `dados/chicote.json` | usado pelas duas etapas abaixo |
| **1. Projeto (KiCad)**: chicote completo + as duas caixas (PCB), com verificação elétrica (ERC) do conjunto | `kicad/gerar_kicad.py` (tabela da PCB) + `dados/chicote.json` | `kicad/agrale.kicad_sch` (folhas `chicote.kicad_sch`, `caixa-traseira.kicad_sch` e `caixa-frente.kicad_sch`, esta gerada por `kicad/gerar_frente.py`; peças da frente na série 200) |
| **1b. PCBs (KiCad)**: quatro camadas, disposição por blocos, roteamento e DRC | `kicad/gerar_pcb.py` e `kicad/rotear_pcb.py` | `kicad/agrale.kicad_pcb` e `kicad/frente/frente.kicad_pcb` |
| **1c. Fabricação**: Gerbers, furação, BOM e posicionamento SMT | `kicad/gerar_fabricacao.py` | `gerbers-e-furacao.zip`, `bom-jlcpcb.csv` e `cpl-jlcpcb.csv` em `kicad/fabricacao` e `kicad/frente/fabricacao` |
| **2. Montagem do chicote (WireViz)**: fios com cor e bitola, uma emenda por região (frente, centro, motor, traseira) ligada por tronco à região da PCB, conectores sugeridos e lista de materiais | `chicote-montagem/gerar_montagem.py` + `dados/chicote.json` | `chicote-montagem/chicote.html`, `.svg`, `.bom.tsv` e `rabichos.tsv` |

Os arquivos gerados: não edite à mão, edite as fontes e rode `gerar.py`.

**O repositório guarda só as fontes.** Esquemas, placas, imagens, listas de fabricação, documento de montagem e resultados da simulação são gerados pelos comandos acima (a primeira execução baixa os footprints e modelos 3D da biblioteca oficial do KiCad 9.0.9 e o Freerouting) e ficam fora do git.


No KiCad, os conectores Jn da PCB correspondem aos Pn na folha do chicote. J3 representa a entrada da bateria soldada na placa. Os componentes do chicote são marcados como "fora da placa".


Pendências do projeto aparecem em vermelho nas folhas do KiCad (no chicote, dentro de cada bloco; na PCB, num quadro próprio).

Bluetooth (diagnóstico de falhas, parâmetros, horímetro e manutenção): especificação em [BLUETOOTH.md](BLUETOOTH.md).

Compras (tudo o que falta comprar, para um pedido único): [COMPRAS.md](COMPRAS.md). Firmware: **Rust** (esp-idf-hal), ainda não começado.

Requisitos: Docker (o resto vem na imagem de ferramentas).
