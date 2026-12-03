"""Roteia as trilhas da placa com o Freerouting (num contêiner Java, via Docker) e grava na placa (agrale.kicad_pcb ou frente/frente.kicad_pcb).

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
ROTA = os.path.join(AQUI, ".rota")
IMAGEM = "eclipse-temurin:25-jre"



def classes(board, P):
    ns = board.GetDesignSettings().m_NetSettings
    board.GetDesignSettings().m_CopperEdgeClearance = pcbnew.FromMM(0.5)   # cobre a ≥ 0,5 mm da borda
    padrao = ns.GetDefaultNetclass()
    padrao.SetTrackWidth(pcbnew.FromMM(0.3)); padrao.SetClearance(pcbnew.FromMM(0.2))
    padrao.SetViaDiameter(pcbnew.FromMM(0.6)); padrao.SetViaDrill(pcbnew.FromMM(0.3))
    for nome, larg, (via, furo), redes in (("Principal", 1.5, (1.0, 0.5), P.principal), ("Potencia", 1.0, (1.0, 0.5), P.potencia),
                                           ("Terra", 0.5, (0.6, 0.3), ["GND"])):
        nc = pcbnew.NETCLASS(nome)
        nc.SetTrackWidth(pcbnew.FromMM(larg)); nc.SetClearance(pcbnew.FromMM(0.2 if nome == "Terra" else 0.3))
        nc.SetViaDiameter(pcbnew.FromMM(via)); nc.SetViaDrill(pcbnew.FromMM(furo))
        ns.SetNetclass(nome, nc)
        for r in redes:
            for n in (r, P.prefixo + r):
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


def rotear(P=None, passes=300, tentativas=(600, 1200), folgas=(1.2, 1.5, 1.8, 2.2, 1.35, 1.65, 2.0)):
    """Disposição dos dois andares + trilhas de cada um. Se alguma placa não fechar, refaz a disposição com um pouco mais
    de espaço entre as peças (folga) e tenta de novo; no fim fica a melhor (as rotas ficam no cache, então é rápido).
    Devolve (violações, ligações sem rota) somadas dos dois andares."""
    import contextlib
    import io
    import gerar_pcb
    P = P or gerar_pcb.TRASEIRA
    notas = []
    for folga in folgas:
        with contextlib.redirect_stdout(io.StringIO()):
            nota = _rotear_caixa(P, passes, tentativas, folga)
        notas.append((nota, len(notas), folga))
        if nota == (0, 0):
            break
    _, _, folga = min(notas)
    return _rotear_caixa(P, passes, tentativas, folga)


def _rotear_caixa(P, passes, tentativas, folga):
    import gerar_pcb
    from concurrent.futures import ThreadPoolExecutor
    gerar_pcb.gerar(P, folga)              # parte sempre da disposição limpa (sem trilhas), os dois andares juntos
    with ThreadPoolExecutor(2) as ex:      # um Freerouting para cada andar
        notas = list(ex.map(lambda A: _rotear_uma(A, passes, tentativas), P.andares()))
    return tuple(map(sum, zip(*notas)))


def _rotear_uma(P, passes, tentativas):
    """Trilhas de um andar (P é um gerar_pcb.Andar), sobre a disposição já gravada."""
    os.makedirs(ROTA, exist_ok=True)
    import gerar_pcb
    PLACA = P.pcb
    board = pcbnew.LoadBoard(PLACA)
    classes(board, P)
    # o GND é roteado por trilhas (não depende do plano, que as trilhas do lado de baixo podem dividir em ilhas);
    # o plano volta depois da importação, como reforço
    gnd = next(z.GetNet() for z in board.Zones() if not z.GetIsRuleArea())
    for z in list(board.Zones()):
        if not z.GetIsRuleArea():          # a área da antena (regra) fica
            board.Remove(z)
    # faixa proibida para trilhas e vias junto da borda (o Freerouting não usa a folga cobre–borda do KiCad)
    faixas = []
    bb = board.GetBoardEdgesBoundingBox()
    L, T, Rr, B = bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()
    f = pcbnew.FromMM(0.8)
    for x0, y0, x1, y1 in ((L, T, Rr, T + f), (L, B - f, Rr, B), (L, T, L + f, B), (Rr - f, T, Rr, B)):
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        z.SetLayerSet(pcbnew.LSET.AllCuMask(board.GetCopperLayerCount()))
        ol = z.Outline(); ol.NewOutline()
        for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ol.Append(px, py)
        board.Add(z); faixas.append(z)
    dsn = os.path.join(ROTA, P.nome + ".dsn")
    assert pcbnew.ExportSpecctraDSN(board, dsn), "falha ao exportar DSN"
    import re
    melhor = None
    for np in (passes, *tentativas):      # se sobrar ligação sem rota, tenta de novo com mais passadas
        chave = hashlib.sha256(open(dsn, "rb").read() + str(np).encode()).hexdigest()[:16]   # mesma disposição e passadas = mesma rota
        ses = os.path.join(ROTA, chave + ".ses")
        if not os.path.exists(ses):
            freerouting()
            cmd = ["docker", "run", "--rm", "-v", f"{ROTA}:/w", "-w", "/w", IMAGEM, "java", "-jar", "freerouting.jar",
                   "-de", P.nome + ".dsn", "-do", f"saida-{P.nome}.ses", "-mp", str(np), "--gui.enabled=false"]
            r = subprocess.run(cmd, capture_output=True, text=True)
            open(os.path.join(ROTA, chave + ".log"), "w").write(r.stdout + r.stderr)
            saida = os.path.join(ROTA, f"saida-{P.nome}.ses")
            assert r.returncode == 0 and os.path.exists(saida), f"Freerouting falhou (ver {ROTA}/{chave}.log)"
            shutil.move(saida, ses)
        arq = os.path.join(ROTA, chave + ".log")
        log = open(arq).read() if os.path.exists(arq) else ""
        fim = re.findall(r"\((\d+) unrouted and (\d+) violations?\)", log)
        nota = (int(fim[-1][1]), int(fim[-1][0])) if fim else (0, 0)     # violações pesam mais que ligação sem rota
        if melhor is None or nota < melhor[0]:
            melhor = (nota, chave, ses)
        if nota == (0, 0) or "has not improved by more than" in log:
            break
    _, chave, ses = melhor                  # fica a melhor tentativa, não a última
    assert pcbnew.ImportSpecctraSES(board, ses), "falha ao importar SES"
    remover_pontas_soltas(board)
    for z in faixas:
        board.Remove(z)
    gerar_pcb.plano_gnd(board, gnd)
    board.Save(PLACA)
    gerar_pcb.preencher(PLACA)
    trilhas = [t for t in board.GetTracks()]
    vias = sum(1 for t in trilhas if t.GetClass() == "PCB_VIA")
    arq = os.path.join(ROTA, chave + ".log")
    log = open(arq).read() if os.path.exists(arq) else ""
    import re
    m = re.findall(r"\((\d+) unrouted and (\d+) violations?\)", log)
    print(f"Trilhas ({P.titulo}): {len(trilhas) - vias} segmentos, {vias} vias" + (f"; sem rota: {m[-1][0]}, violações: {m[-1][1]}" if m else ""))
    return melhor[0]



def remover_pontas_soltas(board):
    """Apaga pedaços de trilha que o Freerouting às vezes deixa com uma ponta solta (sem pad, via ou outra trilha):
    não ligam nada e o DRC acusa como "track_dangling". Repete até não sobrar nenhum."""
    def chave(p):
        return (round(p.x / 10000), round(p.y / 10000))        # 10 µm (pontas quase coincidentes contam como ligadas)
    while True:
        pontos = {}
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA":
                pontos[chave(t.GetPosition())] = pontos.get(chave(t.GetPosition()), 0) + 2
            else:
                for p in (t.GetStart(), t.GetEnd()):
                    pontos[chave(p)] = pontos.get(chave(p), 0) + 1
        pads = [pd for fp in board.GetFootprints() for pd in fp.Pads()]
        soltas = []
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA":
                continue
            for p in (t.GetStart(), t.GetEnd()):
                if pontos[chave(p)] == 1 and not any(pd.HitTest(p) and pd.IsOnLayer(t.GetLayer()) for pd in pads) \
                        and not any(o is not t and o.GetLayer() == t.GetLayer() and o.HitTest(p) for o in board.GetTracks()
                                    if o.GetClass() != "PCB_VIA"):          # junção em T no meio de outra trilha
                    soltas.append(t); break
        # via inútil: as trilhas que chegam nela estão todas numa face só (ou nenhuma) e ela não está em pad nenhum
        faces = {}
        for t in board.GetTracks():
            if t.GetClass() != "PCB_VIA":
                for p in (t.GetStart(), t.GetEnd()):
                    faces.setdefault(chave(p), set()).add(t.GetLayer())
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA":
                if len(faces.get(chave(t.GetPosition()), set())) <= 1 and not any(pd.HitTest(t.GetPosition()) for pd in pads):
                    soltas.append(t)
        if not soltas:
            return
        for t in soltas:
            board.Remove(t)

def drc(P):
    """DRC de um andar (gerar_pcb.Andar) com conferência contra o esquema. O projeto tem uma folha por caixa e duas
    placas por caixa: numa cópia temporária, as peças da outra caixa e do outro andar ficam "fora da placa" e a placa
    vira a placa do projeto."""
    import re, tempfile
    import gerar_kicad as g
    tmp = tempfile.mkdtemp()
    caixa = P.caixa
    outra = "caixa-frente.kicad_sch" if caixa.nome == g.PROJETO else "caixa-traseira.kicad_sch"
    for f in os.listdir(AQUI):
        if f.endswith((".kicad_sch", ".kicad_pro", ".kicad_sym")) or f in ("sym-lib-table", "fp-lib-table"):
            t = open(os.path.join(AQUI, f), encoding="utf-8").read()
            if f == outra:
                t = t.replace("(on_board yes)", "(on_board no)")
            elif f == caixa.folha_arq:     # peças do outro andar ficam "fora da placa"
                t = re.sub(r'\(on_board yes\)(?=(?:(?!\(on_board ).)*?\(property "Reference" "([^"]+)")',
                           lambda m: m.group(0) if m.group(1) in P.refs else "(on_board no)", t, flags=re.S)
            open(os.path.join(tmp, f), "w", encoding="utf-8").write(t)
    shutil.copy(P.pcb, os.path.join(tmp, g.PROJETO + ".kicad_pcb"))
    os.symlink(os.path.join(AQUI, "Agrale.pretty"), os.path.join(tmp, "Agrale.pretty"))
    rpt = os.path.join(tmp, "drc.rpt")
    subprocess.run(["kicad-cli", "pcb", "drc", "--schematic-parity", "-o", rpt, os.path.join(tmp, g.PROJETO + ".kicad_pcb")],
                   check=True, capture_output=True)
    txt = open(rpt, encoding="utf-8").read()
    tipos = {}
    for t in re.findall(r"^\[(\w+)\]", txt, re.M):
        tipos[t] = tipos.get(t, 0) + 1
    desc = re.search(r"Found (\d+) unconnected", txt)
    par = re.search(r"Found (\d+) Footprint errors", txt)
    cosm = {"silk_overlap", "silk_over_copper", "silk_edge_clearance"}
    graves = {k: v for k, v in tipos.items() if k not in cosm}
    shutil.rmtree(tmp, ignore_errors=True)
    aprovado = not graves and bool(desc and desc.group(1) == "0" and par and par.group(1) == "0")
    return aprovado, (f"{'sem erros elétricos' if not graves else 'ERROS ' + str(graves)}; pads sem ligação: {desc.group(1) if desc else '?'}; "
            f"diferenças placa × esquema: {par.group(1) if par else '?'}; avisos de serigrafia: {sum(v for k, v in tipos.items() if k in cosm)}")


if __name__ == "__main__":
    rotear()
