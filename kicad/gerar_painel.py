"""Painel de fabricação: as placas já roteadas (dois andares da traseira e a da frente) num arquivo só, para pedir à fábrica
como um projeto único (a taxa de preparação de protótipo é cobrada por projeto). Não altera as placas: só lê os
arquivos gerados por gerar.py e grava kicad/painel/.

  ./ferramentas.sh python3 kicad/gerar_painel.py

Cada placa fica cercada por um canal fresado de 2 mm, presa à moldura (ou à vizinha) por abas de 3 mm com picotes
(furos de 0,5 mm) para destacar com a mão; a moldura tem 5 mm e quatro furos de ferramenta nos cantos.
Saída: painel.kicad_pcb, gerbers-e-furacao.zip (para o orçamento) e imagens de cima e de baixo.
"""
import itertools
import os
import subprocess
import sys

import pcbnew

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
SAIDA = os.path.join(AQUI, "painel")
PLACAS = [("TB", "Traseira, baixo", os.path.join(AQUI, "agrale-baixo.kicad_pcb")),
          ("TC", "Traseira, cima", os.path.join(AQUI, "agrale-cima.kicad_pcb")),
          ("FB", "Frente, baixo", os.path.join(AQUI, "frente", "frente-baixo.kicad_pcb")),
          ("FC", "Frente, cima", os.path.join(AQUI, "frente", "frente-cima.kicad_pcb"))]
CANAL = 2.0          # largura do canal fresado em volta de cada placa
MOLDURA = 5.0        # largura da moldura
ABA = 3.0            # largura de cada aba
FURO_PICOTE, PASSO_PICOTE = 0.5, 0.75
mm = pcbnew.FromMM


def contorno(board):
    bb = board.GetBoardEdgesBoundingBox()
    return pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())


def retangulo(x0, y0, x1, y1):
    s = pcbnew.SHAPE_POLY_SET()
    s.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        s.Append(mm(x), mm(y))
    return s


def arranjo(med):
    """Fileiras de placas: testa todas as ordens e todos os cortes em fileiras (uma fileira só, 2 + 1, 1 + 1 + 1...) e
    fica com o painel de menor área. Antes eram sempre duas por fileira: com três placas sobrava o lugar de uma quarta
    (189 × 199 mm em vez de ~287 × 107)."""
    melhor = None
    n = len(med)
    for ordem in itertools.permutations(range(n)):
        for cortes in itertools.product((False, True), repeat=n - 1):
            filas, atual = [], [ordem[0]]
            for i, corta in zip(ordem[1:], cortes):
                if corta:
                    filas.append(atual); atual = []
                atual.append(i)
            filas.append(atual)
            pos, y, larg = {}, MOLDURA + CANAL, 0.0
            for fila in filas:
                x, alt = MOLDURA + CANAL, 0.0
                for i in fila:
                    w, h = med[i]
                    pos[i] = (x, y)
                    x += w + CANAL
                    alt = max(alt, h)
                larg = max(larg, x)
                y += alt + CANAL
            W, H = larg + MOLDURA, y + MOLDURA
            if melhor is None or W * H < melhor[0]:
                melhor = (W * H, W, H, pos)
    return melhor[1:]


