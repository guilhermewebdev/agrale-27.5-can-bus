# Agrale — projeto elétrico

> **Versão atual (tag `v3`):** placa simples, uma caixa atrás sem ESP32 nem rede, em dois andares de 2 camadas e 1 oz, 89 × 80 mm (`kicad/agrale-baixo/-cima.kicad_pcb`); setas e ventoinha/ACC na BTS7040-2EPA, roda livre na buzina e saídas de pelo menos 1,5 mm depois dos testes de energia; ver [PLACA-SIMPLES.md](PLACA-SIMPLES.md). A `v2` é a mesma placa antes dessas mudanças (96 × 75 mm). A versão com duas caixas ligadas por rede CAN ([REDE-CAN.md](REDE-CAN.md)) ficou no commit `f34327a` da main; a versão com uma caixa só e ESP32 é a tag `v1`. Para gerar tudo e atualizar o visualizador: `./gerar.sh`.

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
| **1b. PCBs (KiCad)**: traseira com dois andares de 4 camadas (GND por plano interno), frente com uma placa de 2 camadas; disposição por blocos, roteamento e DRC | `kicad/gerar_pcb.py` e `kicad/rotear_pcb.py` | `kicad/agrale-baixo.kicad_pcb`, `kicad/agrale-cima.kicad_pcb`, `kicad/frente/frente-baixo.kicad_pcb` e `kicad/frente/frente-cima.kicad_pcb` |
| **1c. Fabricação**: Gerbers, furação, BOM e posicionamento SMT | `kicad/gerar_fabricacao.py` | `gerbers-e-furacao.zip`, `bom-jlcpcb.csv` e `cpl-jlcpcb.csv` em `kicad/fabricacao/{baixo,cima}` e `kicad/frente/fabricacao/{baixo,cima}` |
| **1d. Orçamento JLCPCB**: placa + montagem + peças, por andar e em painel (tabela de preços da tscircuit, 2026-11-12) | `kicad/orcamento.py` (códigos LCSC de `kicad/pecas_lcsc.json`, procurados por `python3 kicad/buscar_lcsc.py`, preferindo peças basic) | `kicad/fabricacao/orcamento.md` |
| **1d. Painel**: as 4 placas num só arquivo (canal fresado, abas com picote, moldura), para pedir como um projeto único | `kicad/gerar_painel.py` (`./ferramentas.sh python3 kicad/gerar_painel.py`, depois do `gerar.py`) | `kicad/painel/painel.kicad_pcb`, `gerbers-e-furacao.zip` e imagens |
| **2. Montagem do chicote (WireViz)**: fios com cor e bitola, uma emenda por região (frente, centro, motor, traseira) ligada por tronco à região da PCB, conectores sugeridos e lista de materiais | `chicote-montagem/gerar_montagem.py` + `dados/chicote.json` | `chicote-montagem/chicote.html`, `.svg`, `.bom.tsv` e `rabichos.tsv` |

Os arquivos gerados: não edite à mão, edite as fontes e rode `gerar.py`.

## Dois andares

**Camadas e cobre.** A caixa da frente é uma placa só, de **2 camadas** e cobre de **2 oz** (a FRENTE_12V, 6,5 A, não
cabe com 1 oz numa trilha que ainda deixe a placa fechar o roteamento). Os dois andares da traseira são
de **4 camadas** (sinal / plano de GND / sinal / sinal); o andar de baixo com **cobre externo de 2 oz** e o de cima,
que só tem sinais e 5/3,3 V, com 1 oz. Com 1 oz embaixo as trilhas da bateria
(25 A) e da ignição (14,4 A) passavam muito do aquecimento admitido. Tudo é dimensionado a **14,4 V** (motor ligado,
regulador-retificador carregando), não aos 12 V nominais. Cada placa é um pedido separado (mais barato que painel: todas cabem na oferta de até 100 × 100 mm e na montagem
econômica de uma face); as opções de cada pedido saem em `fabricacao/pedido.md` de cada placa. A placa nua precisa de fábrica; a montagem (peças SMD numa face
só de cada placa) pode ser feita em casa.

**Roteamento** (`kicad/rotear_pcb.py`, Freerouting num contêiner):

- Nas placas de 4 camadas o GND não é roteado: cada pad SMD de GND ganha uma via curta até o plano da primeira camada
  interna, que nenhuma trilha usa. No andar de cima eram 85 dos 395 pads, e era o que deixava ligações sem rota.
