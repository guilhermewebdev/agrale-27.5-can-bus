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


def desenhar(pcb, globais):
    D = Desenho(pcb, globais)
    E = D.etiqueta
    # ======================= Conectores (etiquetas em todos os pinos)
    D.por("J1", "1", 45.72, 60.96)
    D.por("J2", "1", 45.72, 104.14)
    D.por("J3", "1", 45.72, 127.0)
    for ref, n in (("J1", 12), ("J2", 6), ("J3", 2)):
        for p in range(1, n + 1):
            E(f"{ref}.{p}", 5.08)
    # ======================= Fusíveis
    # BAT+ -> F1 (chave de ignição) / F4 (sensor de presença) / F6 (ventoinha): cada um com seu fusível
    D.por("F1", "1", 96.52, 50.8)
    D.por("F4", "1", 106.68, 50.8)
    D.por("F6", "1", 167.64, 50.8)
    D.por("F7", "1", 177.8, 50.8)            # BAT+ -> F7 -> contato do relé principal
    for f in ("F1", "F4", "F6", "F7"):
        E(f + ".1", direcao=(0, -1)); E(f + ".2", direcao=(0, 1))
    D.por("F2", "1", 121.92, 50.8)          # IGN -> F2 -> ACC ; IGN -> F3 -> FAROL_COM
    D.por("F3", "1", 142.24, 50.8)
    D.fio("F2.1", "F3.1", via=[(121.92, 45.72), (142.24, 45.72)])
    E((132.08, 45.72), rede="IGN", direcao=(0, -1))
    E("F2.2", direcao=(0, 1))
    # ======================= Relés
    D.por("K1", "A1", 129.54, 96.52)
    E("K1.A1", direcao=(0, -1))
    D.fio("F3.2", "K1.11", via=[(142.24, 78.74), (154.94, 78.74), (154.94, 116.84), (139.7, 116.84)])
    E("K1.A2")
    E("K1.12")
    E("K1.14")
    D.por("K2", "A1", 129.54, 137.16)
    E("K2.A1"); E("K2.A2"); E("K2.11"); E("K2.14")
    D.nc("K2.12")
    # Relé principal (a chave de ignição só aciona a bobina)
    D.por("K4", "A1", 109.22, 160.02)
    E("K4.A1", direcao=(0, -1)); E("K4.A2"); E("K4.11"); E("K4.14")
    D.nc("K4.12")
    D.por("D5", "1", 160.02, 162.56, rot=270)   # roda-livre da bobina: catodo na CHAVE
    E("D5.1", direcao=(0, -1)); E("D5.2", direcao=(0, 1))
    # ======================= Alimentação
    D.por("D1", "2", 213.36, 50.8, my=True)        # ACC -> D1 -> +12F
    E("D1.2")
    D.por("U1", "1", 254.0, 50.8)
    D.fio("D1.1", "U1.1")
    D.por("D3", "1", 228.6, 58.42, rot=270)        # TVS do +12F para GND
    D.fio("D3.1", (228.6, 50.8), rede="+12F")
    E("D3.2")
    D.por("C1", "1", 238.76, 58.42)
    D.fio("C1.1", (238.76, 50.8))
    E("C1.2")
    E((246.38, 50.8), rede="+12F", direcao=(0, -1))
    E("U1.2", direcao=(0, 1))
    E("U1.3")
    # ======================= Entradas
    # NTC
    D.por("R1", "1", 210.82, 83.82)
    E("R1.1", direcao=(0, -1))
    D.por("R2", "1", 220.98, 93.98, rot=90)
    D.fio("R1.2", "R2.1", modo="vh")
    E((210.82, 93.98), rede="NTC", direcao=(0, 1))
    D.por("C3", "1", 236.22, 99.06)
    D.fio("R2.2", "C3.1", modo="hv")
    E("C3.2")
    E((236.22, 93.98), rede="ADC_NTC", direcao=(1, 0), dist=7.62)
    # Ajuste (trimpot)
    D.por("RV1", "1", 210.82, 121.92)
    E("RV1.1", direcao=(0, -1)); E("RV1.3")
    D.por("R5", "1", 220.98, 125.73, rot=90)
    D.fio("RV1.2", "R5.1")
    D.por("C5", "1", 236.22, 130.81)
    D.fio("R5.2", "C5.1", modo="hv")
    E("C5.2")
    E((236.22, 125.73), rede="ADC_SET", direcao=(1, 0), dist=7.62)
    # Combustível
    D.por("R20", "1", 210.82, 152.4)
    E("R20.1", direcao=(0, -1))
    D.por("R22", "1", 210.82, 167.64)
    D.fio("R20.2", "R22.1")
    E("R22.2", direcao=(0, 1))
    D.por("R21", "1", 220.98, 162.56, rot=90)
    D.fio((210.82, 162.56), "R21.1", rede="COMB_N")
    D.por("C20", "1", 236.22, 167.64)
    D.fio("R21.2", "C20.1", modo="hv")
    E("C20.2")
    E((236.22, 162.56), rede="ADC_COMB", direcao=(1, 0), dist=7.62)
    # Botão CAL
    D.por("SW1", "1", 210.82, 195.58)
    E("SW1.1", direcao=(-1, 0)); E("SW1.2")
    # Tensão da bateria (divisor no ACC)
    D.por("R71", "1", 210.82, 220.98)
    E("R71.1", direcao=(0, -1))
    D.por("R72", "1", 210.82, 236.22)
    D.fio("R71.2", "R72.1")
    E("R72.2")
    D.por("C71", "1", 220.98, 237.49)
    D.fio((210.82, 232.41), "C71.1", rede="ADC_VBAT")
    E("C71.2")
    E((220.98, 232.41), rede="ADC_VBAT", direcao=(1, 0), dist=7.62)
    # Pontos únicos de terra dos sensores
    D.por("R70", "1", 248.92, 220.98)
    D.por("R73", "1", 259.08, 220.98)
    for rr in ("R70", "R73"):
        E(rr + ".1", direcao=(0, -1)); E(rr + ".2")
    # ======================= Relé do farol: acionamento pelo ESP32
    D.por("R46", "1", 101.6, 223.52, rot=90)
    E("R46.1")
    D.por("Q43", "1", 124.46, 223.52)
    D.fio("R46.2", "Q43.1")
    D.por("R47", "1", 116.84, 228.6)
    D.fio((116.84, 223.52), "R47.1", rede="FAROL_G")
    E("R47.2"); E("Q43.2")
    E("Q43.3", direcao=(0, -1))
    D.por("D4", "1", 152.4, 215.9, rot=270)      # roda-livre da bobina de K1: catodo no +12F
    E("D4.1", direcao=(0, -1)); E("D4.2", direcao=(0, 1))
    # ======================= ESP32
    D.por("U2", "1", 289.56, 96.52)
    for p in range(1, len(g.ESP_ESQ) + len(g.ESP_DIR) + 1):
        E(f"U2.{p}", 5.08)
    D.por("C21", "1", 289.56, 152.4)
    E("C21.1", direcao=(0, -1)); E("C21.2")
    # ======================= Escada do mostrador (8 degraus)
    xr = 360.68
    for k in range(8):
        yk = 45.72 + 25.4 * k               # ponta de cima de R3k = nó Tk
        D.por(f"R{30 + k}", "1", xr, yk)
        if k == 0:
            E("R30.1", direcao=(0, -1))
        else:
            D.fio(f"R{29 + k}.2", f"R{30 + k}.1")
        q, rg, rp = f"Q{20 + k}", f"R{50 + k}", f"R{60 + k}"
        D.por(q, "3", 370.84, yk, my=True)  # dreno no nó, gate à direita
        D.fio(f"R{30 + k}.1", f"{q}.3")
        E(f"{q}.2")
        xg, yg, *_ = D.ponta(f"{q}.1")
        D.por(rg, "2", xg + 10.16, yg, rot=270)   # pino 2 (gate) à esquerda, pino 1 (GPIO) à direita
        D.fio(f"{q}.1", f"{rg}.2")
        E(f"{rg}.1")
        D.por(rp, "1", xg + 2.54, yg + 5.08)
        D.fio((xg + 2.54, yg), f"{rp}.1", rede=D.c[q]["pinos"]["1"])
        E(f"{rp}.2")
        if k == 7:
            E("R37.2")
    # ======================= Acionamentos (ventoinha, luz de reserva e pisca)
    # (resistor do GPIO, pull-down, N-FET, resistor da porta/base, pull-up, chave do lado positivo, diodo, y,
    #  pinos da chave do lado positivo: (controle, alimentação, saída))
    for (rg, rpd, qn, rb, re_, qp, dd, y0, (pc, pa, ps)) in (
            ("R40", "R43", "Q40", "R9", "R10", "Q1", "D2", 55.88, ("2", "3", "1")),      # BC327 -> bobina de K2
            ("R41", "R45", "Q41", "R44", "R42", "Q42", None, 132.08, ("1", "2", "3")),   # DMP3099L -> lâmpada de reserva
            ("R87", "R88", "Q47", "R89", "R90", "Q46", None, 208.28, ("1", "3", "2"))):  # IRF4905 -> setas
        D.por(rg, "1", 452.12, y0 + 20.32, rot=90)
        E(f"{rg}.1")
        D.por(qn, "1", 474.98, y0 + 20.32)
        D.fio(f"{rg}.2", f"{qn}.1")
        D.por(rpd, "1", 467.36, y0 + 25.4)
        D.fio((467.36, y0 + 20.32), f"{rpd}.1", rede=D.c[qn]["pinos"]["1"])
        E(f"{rpd}.2")
        E(f"{qn}.2")
        xd, yd, *_ = D.ponta(f"{qn}.3")
        D.por(rb, "1", xd, yd - 2.54, rot=180)          # pino 1 no dreno, pino 2 no controle
        D.fio(f"{qn}.3", f"{rb}.1")
        xb, yb, *_ = D.ponta(f"{rb}.2")
        D.por(qp, pc, xb + 12.7, yb - 5.08, mx=True)    # alimentação em cima, saída embaixo
        D.fio(f"{rb}.2", f"{qp}.{pc}", modo="vh")
        D.por(re_, "2", xb + 7.62, yb - 15.24, rot=180)  # pino 2 na alimentação (em cima), pino 1 no controle
        D.fio(f"{re_}.1", (xb + 7.62, yb - 5.08), rede=D.c[qp]["pinos"][pc])
        E(f"{re_}.2", direcao=(0, -1))
        E(f"{qp}.{pa}", direcao=(0, -1))
        xc, yc, *_ = D.ponta(f"{qp}.{ps}")
        if dd:
            D.por(dd, "1", xc + 10.16, yc + 5.08, rot=270)   # roda-livre: catodo em cima
            D.fio(f"{qp}.{ps}", f"{dd}.1", via=[(xc, yc + 2.54), (xc + 10.16, yc + 2.54)])
            E(f"{dd}.2")
            E((xc, yc + 2.54), rede=D.c[qp]["pinos"][ps], direcao=(0, 1), dist=7.62)
        else:
            E(f"{qp}.{ps}", direcao=(0, 1), dist=5.08)
    # leitura do comando de seta (pull-up e divisor para o ADC)
    D.por("R86", "1", 525.78, 228.6)
    D.por("R84", "1", 525.78, 243.84)
    D.fio("R86.2", "R84.1")
    E("R86.1", direcao=(0, -1))
    E((525.78, 240.03), rede="SETA", direcao=(-1, 0), dist=5.08)
    D.por("R85", "1", 525.78, 259.08)
    D.fio("R84.2", "R85.1")
    E((525.78, 255.27), rede="SETA_SENSE", direcao=(1, 0), dist=5.08)
    E("R85.2")
    # alimentação do mostrador
    D.por("F20", "1", 528.32, 50.8)
    E("F20.1", direcao=(0, -1)); E("F20.2")
    # todos os pinos devem estar ligados
    faltam = [f"{c['ref']}.{p}" for c in pcb for p in c["pinos"] if f"{c['ref']}.{p}" not in D.ligados]
    assert not faltam, f"pinos sem ligação no desenho da PCB: {faltam}"
    for c in pcb:
        for p, rede in c["pinos"].items():
            x, y, *_ = D.ponta(f"{c['ref']}.{p}")
            D.F.pontas.append((x, y, rede))
    return D