def gerar():
    # só as placas que existem (a frente simples, desde 2026-12-04, é uma placa só: não tem frente-cima)
    fontes = [(tag, nome, pcbnew.LoadBoard(arq)) for tag, nome, arq in PLACAS if os.path.exists(arq)]
    caixas = [contorno(b) for _, _, b in fontes]
    med = [(c[2] - c[0], c[3] - c[1]) for c in caixas]
    W, H, pos = arranjo(med)
    painel = pcbnew.BOARD()
    painel.SetCopperLayerCount(max(b.GetCopperLayerCount() for _, _, b in fontes))
    painel.GetDesignSettings().m_CopperEdgeClearance = mm(0.5)
    redes = {}

    def rede(nome):
        if nome not in redes:
            redes[nome] = pcbnew.NETINFO_ITEM(painel, nome)
            painel.Add(redes[nome])
        return redes[nome]
    placas_pos = []
    for i, ((tag, nome, b), c) in enumerate(zip(fontes, caixas)):
        px, py = pos[i]
        d = pcbnew.VECTOR2I(mm(px - c[0]), mm(py - c[1]))
        placas_pos.append((px, py, px + med[i][0], py + med[i][1]))
        for fp in b.GetFootprints():
            n = fp.Duplicate().Cast()
            n.Move(d)
            painel.Add(n)
            for p_orig, p in zip(fp.Pads(), n.Pads()):
                if p_orig.GetNetCode() > 0:
                    p.SetNet(rede(f"{tag}/{p_orig.GetNetname()}"))
        for t in b.GetTracks():
            n = t.Duplicate().Cast()
            n.Move(d)
            painel.Add(n)
            n.SetNet(rede(f"{tag}/{t.GetNetname()}"))
        for z in b.Zones():
            n = z.Duplicate().Cast()
            n.Move(d)
            painel.Add(n)
            if z.GetNetCode() > 0:
                n.SetNet(rede(f"{tag}/{z.GetNetname()}"))
        for g in b.GetDrawings():
            if g.GetLayer() == pcbnew.Edge_Cuts:
                continue
            n = g.Duplicate().Cast()
            n.Move(d)
            painel.Add(n)
        # nome da placa na moldura/canal (serigrafia), para identificar depois de destacar
        t = pcbnew.PCB_TEXT(painel)
        t.SetText(nome)
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(1.2), mm(1.2)))
        t.SetTextThickness(mm(0.18))
        primeira_fila = py < MOLDURA + CANAL + 1         # nome na moldura de cima (1ª fileira) ou de baixo (2ª)
        t.SetPosition(pcbnew.VECTOR2I(mm(px + med[i][0] / 2), mm(MOLDURA / 2 if primeira_fila else H - MOLDURA / 2)))
        painel.Add(t)
    # canais: anel de CANAL mm em volta de cada placa, menos as abas
    canais = pcbnew.SHAPE_POLY_SET()
    placas_poly = pcbnew.SHAPE_POLY_SET()
    abas = pcbnew.SHAPE_POLY_SET()
    picotes = []
    for x0, y0, x1, y1 in placas_pos:
        canais.BooleanAdd(retangulo(x0 - CANAL, y0 - CANAL, x1 + CANAL, y1 + CANAL))
        placas_poly.BooleanAdd(retangulo(x0, y0, x1, y1))
        for lado in ("cima", "baixo", "esq", "dir"):
            comp = (x1 - x0) if lado in ("cima", "baixo") else (y1 - y0)
            fr = (0.25, 0.75) if comp >= 30 else (0.5,)
            for f in fr:
                if lado in ("cima", "baixo"):
                    cx = x0 + f * (x1 - x0)
                    ye = y0 if lado == "cima" else y1
                    yo = ye - CANAL if lado == "cima" else ye + CANAL
                    abas.BooleanAdd(retangulo(cx - ABA / 2, min(ye, yo), cx + ABA / 2, max(ye, yo)))
                    picotes += [(cx - ABA / 2 + 0.4 + k * PASSO_PICOTE, ye) for k in range(int((ABA - 0.8) / PASSO_PICOTE) + 1)]
                else:
                    cy = y0 + f * (y1 - y0)
                    xe = x0 if lado == "esq" else x1
                    xo = xe - CANAL if lado == "esq" else xe + CANAL
                    abas.BooleanAdd(retangulo(min(xe, xo), cy - ABA / 2, max(xe, xo), cy + ABA / 2))
                    picotes += [(xe, cy - ABA / 2 + 0.4 + k * PASSO_PICOTE) for k in range(int((ABA - 0.8) / PASSO_PICOTE) + 1)]
    canais.BooleanSubtract(placas_poly)
    canais.BooleanSubtract(abas)
    # Edge.Cuts: moldura de fora e o contorno de cada pedaço de canal
    def poligono(cadeia):
        s = pcbnew.PCB_SHAPE(painel)
        s.SetShape(pcbnew.SHAPE_T_POLY)
        s.SetFilled(False)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        s.SetPolyShape(pcbnew.SHAPE_POLY_SET(cadeia))
        painel.Add(s)
    moldura = retangulo(0, 0, W, H)            # guardado numa variável: o contorno é uma referência para dentro dele
    poligono(moldura.Outline(0))
    for k in range(canais.OutlineCount()):
        poligono(canais.Outline(k))
        for h in range(canais.HoleCount(k)):
            poligono(canais.Hole(k, h))
    # picotes e furos de ferramenta (furos sem cobre)
    fp = pcbnew.FOOTPRINT(painel)
    fp.SetReference("PICOTES")
    fp.Reference().SetVisible(False)
    fp.SetValue("")
    for x, y in picotes + [(2.5, 2.5), (W - 2.5, 2.5), (2.5, H - 2.5), (W - 2.5, H - 2.5)]:
        p = pcbnew.PAD(fp)
        p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
        p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        d = FURO_PICOTE if (x, y) in picotes else 2.2
        p.SetSize(pcbnew.VECTOR2I(mm(d), mm(d)))
        p.SetDrillSize(pcbnew.VECTOR2I(mm(d), mm(d)))
        p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
        p.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        fp.Add(p)
    fp.SetExcludedFromBOM(True)
    fp.SetExcludedFromPosFiles(True)
    painel.Add(fp)
    os.makedirs(SAIDA, exist_ok=True)
    arq = os.path.join(SAIDA, "painel.kicad_pcb")
    painel.Save(arq)
    import gerar_pcb
    gerar_pcb.preencher(arq)
    import gerar_fabricacao
    gerar_fabricacao.exportar_placa(arq, SAIDA)
    for lado, nome in (("top", "painel-cima.png"), ("bottom", "painel-baixo.png")):
        subprocess.run(["kicad-cli", "pcb", "render", "--quality", "basic", "-w", "2400", "--height", "1800", "--side", lado,
                        "-o", os.path.join(SAIDA, nome), arq], capture_output=True)
    import json
    import correntes
    json.dump({"largura_mm": round(W, 1), "altura_mm": round(H, 1), "placas": len(fontes), "picotes": len(picotes),
               "camadas": painel.GetCopperLayerCount(),
               "cobre_oz": max(correntes.oz_de("frente" in nome.lower(), "cima" in nome.lower()) for _, nome, _ in fontes)},
              open(os.path.join(SAIDA, "medidas.json"), "w"))
    print(f"Painel: {W:.0f} × {H:.0f} mm com {len(fontes)} placas, {len(picotes)} furos de picote; "
          f"{os.path.join(SAIDA, 'gerbers-e-furacao.zip')}")


if __name__ == "__main__":
    gerar()