- **Potência primeiro** (`kicad/potencia_pre.py`): nas placas de 4 camadas os troncos que o roteador não consegue fazer
  na largura certa (bateria J3 -> U3/U6/F7, ignição U3 -> U23) são traçados antes, por A* numa grade de 0,25 mm, com
  até 3 mm, e entram travados. O Freerouting liga os sinais e os ramos menores em volta. Sem isso a IGN saía dando a
  volta na placa e as faixas de cobre postas depois da rota eram picotadas pelos sinais.
- As outras trilhas de potência ficam nas faces de fora, até 1,5 mm, com prioridade sobre os sinais; o que faltar de
  largura vira área de cobre da própria rede. U3/U6 ficam com a ponta sem pinos (pad exposto = VS) para o J3, e as
  saídas do U3 viradas para as cargas.
- O pisca (TLC555) fica no andar de cima: é só sinal, e no andar de baixo tomava o espaço das trilhas grossas.
- Disposição: entre as de área parecida, o gerador ordena pelo comprimento das ligações (pesado pela corrente) e faz uma
  rota rápida (40 passadas, sem otimizador) das melhores; a rota completa fica só para a vencedora.
- Conferência de corrente (`kicad/correntes.py`): trilhas, vias e áreas de cobre (malha de 0,5 mm) como rede de
  resistores, aquecimento pelo IPC-2221, junção das chaves.

Cada caixa tem duas placas empilhadas (a caixa na moto precisa ser menor que 100 × 100 mm):

- **Andar de baixo** (potência): chaves PROFET+2, proteção, fonte de 5 V e **todos os conectores do chicote**.
  As peças ficam **na face de baixo**, viradas para o fundo da caixa; os conectores pendem da borda com a boca para fora,
  todos do mesmo lado da pilha (nenhum plugue fica entre as placas nem do outro lado).
- **Andar de cima** (lógica): ESP32-S3-WROOM-1U (antena externa) na borda, conector de gravação de 4 pinos (5 V, D−, D+, GND;
  cabo adaptador USB-A, só com a tampa aberta), rede CAN, entradas e painel/mostrador. As peças ficam **na face de cima**. Pode ser menor que o de baixo.
- **Interligação de perfil baixo**: barra de pinos **torneada** (pinos redondos) 2,54 mm, 2 fileiras, na face de cima do
  andar de baixo e barra torneada fêmea na face de baixo do andar de cima: **~6 mm entre as placas** (conferir a soma das
  duas peças compradas e usar espaçadores dessa medida). Desencaixa para manutenção. Só passam sinais de comando, sensores,
  rede CAN e alimentação da lógica (+5 V, +3,3 V, terra em vários pinos); nenhuma corrente de carga.
- **Entre as placas** só ficam a interligação e as pontas dos pinos de furo passante (≤ ~2 mm de cada lado: cortar rente
  depois de soldar). Por isso as placas podem ficar tão próximas.
