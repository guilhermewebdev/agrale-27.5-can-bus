"""Desenha a folha Caixa de dispositivos (PCB) como circuitos: componentes ligados por fios dentro de
cada bloco, etiquetas só onde um circuito passa de um bloco a outro (ou para o chicote).

As redes de cada pino vêm da tabela PCB em gerar_kicad.py; aqui só se define posição e traçado.
Um fio entre pinos de redes diferentes é recusado na hora.
"""
import gerar_kicad as g
import chicote_desenho as cd

G = 2.54
r = cd.r127


class Desenho:
    def __init__(self, pcb, globais):
        self.c = {c["ref"]: c for c in pcb}
        self.globais = globais
        self.pos = {}
        self.F = cd.Folha()
        self.rot = []      # (rede, x, y, ângulo)
        self.ligados = set()

    # ---------------------------------------------------------- posição
    def pino_rel(self, ref, pino, rot=0, mx=False, my=False):
        px, py, a = g.pinos_de(g.definicao(self.c[ref]["lib"]))[pino]
        vx, vy, ox, oy = cd.transformar(px, py, a, 0, my)
        if mx:
            vy, oy = -vy, -oy
        for _ in range((rot // 90) % 4):
            vx, vy = vy, -vx
            ox, oy = oy, -ox
        return vx, vy, ox, oy

    def por(self, ref, pino, x, y, rot=0, mx=False, my=False):
        """Posiciona o componente de forma que a ponta de `pino` fique em (x, y)."""
        vx, vy, _, _ = self.pino_rel(ref, pino, rot, mx, my)
        self.pos[ref] = (r(x - vx), r(y - vy), rot, mx, my)

    def ponta(self, alvo):
        if isinstance(alvo, tuple):
            return alvo[0], alvo[1], 0, 0, None
        ref, pino = alvo.split(".")
        x, y, rot, mx, my = self.pos[ref]
        vx, vy, ox, oy = self.pino_rel(ref, pino, rot, mx, my)
        return r(x + vx), r(y + vy), ox, oy, self.c[ref]["pinos"][pino]

    # ---------------------------------------------------------- traçado
    def fio(self, a, b, modo="hv", rede=None, via=()):
        xa, ya, _, _, ra = self.ponta(a)
        xb, yb, _, _, rb = self.ponta(b)
        redes = {x for x in (ra, rb, rede) if x}
        assert len(redes) == 1, f"fio entre redes diferentes: {a}={ra} {b}={rb}"
        rede = redes.pop()
        pts = [(xa, ya)] + [tuple(map(r, p)) for p in via]
        if not via:
            if modo == "hv" and xa != xb and ya != yb:
                pts.append((xb, ya))
            elif modo == "vh" and xa != xb and ya != yb:
                pts.append((xa, yb))
        pts.append((xb, yb))
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            self.F.fio(rede, "BK", x1, y1, x2, y2)
        for t in (a, b):
            if not isinstance(t, tuple):
                self.ligados.add(t)
        return rede

    def etiqueta(self, alvo, dist=G, rede=None, direcao=None):
        """Toco de fio saindo do pino (ou ponto) + etiqueta com o nome da rede."""
        x, y, ox, oy, rp = self.ponta(alvo)
        rede = rede or rp
        if direcao:
            ox, oy = direcao
        ex, ey = r(x + dist * ox), r(y + dist * oy)
        self.F.fio(rede, "BK", x, y, ex, ey)
        ang = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[(ox, oy)]
        self.rot.append((rede, ex, ey, ang))
        if not isinstance(alvo, tuple):
            self.ligados.add(alvo)

    def nc(self, alvo):
        x, y, _, _, _ = self.ponta(alvo)
        self.F.nc.append((x, y))
        self.ligados.add(alvo)



PENDENCIAS = []
BLOCOS = []


def emitir(D, raiz, folha_uuid, nota, projeto=None, titulo="Caixa traseira — PCB", blocos=None, pendencias=None,
           pend_xy=(83.82, 182.88, 190.5), nota_y=378, papel="A2"):
    projeto = projeto or g.PROJETO
    blocos = BLOCOS if blocos is None else blocos
    pendencias = PENDENCIAS if pendencias is None else pendencias
    q, f2, U, FONTE = g.q, g.f2, g.U, g.FONTE
    F = D.F
    cd.dividir_em_T(F)
    caminho = f"/{raiz}/{folha_uuid}"
    usados, corpo = {}, []
    for ref, (x, y, rot, mx, my) in D.pos.items():
        c = D.c[ref]
        defn = g.definicao(c["lib"]); usados[c["lib"]] = defn
        pins = g.pinos_de(defn)
        ys = [D.pino_rel(ref, p, rot, mx, my)[1] for p in pins]
        xs = [D.pino_rel(ref, p, rot, mx, my)[0] for p in pins]
        tx, ty = x + max(xs + [0]) + 1.27, y + min(ys + [0]) - 1.27
        if c["lib"].startswith("Agrale:BTS"):           # chaves automotivas: nome acima do corpo
            tx, ty = x - 7.62, y - 9.525
        props = [["property", '"Reference"', q(ref), ["at", f2(tx), f2(ty), "0"], FONTE + [["justify", "left"]]],
                 ["property", '"Value"', q(c["valor"]), ["at", f2(tx), f2(ty + 1.905), "0"], FONTE + [["justify", "left"]]],
                 ["property", '"Footprint"', q(c["fp"]), ["at", f2(x), f2(y), "0"], FONTE + ["hide"]],
                 ["property", '"Datasheet"', '""', ["at", f2(x), f2(y), "0"], FONTE + ["hide"]]]
        sim = ["symbol", ["lib_id", q(c["lib"])], ["at", f2(x), f2(y), str(rot)]]
        if mx or my:
            sim.append(["mirror", "x" if mx else "y"])
        sim += [["unit", "1"], ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "yes" if c.get("dnp") else "no"],
                ["uuid", U("sym", folha_uuid, ref)]] + props + [["pin", q(n), ["uuid", U("pin", folha_uuid, ref, n)]] for n in pins] + \
               [["instances", ["project", q(projeto), ["path", q(caminho), ["reference", q(ref)], ["unit", "1"]]]]]
        corpo.append(sim)
    for i, (rede, cor, x1, y1, x2, y2) in enumerate(F.segs):
        corpo.append(["wire", ["pts", ["xy", f2(x1), f2(y1)], ["xy", f2(x2), f2(y2)]],
                      ["stroke", ["width", "0"], ["type", "default"]], ["uuid", U("pw", folha_uuid, i)]])
    for i, (x, y) in enumerate(cd.juncoes(F)):
        corpo.append(["junction", ["at", f2(x), f2(y)], ["diameter", "0"], ["color", "0", "0", "0", "0"], ["uuid", U("pj", folha_uuid, i)]])
    for i, (x, y) in enumerate(F.nc):
        corpo.append(["no_connect", ["at", f2(x), f2(y)], ["uuid", U("pn", folha_uuid, i)]])
    for i, (rede, x, y, ang) in enumerate(D.rot):
        just = "left" if ang in (0, 90) else "right"
        if rede in D.globais:
            corpo.append(["global_label", q(rede), ["shape", "passive"], ["at", f2(x), f2(y), str(ang)], ["fields_autoplaced", "yes"],
                          FONTE + [["justify", just]], ["uuid", U("pg", folha_uuid, i)],
                          ["property", '"Intersheetrefs"', '"${INTERSHEET_REFS}"', ["at", f2(x), f2(y), "0"], FONTE + [["justify", just], "hide"]]])
        else:
            corpo.append(["label", q(rede), ["at", f2(x), f2(y), str(ang)], ["fields_autoplaced", "yes"],
                          FONTE + [["justify", just, "bottom"]], ["uuid", U("pl", folha_uuid, i)]])
    import textwrap
    linhas = [l for p in pendencias for l in textwrap.wrap("PENDÊNCIA: " + p, 85)]
    px0, py0, px1 = pend_xy
    corpo.append(["rectangle", ["start", f2(px0), f2(py0)], ["end", f2(px1), f2(py0 + 2.54 + 2.54 * len(linhas) + 2.54)],
                  ["stroke", ["width", "0.3"], ["type", "dash"], ["color", "200", "0", "0", "1"]], ["fill", ["type", "none"]], ["uuid", U("ppend", folha_uuid)]])
    corpo.append(["text", q("\n".join(linhas)), ["exclude_from_sim", "no"], ["at", f2(px0 + 1.27), f2(py0 + 2.54), "0"],
                  ["effects", ["font", ["size", "1.27", "1.27"], "bold", ["color", "200", "0", "0", "1"]], ["justify", "left", "top"]],
                  ["uuid", U("ppendt", folha_uuid)]])
    for i, (x1, y1, x2, y2, t) in enumerate(blocos):
        corpo.append(["rectangle", ["start", f2(x1), f2(y1)], ["end", f2(x2), f2(y2)],
                      ["stroke", ["width", "0.2"], ["type", "dash"], ["color", "90", "90", "90", "1"]], ["fill", ["type", "none"]], ["uuid", U("pr", folha_uuid, i)]])
        corpo.append(["text", q(t), ["exclude_from_sim", "no"], ["at", f2(x1 + 1.27), f2(y1 - 1.27), "0"],
                      ["effects", ["font", ["size", "2.032", "2.032"], "bold"], ["justify", "left", "bottom"]], ["uuid", U("pt", folha_uuid, t)]])
    import textwrap
    nota = "\n".join(textwrap.wrap(nota, 190))
    corpo.append(["text", q(nota), ["exclude_from_sim", "no"], ["at", "25.4", f2(nota_y), "0"],
                  ["effects", ["font", ["size", "1.778", "1.778"]], ["justify", "left", "top"]], ["uuid", U("pnota", folha_uuid)]])
    return ["kicad_sch", ["version", "20231120"], ["generator", '"eeschema"'], ["generator_version", '"8.0"'],
            ["uuid", folha_uuid], ["paper", q(papel)],
            ["title_block", ["title", q(titulo)], ["company", '"Agrale"'],
             ["comment", "1", '"Gerado por kicad/gerar_kicad.py — não editar à mão"']],
            ["lib_symbols"] + list(usados.values())] + corpo
