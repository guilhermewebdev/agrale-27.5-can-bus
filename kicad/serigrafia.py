"""Acabamento da serigrafia de uma placa já roteada (não mexe em cobre nem em peças).

1. Molduras dos blocos: o trecho da linha que passa por cima de um furo (fixação, pino de conector) é cortado.
2. Referências das peças: a que cai sobre pad, via, furo, título de bloco ou outra referência muda para outro lado da
   peça (em cima, embaixo, à esquerda, à direita; se preciso com letra menor). Sem lugar livre, fica onde estava.

    ./ferramentas.sh python3 kicad/serigrafia.py kicad/agrale-baixo.kicad_pcb kicad/agrale-cima.kicad_pcb

O gerar.py chama arrumar() em cada andar antes do DRC (rotear_pcb.drc).
"""
import math
import sys

import pcbnew

FM, TM = pcbnew.FromMM, pcbnew.ToMM
FOLGA_FURO = FM(0.6)       # linha de serigrafia longe da borda do furo
FOLGA_TXT = FM(0.15)       # entre um texto e o que ele não pode cobrir
TAMANHOS = (1.0, 0.8)       # mm: tamanho da referência, do maior para o menor (mínimo da JLCPCB e do DRC: 0,8)


def _furos(board):
    """(centro, raio de exclusão) de cada furo passante grande (fixação e pinos de conector)."""
    out = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetAttribute() not in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
                continue
            d = max(p.GetDrillSize().x, p.GetDrillSize().y)
            if d < FM(1.5):
                continue
            tam = p.GetSize(pcbnew.F_Cu)
            out.append((p.GetPosition(), max(d, tam.x, tam.y) // 2 + FOLGA_FURO))
    return out


def _intervalos_cortados(a, b, furos):
    """Trechos [t0, t1] (0..1) do segmento a-b que passam sobre algum furo."""
    dx, dy = b.x - a.x, b.y - a.y
    L2 = dx * dx + dy * dy
    cortes = []
    if L2 == 0:
        return cortes
    for c, r in furos:
        fx, fy = a.x - c.x, a.y - c.y
        B = 2 * (fx * dx + fy * dy)
        C = fx * fx + fy * fy - r * r
        disc = B * B - 4 * L2 * C
        if disc <= 0:
            continue
        s = math.sqrt(disc)
        t0, t1 = (-B - s) / (2 * L2), (-B + s) / (2 * L2)
        if t1 > 0 and t0 < 1:
            cortes.append((max(0.0, t0), min(1.0, t1)))
    cortes.sort()
    juntos = []
    for t0, t1 in cortes:
        if juntos and t0 <= juntos[-1][1]:
            juntos[-1] = (juntos[-1][0], max(juntos[-1][1], t1))
        else:
            juntos.append((t0, t1))
    return juntos


def cortar_molduras(board, furos):
    """Retângulos de serigrafia que passam sobre furos viram segmentos, sem o trecho do furo. Devolve quantos cortou."""
    n = 0
    for d in list(board.GetDrawings()):
        if not isinstance(d, pcbnew.PCB_SHAPE) or d.GetShape() != pcbnew.SHAPE_T_RECT:
            continue
        if d.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            continue
        s, e = d.GetStart(), d.GetEnd()
        cantos = [pcbnew.VECTOR2I(s.x, s.y), pcbnew.VECTOR2I(e.x, s.y), pcbnew.VECTOR2I(e.x, e.y), pcbnew.VECTOR2I(s.x, e.y)]
        lados = list(zip(cantos, cantos[1:] + cantos[:1]))
        if not any(_intervalos_cortados(a, b, furos) for a, b in lados):
            continue
        for a, b in lados:
            livres, t = [], 0.0
            for t0, t1 in _intervalos_cortados(a, b, furos):
                livres.append((t, t0))
                t = t1
            livres.append((t, 1.0))
            for t0, t1 in livres:
                p0 = pcbnew.VECTOR2I(int(a.x + (b.x - a.x) * t0), int(a.y + (b.y - a.y) * t0))
                p1 = pcbnew.VECTOR2I(int(a.x + (b.x - a.x) * t1), int(a.y + (b.y - a.y) * t1))
                if (p1 - p0).EuclideanNorm() < FM(0.3):
                    continue
                seg = pcbnew.PCB_SHAPE(board)
                seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
                seg.SetStart(p0); seg.SetEnd(p1)
                seg.SetLayer(d.GetLayer()); seg.SetWidth(d.GetWidth())
                board.Add(seg)
        board.Remove(d)
        n += 1
    return n


def _caixa(c, folga=0):
    b = pcbnew.BOX2I(c.GetOrigin(), c.GetSize())
    if folga:
        b.Inflate(folga)
    return b


def arrumar_referencias(board, furos):
    """Muda de lugar as referências que cobrem pad, via, furo, título ou outra referência. Devolve quantas mudou."""
    lado_cu = {pcbnew.F_SilkS: pcbnew.F_Cu, pcbnew.B_SilkS: pcbnew.B_Cu}
    borda = board.GetBoardEdgesBoundingBox()
    borda.Inflate(-FM(0.5))
    obst = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
    for silk, cu in lado_cu.items():
        for fp in board.GetFootprints():
            for p in fp.Pads():
                if p.IsOnLayer(cu):
                    obst[silk].append(_caixa(p.GetBoundingBox(), FOLGA_TXT))
        for t in board.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T:
                obst[silk].append(_caixa(t.GetBoundingBox(), FOLGA_TXT))
        for c, r in furos:
            r = int(r)
            obst[silk].append(pcbnew.BOX2I(pcbnew.VECTOR2I(c.x - r, c.y - r), pcbnew.VECTOR2L(2 * r, 2 * r)))
        for d in board.GetDrawings():                       # títulos e linhas das molduras dos blocos
            if d.GetLayer() != silk:
                continue
            if isinstance(d, pcbnew.PCB_TEXT):
                obst[silk].append(_caixa(d.GetBoundingBox(), FOLGA_TXT))
            elif isinstance(d, pcbnew.PCB_SHAPE):
                s_, e_ = d.GetStart(), d.GetEnd()
                if d.GetShape() == pcbnew.SHAPE_T_RECT:
                    cantos = [(s_.x, s_.y), (e_.x, s_.y), (e_.x, e_.y), (s_.x, e_.y)]
                    lados = list(zip(cantos, cantos[1:] + cantos[:1]))
                elif d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
                    lados = [((s_.x, s_.y), (e_.x, e_.y))]
                else:
                    continue
                for (x0, y0), (x1, y1) in lados:
                    bx = pcbnew.BOX2I(pcbnew.VECTOR2I(min(x0, x1), min(y0, y1)), pcbnew.VECTOR2L(abs(x1 - x0), abs(y1 - y0)))
                    bx.Inflate(d.GetWidth() // 2 + FOLGA_TXT)
                    obst[silk].append(bx)
    contornos = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}   # desenho de serigrafia de cada peça: (dona, caixa)
    for fp in board.GetFootprints():
        for it in fp.GraphicalItems():
            if it.GetLayer() in contornos and isinstance(it, pcbnew.PCB_SHAPE):
                contornos[it.GetLayer()].append((fp.GetReference(), _caixa(it.GetBoundingBox(), FOLGA_TXT)))
    refs = []
    for fp in board.GetFootprints():
        r = fp.Reference()
        if r.IsVisible() and r.GetLayer() in obst and not fp.GetReference().startswith("J"):   # conectores ficam
            refs.append((fp, r))
    # as outras referências também são obstáculo: primeiro todas onde estão, depois cada uma que mudar
    caixas_ref = {fp.GetReference(): _caixa(r.GetBoundingBox(), FOLGA_TXT) for fp, r in refs}

    def livre(fp, r, estrito=True):
        cx = _caixa(r.GetBoundingBox())
        if not borda.Contains(cx):
            return False
        if any(cx.Intersects(o) for o in obst[r.GetLayer()]):
            return False
        if estrito and any(dona != fp.GetReference() and cx.Intersects(o) for dona, o in contornos[r.GetLayer()]):
            return False
        return not any(k != fp.GetReference() and cx.Intersects(o) for k, o in caixas_ref.items())

    mudou, presas = 0, []
    for fp, r in refs:
        if livre(fp, r):
            continue
        orig_pos, orig_tam, orig_esp = r.GetPosition(), r.GetTextSize(), r.GetTextThickness()
        corpo = fp.GetBoundingBox(False)                    # sem os textos
        achou = False
        # acima/abaixo em todos os tamanhos primeiro; ao lado só por último (ao lado fica ambíguo entre duas peças)
        # 1º sem tocar em nada; 2º podendo encostar no contorno de outra peça (nunca em pad, via ou outra referência)
        for estrito, lados in ((True, ("cima", "baixo")), (True, ("esq", "dir")), (False, ("cima", "baixo")), (False, ("esq", "dir"))):
            for mm in TAMANHOS:
                h = FM(mm)
                r.SetTextSize(pcbnew.VECTOR2I(h, h)); r.SetTextThickness(max(FM(0.1), int(h * 0.15)))
                meio_w = _caixa(r.GetBoundingBox()).GetWidth() // 2
                g = FM(0.25) + h // 2
                pos = {"cima": pcbnew.VECTOR2I(corpo.GetCenter().x, corpo.GetTop() - g),
                       "baixo": pcbnew.VECTOR2I(corpo.GetCenter().x, corpo.GetBottom() + g),
                       "esq": pcbnew.VECTOR2I(corpo.GetLeft() - FM(0.25) - meio_w, corpo.GetCenter().y),
                       "dir": pcbnew.VECTOR2I(corpo.GetRight() + FM(0.25) + meio_w, corpo.GetCenter().y)}
                for l_ in lados:
                    r.SetPosition(pos[l_])
                    if livre(fp, r, estrito):
                        achou = True
                        break
                if achou:
                    break
            if achou:
                break
        if achou:
            caixas_ref[fp.GetReference()] = _caixa(r.GetBoundingBox(), FOLGA_TXT)
            mudou += 1
        else:
            r.SetPosition(orig_pos); r.SetTextSize(orig_tam); r.SetTextThickness(orig_esp)
            presas.append(fp.GetReference())
    if presas:
        print(f"  {len(presas)} referências ficaram na posição padrão (sem lugar totalmente livre; encostam na vizinha ou em contorno)")
    return mudou


def arrumar(arq):
    board = pcbnew.LoadBoard(arq)
    furos = _furos(board)
    n_m = cortar_molduras(board, furos)
    n_r = arrumar_referencias(board, furos)
    board.Save(arq)
    return n_m, n_r


if __name__ == "__main__":
    for a in sys.argv[1:]:
        m, r = arrumar(a)
        print(f"{a}: {m} molduras cortadas nos furos, {r} referências mudadas de lugar")