BLOCOS = [(83.82, 30.48, 190.5, 185.42, "Fusíveis e relés"), (198.12, 30.48, 266.7, 251.46, "Alimentação e entradas"),
          (83.82, 203.2, 185.42, 251.46, "Relé do farol — aciona só com o motor parado (posição)"),
          (271.78, 71.12, 325.12, 165.1, "ESP32"), (345.44, 30.48, 421.64, 240.03, "Mostrador de combustível (sensor virtual 0–190Ω)"),
          (431.8, 30.48, 556.26, 287.02, "Acionamentos"), (25.4, 30.48, 76.2, 139.7, "Conectores")]


def emitir(D, raiz, folha_uuid, nota):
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
        props = [["property", '"Reference"', q(ref), ["at", f2(tx), f2(ty), "0"], FONTE + [["justify", "left"]]],
                 ["property", '"Value"', q(c["valor"]), ["at", f2(tx), f2(ty + 1.905), "0"], FONTE + [["justify", "left"]]],
                 ["property", '"Footprint"', q(c["fp"]), ["at", f2(x), f2(y), "0"], FONTE + ["hide"]],
                 ["property", '"Datasheet"', '""', ["at", f2(x), f2(y), "0"], FONTE + ["hide"]]]
        sim = ["symbol", ["lib_id", q(c["lib"])], ["at", f2(x), f2(y), str(rot)]]
        if mx or my:
            sim.append(["mirror", "x" if mx else "y"])
        sim += [["unit", "1"], ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"],
                ["uuid", U("sym", folha_uuid, ref)]] + props + [["pin", q(n), ["uuid", U("pin", folha_uuid, ref, n)]] for n in pins] + \
               [["instances", ["project", q(g.PROJETO), ["path", q(caminho), ["reference", q(ref)], ["unit", "1"]]]]]
        corpo.append(sim)
    for i, (rede, cor, x1, y1, x2, y2) in enumerate(F.segs):
        corpo.append(["wire", ["pts", ["xy", f2(x1), f2(y1)], ["xy", f2(x2), f2(y2)]],
                      ["stroke", ["width", "0"], ["type", "default"]], ["uuid", U("pw", i)]])
    for i, (x, y) in enumerate(cd.juncoes(F)):
        corpo.append(["junction", ["at", f2(x), f2(y)], ["diameter", "0"], ["color", "0", "0", "0", "0"], ["uuid", U("pj", i)]])
    for i, (x, y) in enumerate(F.nc):
        corpo.append(["no_connect", ["at", f2(x), f2(y)], ["uuid", U("pn", i)]])
    for i, (rede, x, y, ang) in enumerate(D.rot):
        just = "left" if ang in (0, 90) else "right"
        if rede in D.globais:
            corpo.append(["global_label", q(rede), ["shape", "passive"], ["at", f2(x), f2(y), str(ang)], ["fields_autoplaced", "yes"],
                          FONTE + [["justify", just]], ["uuid", U("pg", i)],
                          ["property", '"Intersheetrefs"', '"${INTERSHEET_REFS}"', ["at", f2(x), f2(y), "0"], FONTE + [["justify", just], "hide"]]])
        else:
            corpo.append(["label", q(rede), ["at", f2(x), f2(y), str(ang)], ["fields_autoplaced", "yes"],
                          FONTE + [["justify", just, "bottom"]], ["uuid", U("pl", i)]])
    for i, (x1, y1, x2, y2, t) in enumerate(BLOCOS):
        corpo.append(["rectangle", ["start", f2(x1), f2(y1)], ["end", f2(x2), f2(y2)],
                      ["stroke", ["width", "0.2"], ["type", "dash"], ["color", "90", "90", "90", "1"]], ["fill", ["type", "none"]], ["uuid", U("pr", i)]])
        corpo.append(["text", q(t), ["exclude_from_sim", "no"], ["at", f2(x1 + 1.27), f2(y1 - 1.27), "0"],
                      ["effects", ["font", ["size", "2.032", "2.032"], "bold"], ["justify", "left", "bottom"]], ["uuid", U("pt", t)]])
    import textwrap
    nota = "\n".join(textwrap.wrap(nota, 190))
    corpo.append(["text", q(nota), ["exclude_from_sim", "no"], ["at", "25.4", "300", "0"],
                  ["effects", ["font", ["size", "1.778", "1.778"]], ["justify", "left", "top"]], ["uuid", U("pnota")]])
    return ["kicad_sch", ["version", "20231120"], ["generator", '"eeschema"'], ["generator_version", '"8.0"'],
            ["uuid", folha_uuid], ["paper", '"A2"'],
            ["title_block", ["title", '"Caixa de dispositivos — PCB"'], ["company", '"Agrale"'],
             ["comment", "1", '"Gerado por kicad/gerar_kicad.py — não editar à mão"']],
            ["lib_symbols"] + list(usados.values())] + corpo