- **Fixação flutuante (uma coluna por furo), com ilhós de silicone** de controladora de drone ("M3 silicone damping
  grommet"; os anúncios vêm em várias alturas). As placas não encostam em metal: ficam presas só pelo silicone, que filtra
  a vibração do motor. A caixa pode então ser parafusada firme em qualquer lugar da moto. Os furos têm **4,2 mm** para o
  pescoço da ilhós. De baixo para cima, numa coluna só:
  1. parafuso M3 longo, de baixo para cima, atravessando o fundo da caixa (porca ou trava-rosca por dentro);
  2. espaçador rígido M3 de ~8 mm (latão ou náilon), completando os ~15 mm até o andar de baixo;
  3. **ilhós M3 × 10** no andar de baixo, com o corpo para baixo;
  4. tubo ou espaçador liso de ~4 mm, entre as cabeças das duas ilhós (mantém os 6 mm entre as placas);
  5. **ilhós M3 × 4,5** no andar de cima, com o corpo para cima;
  6. porca M3 autotravante, **sem apertar demais**: na mão e mais um quarto de volta. Apertada, a ilhós achata e a placa
     volta a encostar no metal.

  As duas placas flutuam no mesmo parafuso, então se movem juntas e a interligação acompanha. Os furos ficam em vagas
  reservadas na disposição, onde se faz força nos plugues: no meio de cada coluna de conectores, no meio da fileira de
  baixo, depois de um conector sozinho e junto da interligação. A vaga vira furo das duas placas quando o andar de cima
  também está livre ali; senão é furo só do andar de baixo (mesma coluna, terminando na ilhós de baixo). Nenhum furo cai
  sobre uma peça (o gerador confere pelo contorno de cada uma). Os recortes dos conectores na parede da caixa precisam
  de ~2 mm de folga em volta, para o plugue não bater quando a placa balança. Medir as ilhós compradas e ajustar o
  espaçador e o tubo.
- **Caixa**: alumínio fundido **1590BB2** (cópias baratas no AliExpress; ~120 × 94 mm por fora, 33,5 mm de altura
  interna). Paredes planas, fáceis de furar para os conectores. O andar de baixo da frente (96 × 78) tem os **cantos
  chanfrados em 3 mm**, para não bater nos pinos de rosca da tampa (`chanfro` em `kicad/gerar_frente.py`). Atenção: a
  pilha ainda pede ~36 mm por dentro; a barra de gravação (~8,5 mm) pode virar uma de ângulo reto na borda para baixar.
- **Alturas** (desenho em `kicad/renders/montagem.svg` e `kicad/frente/renders/montagem.svg`): fundo → 15 mm (peças e
  conectores da face de baixo, até ~13 mm, e 2 mm de folga) → andar de baixo 1,6 → 6 → andar de cima 1,6 → ~12 mm
  (barra de gravação ~8,5 e folga) → tampa: **altura interna da caixa ~36 mm**. As alturas do Mini-Fit Jr. ainda precisam ser conferidas no desenho do fabricante (não há modelo 3D deles na biblioteca).
- **Cabo da bateria (J3)**: dois fios de 2,5 mm² soldados direto na placa, entrando pela face de baixo; **a ancoragem fica no
  prensa-cabo da caixa**, não na placa.
- **Antena externa**: a caixa de alumínio bloqueia o Bluetooth, então o módulo é o **ESP32-S3-WROOM-1U** (mesma pinagem
  do WROOM-1, sem antena na placa), na borda do andar de cima. Um cabinho U.FL → SMA leva o sinal a um conector SMA
  na parede da caixa, com uma antena pequena de 2,4 GHz do lado de fora.

Qual andar recebe cada bloco está em `ANDAR_DE_CIMA` (`kicad/gerar_pcb.py`); os conectores do chicote ficam todos embaixo
(`CONECTORES_EM_CIMA = False`). A pinagem da interligação sai sozinha das redes que têm peças
nos dois andares (J90/J91 na traseira, J290/J291 na frente, desenhados na folha de cada caixa).

**O repositório guarda só as fontes.** Esquemas, placas, imagens, listas de fabricação, documento de montagem e resultados da simulação são gerados pelos comandos acima (a primeira execução baixa os footprints e modelos 3D da biblioteca oficial do KiCad 9.0.9 e o Freerouting) e ficam fora do git.


No KiCad, os conectores Jn da PCB correspondem aos Pn na folha do chicote. J3 representa a entrada da bateria soldada na placa. Os componentes do chicote são marcados como "fora da placa".


Pendências do projeto aparecem em vermelho nas folhas do KiCad (no chicote, dentro de cada bloco; na PCB, num quadro próprio).

Bluetooth (diagnóstico de falhas, parâmetros, horímetro e manutenção): especificação em [BLUETOOTH.md](BLUETOOTH.md).

Compras (tudo o que falta comprar, para um pedido único): [COMPRAS.md](COMPRAS.md). Firmware: **Rust** (esp-idf-hal), ainda não começado.

Requisitos: Docker (o resto vem na imagem de ferramentas).

### Antes de pedir na JLCPCB

- **Rotação das peças:** `cpl-jlcpcb.csv` já sai com as correções de `CORRECOES_JLC` (`kicad/gerar_fabricacao.py`), mas quem decide é a prévia de montagem do site. Conferir o pino 1 das peças polarizadas, principalmente no andar de baixo (peças na face de baixo; regra em `rotacao_baixo`), e corrigir a tabela.
- **Face de baixo na montagem econômica:** confirmar no orçamento do site que a opção existe (senão os andares de baixo vão para a montagem padrão, bem mais cara).
- **Peças sem código ou sem estoque:** `kicad/fabricacao/orcamento.md` lista os avisos. Escolher à mão e gravar em `kicad/pecas_lcsc.json` com `"fixo": true`.
- **Orçamento:** `orcamento.md` é estimativa (sem frete e impostos). Comparar com o site e corrigir os valores em `kicad/orcamento.py`.
