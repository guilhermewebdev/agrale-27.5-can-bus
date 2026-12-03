#!/usr/bin/env python3
"""Regenera tudo a partir das fontes:
  1. Chicote: projeto KiCad kicad/agrale (folha Chicote) com verificação elétrica (ERC) e conferência das ligações
     contra dados/chicote.json
  2. Controladora genérica (a mesma placa nas duas caixas, CONTROLADORA.md): projeto kicad/controladora com esquema,
     ERC, as duas placas em dois andares (4 camadas) com trilhas, DRC e arquivos de fabricação
  3. Documento de montagem do chicote (chicote-montagem/, WireViz)
  4. Painel de fabricação: os dois andares da controladora num arquivo só, para orçar (kicad/controladora/painel/)
"""
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(RAIZ, "kicad"), os.path.join(RAIZ, "chicote-montagem")]
import gerar_kicad  # noqa: E402
import gerar_montagem  # noqa: E402

gerar_kicad.gerar()
r = subprocess.run(["kicad-cli", "sch", "erc", "--severity-error", "--exit-code-violations", "-o", "/tmp/agrale-erc.rpt",
                    os.path.join(RAIZ, "kicad", "agrale.kicad_sch")], capture_output=True, text=True)
if r.returncode:
    raise SystemExit("ERC do chicote falhou: confira /tmp/agrale-erc.rpt")
print("ERC do chicote: sem erros")
import verificar  # noqa: E402
if not verificar.verificar():
    raise SystemExit("A netlist do chicote diverge de dados/chicote.json.")
gerar_montagem.gerar()
import gerar_controladora  # noqa: E402
gerar_controladora.gerar()
import gerar_painel  # noqa: E402
gerar_painel.gerar()
