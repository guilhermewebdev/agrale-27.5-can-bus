"""Roteia as trilhas da placa com o Freerouting (num contêiner Java, via Docker) e grava em agrale.kicad_pcb.

1. define classes de circuito (largura das trilhas): sinais 0,3 mm; potência 1,0 mm; alimentação principal 1,5 mm
2. exporta a placa em Specctra DSN, roda o Freerouting sem interface e importa o resultado (SES)
O resultado fica guardado em kicad/.rota/<impressão digital do DSN>.ses: se a disposição não mudou, reaproveita.
"""
import hashlib
import json
import os
import shutil
import subprocess
import urllib.request

import pcbnew

AQUI = os.path.dirname(os.path.abspath(__file__))
PLACA = os.path.join(AQUI, "agrale.kicad_pcb")
ROTA = os.path.join(AQUI, ".rota")
IMAGEM = "eclipse-temurin:25-jre"

PRINCIPAL = ["BAT+", "IGN"]
POTENCIA = ["ACC", "FAROL_COM", "FAROL", "POSICAO", "SETA", "FAN_F", "COOLER", "BUCK_IN", "+12F"]
PREFIXO = "/Caixa de dispositivos (PCB)/"   # redes locais da folha da PCB


def classes(board):
    ns = board.GetDesignSettings().m_NetSettings
    board.GetDesignSettings().m_CopperEdgeClearance = pcbnew.FromMM(0.5)   # cobre a ≥ 0,5 mm da borda
    padrao = ns.GetDefaultNetclass()
    padrao.SetTrackWidth(pcbnew.FromMM(0.3)); padrao.SetClearance(pcbnew.FromMM(0.2))
    padrao.SetViaDiameter(pcbnew.FromMM(0.6)); padrao.SetViaDrill(pcbnew.FromMM(0.3))
    for nome, larg, (via, furo), redes in (("Principal", 1.5, (1.0, 0.5), PRINCIPAL), ("Potencia", 1.0, (1.0, 0.5), POTENCIA),
                                           ("Terra", 0.5, (0.6, 0.3), ["GND"])):
        nc = pcbnew.NETCLASS(nome)
        nc.SetTrackWidth(pcbnew.FromMM(larg)); nc.SetClearance(pcbnew.FromMM(0.2 if nome == "Terra" else 0.3))
        nc.SetViaDiameter(pcbnew.FromMM(via)); nc.SetViaDrill(pcbnew.FromMM(furo))
        ns.SetNetclass(nome, nc)
        for r in redes:
            for n in (r, PREFIXO + r):
                ns.SetNetclassPatternAssignment(n, nome)
    ns.RecomputeEffectiveNetclasses()
    board.SynchronizeNetsAndNetClasses(True)


def freerouting():
    jar = os.path.join(ROTA, "freerouting.jar")
    if not os.path.exists(jar):
        rel = json.load(urllib.request.urlopen("https://api.github.com/repos/freerouting/freerouting/releases/latest"))
        url = next(a["browser_download_url"] for a in rel["assets"] if a["name"].endswith(".jar"))
        urllib.request.urlretrieve(url, jar)
    return jar


def rotear(passes=100):
    os.makedirs(ROTA, exist_ok=True)
    import gerar_pcb
    gerar_pcb.gerar()                      # parte sempre da disposição limpa (sem trilhas)
    board = pcbnew.LoadBoard(PLACA)
    classes(board)
    # o GND é roteado por trilhas (não depende do plano, que as trilhas do lado de baixo podem dividir em ilhas);
    # o plano volta depois da importação, como reforço
    gnd = next(z.GetNet() for z in board.Zones())
    for z in list(board.Zones()):
        board.Remove(z)
    dsn = os.path.join(ROTA, "agrale.dsn")
    assert pcbnew.ExportSpecctraDSN(board, dsn), "falha ao exportar DSN"
    chave = hashlib.sha256(open(dsn, "rb").read()).hexdigest()[:16]
    ses = os.path.join(ROTA, chave + ".ses")
    if not os.path.exists(ses):
        freerouting()
        cmd = ["docker", "run", "--rm", "-v", f"{ROTA}:/w", "-w", "/w", IMAGEM, "java", "-jar", "freerouting.jar",
               "-de", "agrale.dsn", "-do", "saida.ses", "-mp", str(passes), "--gui.enabled=false"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        open(os.path.join(ROTA, "freerouting.log"), "w").write(r.stdout + r.stderr)
        saida = os.path.join(ROTA, "saida.ses")
        assert r.returncode == 0 and os.path.exists(saida), f"Freerouting falhou (ver {ROTA}/freerouting.log)"
        shutil.move(saida, ses)
    assert pcbnew.ImportSpecctraSES(board, ses), "falha ao importar SES"
    gerar_pcb.plano_gnd(board, gnd)
    board.Save(PLACA)
    gerar_pcb.preencher(PLACA)
    trilhas = [t for t in board.GetTracks()]
    vias = sum(1 for t in trilhas if t.GetClass() == "PCB_VIA")
    log = open(os.path.join(ROTA, "freerouting.log")).read() if os.path.exists(os.path.join(ROTA, "freerouting.log")) else ""
    import re
    m = re.findall(r"\((\d+) unrouted and (\d+) violations\)", log)
    print(f"Trilhas: {len(trilhas) - vias} segmentos, {vias} vias" + (f"; sem rota: {m[-1][0]}, violações: {m[-1][1]}" if m else ""))


if __name__ == "__main__":
    rotear()
