#!/usr/bin/env python3
"""Regenera tudo a partir das fontes (versão com rede CAN: duas caixas, ver REDE-CAN.md):
  1. KiCad: projeto kicad/agrale (folhas Chicote e Caixa traseira) e projeto kicad/frente (Caixa da frente),
     com verificação elétrica (ERC) e conferência das ligações contra as fontes
  2. Placas (agrale.kicad_pcb e frente/frente.kicad_pcb): footprints, disposição por blocos e trilhas (Freerouting via Docker)
  3. Lista de peças e posicionamento para a JLCPCB (fabricacao/ de cada placa)
  4. Documento de montagem do chicote (chicote-montagem/, WireViz)
"""
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(RAIZ, "kicad"), os.path.join(RAIZ, "chicote-montagem")]
import gerar_kicad  # noqa: E402
import gerar_frente  # noqa: E402
import gerar_montagem  # noqa: E402
import gerar_pcb  # noqa: E402
import gerar_fabricacao  # noqa: E402

gerar_kicad.gerar()
gerar_frente.gerar()
for nome, sch in (("caixa traseira", os.path.join(RAIZ, "kicad", "agrale.kicad_sch")),
                  ("caixa da frente", os.path.join(gerar_frente.PASTA, "frente.kicad_sch"))):
    rpt = f"/tmp/agrale-erc-{os.path.basename(sch)}.rpt"
    r = subprocess.run(["kicad-cli", "sch", "erc", "--severity-error", "--exit-code-violations", "-o", rpt, sch],
                       capture_output=True, text=True)
    print(f"ERC ({nome}):", "sem erros" if r.returncode == 0 else f"HÁ ERROS — ver {rpt}")
import verificar  # noqa: E402
verificar.verificar()
for placa in (gerar_pcb.TRASEIRA, gerar_frente.placa()):
    try:  # placa com trilhas (Freerouting via Docker; reaproveita a rota se a disposição não mudou)
        import rotear_pcb  # noqa: E402
        rotear_pcb.rotear(placa)
    except Exception as e:  # sem Docker: placa só com a disposição
        print(f"Trilhas ({placa.titulo}): não roteadas —", e)
        gerar_pcb.gerar(placa)
    gerar_fabricacao.gerar(placa)
gerar_montagem.gerar()
