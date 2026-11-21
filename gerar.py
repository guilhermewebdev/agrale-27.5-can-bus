#!/usr/bin/env python3
"""Regenera tudo a partir das fontes:
  1. KiCad (kicad/agrale.kicad_sch + folhas Chicote e Caixa de dispositivos) e verificação elétrica (ERC)
  2. Placa (kicad/agrale.kicad_pcb): footprints, disposição por blocos e trilhas (Freerouting via Docker)
  3. Lista de peças e posicionamento para a JLCPCB (kicad/fabricacao/)
  4. Documento de montagem do chicote (chicote-montagem/, WireViz)
"""
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(RAIZ, "kicad"), os.path.join(RAIZ, "chicote-montagem")]
import gerar_kicad  # noqa: E402
import gerar_montagem  # noqa: E402
import gerar_pcb  # noqa: E402
import gerar_fabricacao  # noqa: E402

gerar_kicad.gerar()
r = subprocess.run(["kicad-cli", "sch", "erc", "--severity-error", "--exit-code-violations", "-o", "/tmp/agrale-erc.rpt",
                    os.path.join(RAIZ, "kicad", "agrale.kicad_sch")], capture_output=True, text=True)
print("ERC:", "sem erros" if r.returncode == 0 else "HÁ ERROS — ver /tmp/agrale-erc.rpt")
import verificar  # noqa: E402
verificar.verificar()
try:  # placa com trilhas (Freerouting via Docker; reaproveita a rota se a disposição não mudou)
    import rotear_pcb  # noqa: E402
    rotear_pcb.rotear()
except Exception as e:  # sem Docker: placa só com a disposição
    print("Trilhas: não roteadas —", e)
    gerar_pcb.gerar()
gerar_fabricacao.gerar()
gerar_montagem.gerar()
