# Agrale — projeto elétrico

> **Versão atual (branch `controladora-generica`):** as duas caixas (traseira e frente) usam a **mesma controladora
> genérica**: o que cada fio faz é configuração do firmware ([CONTROLADORA.md](CONTROLADORA.md)). As duas conversam pela
> rede CAN. A versão com uma placa específica para cada caixa está na branch `main`; a de uma caixa só, na tag `v1`.

Tudo é gerado a partir das fontes com um comando:

```
./ferramentas.sh python3 gerar.py
```

`ferramentas.sh` roda o comando numa imagem Docker do projeto (`.docker/ferramentas.Dockerfile`: KiCad 9, WireViz, Graphviz, rsvg),
então nada precisa estar instalado no ambiente além do Docker. O `gerar.py` confere a netlist do KiCad contra as fontes e
roteia as placas com o Freerouting (num contêiner Java).

Imagens da controladora (topo, baixo, 3D e trilhas de cada andar em `kicad/controladora/renders/{baixo,cima}`, e o desenho
da montagem dos dois andares): `./kicad/renderizar.sh`, depois do `gerar.py`.

| Etapa | Fonte (editar aqui) | Saída |
|---|---|---|
| Dados do chicote: conectores, pinos, redes e cores dos fios | `dados/chicote.json` | usado pelas etapas 1 e 3 |
| **1. Chicote (KiCad)**: o chicote completo da moto, com as duas controladoras como conectores (J1–J4 traseira, J5–J8 frente), ERC e conferência contra os dados | `kicad/gerar_kicad.py` + `kicad/chicote_desenho.py` | `kicad/agrale.kicad_sch` (folha `chicote.kicad_sch`) |
| **2. Controladora genérica (KiCad)**: esquema, ERC, conferência da netlist, as duas placas em dois andares (4 camadas) com trilhas, DRC | `kicad/gerar_controladora.py` (usa `gerar_pcb.py` e `rotear_pcb.py`) | `kicad/controladora/` (`controladora.kicad_sch`, `controladora-baixo.kicad_pcb`, `controladora-cima.kicad_pcb`) |
| **2b. Fabricação da controladora**: Gerbers, furação, BOM e posicionamento SMT de cada andar | `kicad/gerar_fabricacao.py` | `gerbers-e-furacao.zip`, `bom-jlcpcb.csv` e `cpl-jlcpcb.csv` em `kicad/controladora/fabricacao/{baixo,cima}` |
| **2c. Painel para orçamento**: os dois andares num arquivo só (canal fresado, abas com picote, moldura com furos de ferramenta); um painel = uma controladora completa, então 2 painéis = as duas caixas | `kicad/gerar_painel.py` | `kicad/controladora/painel/` (`painel.kicad_pcb`, `gerbers-e-furacao.zip`, imagens) |
| **3. Montagem do chicote (WireViz)**: fios com cor e bitola, uma emenda por região ligada por tronco à região da caixa, conectores sugeridos e lista de materiais | `chicote-montagem/gerar_montagem.py` + `dados/chicote.json` | `chicote-montagem/chicote.html`, `.svg`, `.bom.tsv` e `rabichos.tsv` |

Os arquivos gerados: não edite à mão, edite as fontes e rode `gerar.py`.

## Dois andares

A controladora é feita de duas placas empilhadas do mesmo tamanho, **100 × 87 mm** (a caixa na moto precisa ser menor
que 100 × 100 mm), em **4 camadas** (plano de terra interno: leituras analógicas mais limpas, ruído e calor; o custo extra
na JLCPCB é pequeno porque são só 2 projetos para as duas caixas). A placa nua precisa de fábrica; a montagem (peças SMD
numa face só de cada placa) pode ser feita em casa.

- **Andar de baixo**: os 4 conectores (alimentação, CAN, potência, sinais), entrada da bateria com proteção, as 4 chaves
  BTS7008-2EPA (8 saídas), medição de corrente, rede CAN e os supressores de surto dos 10 fios. As peças ficam **na face
  de baixo**, viradas para o fundo da caixa; os conectores pendem da borda com a boca para fora.
- **Andar de cima**: ESP32-S3 com a antena na borda, USB-C vertical (só para gravar; acessível com a tampa aberta),
  fonte de 5 V, cão de guarda, PCA9685 e 2 × TCA9555, e os circuitos dos 10 fios de sinal. As peças ficam **na face de
  cima**.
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
- **Alturas** (desenho em `kicad/controladora/renders/montagem.svg`): fundo → 15 mm (peças e
  conectores da face de baixo, até ~13 mm, e 2 mm de folga) → andar de baixo 1,6 → 6 → andar de cima 1,6 → ~12 mm
  (USB-C vertical ~10 e folga) → tampa: **altura interna da caixa ~36 mm**. As alturas do Mini-Fit Jr. e do USB-C
  vertical ainda precisam ser conferidas no desenho do fabricante (não há modelo 3D deles na biblioteca).
- **Cabos**: todos chegam por plugues Mini-Fit (alimentação 2×3 com dois pinos de +12 V e dois de terra); **a ancoragem
  fica no prensa-cabo da caixa**, não na placa. A antena da ESP32 fica na borda do andar de cima, com o andar de baixo sem cobre
  embaixo dela.

Qual andar recebe cada bloco está em `ANDAR_CIMA` (`kicad/gerar_controladora.py`); os conectores ficam todos embaixo. A pinagem da interligação (J90/J91) sai sozinha das redes
que têm peças nos dois andares e é desenhada na folha da controladora.

**O repositório guarda só as fontes.** Esquemas, placas, imagens, listas de fabricação e documento de montagem são gerados pelos comandos acima (a primeira execução baixa os footprints e modelos 3D da biblioteca oficial do KiCad 9.0.9 e o Freerouting) e ficam fora do git.


Na folha do chicote, P1–P4 são os plugues que encaixam nos conectores J1–J4 da controladora traseira e P5–P8 nos J5–J8
da controladora da frente; o que vai em cada pino é decidido pelo firmware de cada caixa (tabela do chicote adaptador em
[CONTROLADORA.md](CONTROLADORA.md)). Os componentes do chicote são marcados como "fora da placa".

Pendências do projeto aparecem em vermelho nas folhas do KiCad (no chicote, dentro de cada bloco).

Bluetooth (diagnóstico de falhas, parâmetros, horímetro e manutenção): especificação em [BLUETOOTH.md](BLUETOOTH.md).

Compras (tudo o que falta comprar, para um pedido único): [COMPRAS.md](COMPRAS.md). Firmware: **Rust** (esp-idf-hal), ainda não começado.

Requisitos: Docker (o resto vem na imagem de ferramentas).
