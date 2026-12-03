import sys, subprocess, os
import gerar_kicad, gerar_frente, gerar_pcb
gerar_kicad.gerar()
r = subprocess.run(["kicad-cli","sch","erc","--severity-error","--exit-code-violations","-o","/tmp/erc.rpt","agrale.kicad_sch"],capture_output=True,text=True)
print("ERC", r.returncode); 
if r.returncode: print(open("/tmp/erc.rpt").read()[:3000])
import verificar; print("verif", verificar.verificar())
for P in (gerar_pcb.TRASEIRA, gerar_frente.placa()):
    gerar_pcb.gerar(P, 1.2)
