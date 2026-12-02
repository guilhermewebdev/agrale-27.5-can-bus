#!/usr/bin/env python3
"""Regenera tudo a partir das fontes (versão com rede CAN: duas caixas, ver REDE-CAN.md):
  1. KiCad: projeto kicad/agrale (folhas Chicote, Caixa traseira e Caixa da frente),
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
r = subprocess.run(["kicad-cli", "sch", "erc", "--severity-error", "--exit-code-violations", "-o", "/tmp/agrale-erc.rpt",
                    os.path.join(RAIZ, "kicad", "agrale.kicad_sch")], capture_output=True, text=True)
print("ERC:", "sem erros" if r.returncode == 0 else "HÁ ERROS — ver /tmp/agrale-erc.rpt")
import verificar  # noqa: E402
verificar.verificar()
import rotear_pcb  # noqa: E402


def processar_placa(placa):
    """Disposição, trilhas, fabricação e DRC de uma placa; devolve o texto que seria impresso."""
    import contextlib
    import io
    saida = io.StringIO()
    with contextlib.redirect_stdout(saida):
        try:  # placa com trilhas (Freerouting via Docker; reaproveita a rota se a disposição não mudou)
            rotear_pcb.rotear(placa)
        except Exception as e:  # sem Docker: placa só com a disposição
            print(f"Trilhas ({placa.titulo}): não roteadas —", e)
            gerar_pcb.gerar(placa)
        gerar_fabricacao.gerar(placa)
        print(f"DRC ({placa.titulo}):", rotear_pcb.drc(placa))
    return saida.getvalue()


# as duas placas são independentes: roteadas ao mesmo tempo, um processo para cada (o Freerouting roteia numa linha só)
placas = (gerar_pcb.TRASEIRA, gerar_frente.placa())
try:
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=len(placas), mp_context=multiprocessing.get_context("fork")) as ex:
        textos = list(ex.map(processar_placa, placas))
except Exception as e:  # sem processos paralelos: uma de cada vez
    print("(placas uma de cada vez:", e, ")")
    textos = [processar_placa(p) for p in placas]
for t in textos:
    print(t, end="")
gerar_montagem.gerar()
