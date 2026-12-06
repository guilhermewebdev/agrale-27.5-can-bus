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



def interligacao(D, xy_baixo, xy_cima):
    """Barra de pinos do andar de baixo e soquete do andar de cima (mesmos pinos), com etiqueta em todos os pinos."""
    for c, (x, y) in zip(sorted((c for c in D.c.values() if c.get("andar")), key=lambda c: c["andar"]), (xy_baixo, xy_cima)):
        D.por(c["ref"], "1", x, y)
        for p in c["pinos"]:
            D.etiqueta(f"{c['ref']}.{p}", 5.08)


def gravacao(D, x0, y0):
    """Módulo ESP32-S3: 3,3 V (U20), supervisor do EN (U24) e conector de gravação J20 (4 pinos) com D20. Ocupa ~85 × 95 mm."""
    em_linha(D, ("C60", "C61", "C62", "C63", "R60"), x0 + 5.08, y0 + 5.08)
    ci(D, "U20", "1", x0 + 60.96, y0 + 10.16)
    ci(D, "J20", "1", x0 + 30.48, y0 + 33.02)
    ci(D, "U24", "1", x0 + 86.36, y0 + 10.16)        # supervisor de tensão no EN
    em_linha(D, ("D20",), x0 + 5.08, y0 + 81.28)

OUTP = ("8", "9", "10", "11", "12", "13", "14")


def chave(D, u, xc, yc, rin, rpd, rden, rg, cv):
    """Uma chave PROFET+2 numa linha: resistor de entrada (e divisor), DEN, IS, RGND e CVS."""
    E = D.etiqueta
    D.por(u, "2", xc - 10.16, yc - 2.54)             # origem do símbolo em (xc, yc)
    D.por(rin, "2", xc - 12.7, yc - 2.54, rot=90)
    D.fio(f"{rin}.2", f"{u}.2")
    E(f"{rin}.1")
    if rpd:                                           # divisor da entrada (mantém IN ≤ 5 V)
        D.por(rpd, "1", xc - 12.7, yc - 5.08, rot=180)
        D.fio((xc - 12.7, yc - 2.54), f"{rpd}.1", rede=D.c[u]["pinos"]["2"])
        E(f"{rpd}.2", direcao=(0, -1))
    D.por(rden, "2", xc - 12.7, yc, rot=90)
    D.fio(f"{rden}.2", f"{u}.3")
    E(f"{rden}.1")
    if D.c[rden]["pinos"]["1"] == D.c[u]["pinos"]["2"]:   # DEN ligado ao IN (setas): nomeia o fio do IN também
        E((xc - 11.43, yc - 2.54), 2.54, rede=D.c[u]["pinos"]["2"], direcao=(0, -1))
    if D.c[u]["pinos"]["4"]:
        E(f"{u}.4", 5.08)
    else:
        D.nc(f"{u}.4")
    E(f"{u}.15"); E(f"{u}.8")
    for n in OUTP[1:]:                                # pinos OUT empilhados no pino 8
        D.ligados.add(f"{u}.{n}")
    D.por(rg, "1", xc, yc + 12.7)
    D.fio(f"{u}.1", f"{rg}.1")
    E(f"{rg}.2")
    D.por(cv, "1", xc + 33.02, yc + 2.54)
    E(f"{cv}.1", direcao=(0, -1)); E(f"{cv}.2")


def em_linha(D, refs, x0, y0, passo=10.16):
    """Componentes de 2 pinos em pé, lado a lado, com etiqueta nas duas pontas."""
    for i, rr in enumerate(refs):
        # gira o símbolo até o pino 2 ficar logo abaixo do pino 1 (diodos e ferrites são desenhados deitados)
        rot = next(r for r in (0, 90, 270, 180) if
                   (lambda a, b: abs(b[0] - a[0]) < 0.01 and b[1] > a[1])(D.pino_rel(rr, "1", r), D.pino_rel(rr, "2", r)))
        D.por(rr, "1", x0 + passo * i, y0, rot=rot)
        D.etiqueta(rr + ".1", direcao=(0, -1)); D.etiqueta(rr + ".2", direcao=(0, 1))


def ci(D, u, pino_ref, x, y, dist=5.08):
    """Circuito integrado com etiqueta em todos os pinos ligados (n.c. nos livres)."""
    D.por(u, pino_ref, x, y)
    for pn, rede in D.c[u]["pinos"].items():
        if rede:
            D.etiqueta(f"{u}.{pn}", dist)
        else:
            D.nc(f"{u}.{pn}")


def can(D, u, cvcc, cvio, r1, r2, ct, d, x, y):
    """Transceptor CAN + terminação + protetor."""
    ci(D, u, "1", x, y)
    em_linha(D, (cvcc, cvio, r1, r2, ct), x + 33.02, y - 2.54)
    D.por(d, "3", x + 25.4, y + 15.24)
    for pn in ("1", "2", "3"):
        D.etiqueta(f"{d}.{pn}", 2.54)


def entradas(D, refs, x, y):
    """Resistores de limpeza, redes isoladas e chaves das entradas."""
    limpeza = [r for r in refs if r.startswith("R") and not r.startswith("RN")]
    redes = [r for r in refs if r.startswith("RN")]
    mosfets = [r for r in refs if r.startswith("Q")]
    for i, ref in enumerate(limpeza):
        em_linha(D, (ref,), x, y + i * 17.78)
    for i, ref in enumerate(redes):
        ci(D, ref, "1", x + 27.94, y + i * 22.86, 2.54)
    for i, ref in enumerate(mosfets):
        ci(D, ref, "1", x + 63.5, y + i * 20.32, 2.54)


def desenhar(pcb, globais):
    D = Desenho(pcb, globais)
    E = D.etiqueta
    # ======================= Conectores (etiquetas em todos os pinos)
    D.por("J1", "1", 45.72, 55.88)
    D.por("J3", "1", 45.72, 96.52)
    D.por("J2", "1", 45.72, 106.68)
    D.por("J15", "1", 45.72, 124.46)
    for ref, n in (("J1", 12), ("J3", 2), ("J2", 6), ("J15", 10)):
        for p in range(1, n + 1):
            if D.c[ref]["pinos"][str(p)]:
                E(f"{ref}.{p}", 5.08)
            else:
                D.nc(f"{ref}.{p}")
    interligacao(D, (45.72, 172.72), (45.72, 223.52))
    # ======================= Fusíveis
    # chaves de proteção (PROFET+2): IGN -> U22 -> ACC ; IGN -> U23 -> FRENTE_12V ; BAT+ -> F7 (PTC) -> AUX
    chave(D, "U22", 121.92, 40.64, "R89", None, "R80", "R82", "C66")
    chave(D, "U23", 121.92, 66.04, "R79", None, "R83", "R85", "C67")
    em_linha(D, ("R86", "R87"), 162.56, 63.5, passo=7.62)
    D.por("F7", "1", 182.88, 40.64)
    for f in ("F7",):
        E(f + ".1", direcao=(0, -1)); E(f + ".2", direcao=(0, 1))
    # ======================= Alimentação
    D.por("D1", "2", 213.36, 50.8, my=True)        # IGN -> D1 -> +12F
    E("D1.2")
    ci(D, "U1", "5", 254.0, 50.8)
    em_linha(D, ("R66", "C65", "L1", "D21"), 139.7, 309.88)   # peças da fonte (U1) no espaço livre do bloco da ESP32
    D.por("FB1", "1", 243.84, 50.8, rot=90)       # ferrite entre o +12F e a entrada do buck
    D.fio("D1.1", "FB1.1")
    E("FB1.2")
    D.por("D3", "1", 228.6, 58.42, rot=270)        # TVS do +12F para GND
    D.fio("D3.1", (228.6, 50.8), rede="+12F")
    E("D3.2")
    D.por("C1", "1", 238.76, 58.42)
    D.fio("C1.1", (238.76, 50.8))
    E("C1.2")
    D.por("C2", "1", 233.68, 71.12)                 # segundo 220 µF em paralelo com o C1
    E("C2.1", direcao=(0, -1)); E("C2.2")
    E((233.68, 50.8), rede="+12F", direcao=(0, -1))
    for i, cc in enumerate(("C88", "C87")):
        D.por(cc, "1", 259.08 - 15.24 * i, 76.2)
        E(cc + ".1", direcao=(0, -1)); E(cc + ".2")
    # ======================= Entradas
    # NTC
    D.por("R1", "1", 210.82, 83.82)
    E("R1.1", direcao=(0, -1))
    E("R1.2", direcao=(0, 1))                       # NTC (vai ao U9 e ao R126)
    D.por("R2", "1", 220.98, 93.98, rot=90)
    E("R2.1")                                       # NTC_AMP (saída do U9)
    D.por("C3", "1", 236.22, 99.06)
    D.fio("R2.2", "C3.1", modo="hv")
    E("C3.2")
    E((236.22, 93.98), rede="ADC_NTC", direcao=(1, 0), dist=7.62)
    # Sinal do estator (motor girando, rotação): divisor, zener, 2N7002 -> GPIO8
    em_linha(D, ("R200", "R201", "D12", "C200", "R202"), 205.74, 116.84, passo=10.16)
    D.por("Q56", "1", 259.08, 124.46)
    for pn in ("1", "2", "3"):
        E(f"Q56.{pn}", 2.54)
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
    # Amplificador do termômetro (U9) e leitura direta (R126)
    D.por("U9", "1", 297.18, 182.88)
    for pn in ("3", "4", "1"):
        E(f"U9.{pn}", 5.08)
    E("U9.5", direcao=(0, -1)); E("U9.2")
    for i, rr in enumerate(("R124", "R125", "R126", "C86")):
        D.por(rr, "1", 279.4 + 10.16 * i, 203.2)
        E(rr + ".1", direcao=(0, -1)); E(rr + ".2")
    # Temperatura da caixa (NTC junto da chave principal)
    for i, rr in enumerate(("R130", "R131", "C92")):
        D.por(rr, "1", 279.4 + 10.16 * i, 223.52)
        E(rr + ".1", direcao=(0, -1)); E(rr + ".2")
    em_linha(D, ("R78", "D22"), 210.82, 190.5)              # LED de status (no lugar do botão CAL)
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
    # ======================= ESP32
    ci(D, "U2", "3", 289.56, 96.52)
    gravacao(D, 93.98, 228.6)
    # ======================= Entradas (neutro, óleo e os sinais da frente) e luzes do painel
    entradas(D, g.ENTRADAS, 93.98, 93.98)
    em_linha(D, ("R41", "R45", "R44", "R42", "R48", "R49", "R50"), 93.98, 345.44)
    em_linha(D, ("F30", "F31", "F32", "F33", "F34", "R127"), 93.98, 396.24)
    for i, q in enumerate(("Q41", "Q42", "Q31", "Q32", "Q33")):
        D.por(q, "1", 101.6 + 17.78 * i, 370.84)
        for pn in ("1", "2", "3"):
            E(f"{q}.{pn}", 2.54)
    # ======================= Mostrador (escada de 8 degraus) e buzina
    xr = 360.68
    for k in range(8):
        yk = 45.72 + 25.4 * k
        D.por(f"R{30 + k}", "1", xr, yk)
        if k == 0:
            E("R30.1", direcao=(0, -1))
        else:
            D.fio(f"R{29 + k}.2", f"R{30 + k}.1")
        q = f"Q{20 + k}"
        D.por(q, "3", 370.84, yk, my=True)
        D.fio(f"R{30 + k}.1", f"{q}.3")
        E(f"{q}.2")
        E(f"{q}.1", 10.16)
        if k == 7:
            E("R37.2")
    ci(D, "U12", "14", 213.36, 271.78)
    ci(D, "U13", "14", 289.56, 271.78)
    em_linha(D, ("C93", "C94", "R193"), 203.2, 320.04)
    chave(D, "U14", 386.08, 279.4, "R191", None, "R192", "R190", "C190")
    # ======================= Chaves automotivas PROFET+2 (uma por linha)
    xc = 497.84
    for k, args in enumerate((("U3", "R105", "R106", "R110", "R100", "C80"),
                              ("U4", "R107", "R108", "R111", "R101", "C81"),
                              ("U5", "R109", None, "R112", "R102", "C82"),
                              ("U6", "R113", None, "R114", "R103", "C83"),
                              ("U7", "R115", "R119", "R116", "R104", "C84"))):
        chave(D, args[0], xc, 55.88 + 50.8 * k, *args[1:])
    # U7: leitura da corrente das setas (RSENSE, proteção e grampo do ADC)
    y = 55.88 + 4 * 50.8 + 25.4
    for i, rr in enumerate(("R117", "R118")):
        D.por(rr, "1", 449.58 + 12.7 * i, y)
        E(rr + ".1", direcao=(0, -1)); E(rr + ".2")
    D.por("D8", "1", 474.98, y + 3.81, rot=90)
    E("D8.1", direcao=(0, -1)); E("D8.2")
    E((xc - 12.7, 55.88 + 3 * 50.8 - 2.54), rede="U6_IN", direcao=(0, -1))   # entrada de U6 (recebe também o comparador)
    for i, fl in enumerate(("#FLG01", "#FLG02", "#FLG03")):
        D.por(fl, "1", 510.54 + 10.16 * i, 281.94)
        E(fl + ".1", direcao=(0, 1))
    # Reserva da ventoinha: comparador independente do ESP32
    D.por("U8", "4", 467.36, 314.96)
    for pn in ("1", "3", "4"):
        E(f"U8.{pn}", 5.08)
    E("U8.5", direcao=(0, -1)); E("U8.2")
    for i, rr in enumerate(("R120", "R121", "R122", "R123", "C85")):
        D.por(rr, "1", 487.68 + 10.16 * i, 309.88)
        E(rr + ".1", direcao=(0, -1)); E(rr + ".2")
    D.por("D10", "1", 538.48, 313.69, rot=90)
    E("D10.1", direcao=(0, -1)); E("D10.2")
    # TVS da bateria (DZ2 do datasheet)
    D.por("D9", "1", 541.02, 284.48, rot=270)
    E("D9.1", direcao=(0, -1)); E("D9.2", direcao=(0, 1))
    # pisca das setas (TLC555), pisca-alerta e pisca rápido
    ci(D, "U25", "1", 449.58, 350.52)
    em_linha(D, ("R164", "R165", "C95", "C96", "R166", "C97", "C98", "R170", "R169"), 482.6, 345.44, passo=7.62)
    em_linha(D, ("D4", "D5", "R167", "R168", "D13", "D6", "D7", "D11"), 482.6, 365.76, passo=7.62)
    for i, q in enumerate(("Q57", "Q58", "Q59", "Q60")):
        D.por(q, "1", 492.76 + 15.24 * i, 388.62)
        for pn in ("1", "2", "3"):
            E(f"{q}.{pn}", 2.54)
    # todos os pinos devem estar ligados
    faltam = [f"{c['ref']}.{p}" for c in pcb for p in c["pinos"] if f"{c['ref']}.{p}" not in D.ligados]
    assert not faltam, f"pinos sem ligação no desenho da PCB: {faltam}"
    for c in pcb:
        for p, rede in c["pinos"].items():
            x, y, *_ = D.ponta(f"{c['ref']}.{p}")
            D.F.pontas.append((x, y, rede))
    return D


PENDENCIAS = [
    "Setas: as quatro piscam pelo TLC555 da caixa traseira (por hardware). Firmware: lê o comando das setas (ENT_SETA_E/D), liga o pisca-alerta (GPIO11) e o pisca rápido quando o IS mostra lâmpada queimada (GPIO12); luz de freio pelo manete, buzina pelo botão, luzes do painel.",
    "Firmware: corte por sobretensão (regulador da moto com defeito): bateria (ADC_VBAT) acima de ~16,5 V por alguns segundos desliga ventoinha, buzina e frente e acende a luz de alerta (PROTECOES.md, cenário 5).",
    "Caixa: prensa-cabos com inserto de vários furos para o chicote (J1, J2, J15) e o cabo da bateria (J3) na parede.",
    "U2: módulo ESP32-S3-WROOM-1 soldado pela JLCPCB; gravação pelo J20 (4 pinos: 5 V, D−, D+, GND) com um cabo adaptador USB-A, que também alimenta a placa, sem botão; depois pelo Bluetooth.",
]

BLOCOS = [(83.82, 30.48, 190.5, 78.74, "Compartimento de fusíveis (borda da placa, tampa vedada)"), (198.12, 30.48, 266.7, 251.46, "Alimentação e entradas"),
          (83.82, 88.9, 190.5, 215.9, "Entradas: neutro, óleo, comando das setas, freio dianteiro e buzina"),
          (83.82, 337.82, 190.5, 386.08, "Luzes do painel (reserva, óleo, neutro, alerta)"),
          (271.78, 71.12, 325.12, 236.22, "ESP32, amplificador do termômetro e temperatura da caixa"), (83.82, 223.52, 190.5, 330.2, "ESP32-S3: 3,3 V e USB-C de gravação"),
          (431.8, 30.48, 556.26, 330.2, "Chaves automotivas (PROFET+2): principal, setas, freio, ventoinha"), (25.4, 30.48, 76.2, 152.4, "Conectores"), (25.4, 162.56, 76.2, 264.16, "Interligação entre os andares"),
          (345.44, 30.48, 421.64, 240.03, "Mostrador de combustível (sensor virtual 0–190Ω, na aba do tanque)"),
          (198.12, 256.54, 421.64, 337.82, "74HC595 em cadeia (escada do mostrador e buzina) e chave da buzina"),
          (431.8, 335.28, 556.26, 396.24, "Pisca das quatro setas (TLC555): primeira piscada imediata, alerta e pisca rápido")]


def emitir(D, raiz, folha_uuid, nota, projeto=None, titulo="Caixa traseira — PCB", blocos=None, pendencias=None,
           pend_xy=(83.82, 182.88, 190.5), nota_y=403, papel="A2"):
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
        sim += [["unit", "1"], ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"],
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


# ------------------------------------------------------------------ desenho automático por blocos (placa simples)
def desenhar_blocos(pcb, globais, grupos, x0=25.4, y0=45.72, largura=545.0, colunas=2):
    """Folha da placa sem traçado à mão: cada grupo (título, refs) vira um bloco; dentro dele os componentes de mais de
    dois pinos vão primeiro, lado a lado, e os de dois pinos em pé depois, cada pino com a etiqueta da sua rede.
    Devolve (Desenho, retângulos dos blocos, y final)."""
    D = Desenho(pcb, globais)
    todas = [c["ref"] for c in pcb]
    nos_grupos = [x for _, rs in grupos for x in rs]
    assert sorted(nos_grupos) == sorted(todas), (set(todas) ^ set(nos_grupos), [x for x in nos_grupos if nos_grupos.count(x) > 1])
    CH = 1.05                                          # largura média de um caractere da etiqueta (fonte 1,27 mm)
    larg_col = (largura - x0 - 10.16 * (colunas - 1)) / colunas
    alt_col = [y0] * colunas
    rects = []

    def caixa(ref, rot, dist):
        """Retângulo (x0, y0, x1, y1) em volta da origem do símbolo, com as etiquetas."""
        xs, ys = [-2.54, 2.54], [-2.54, 2.54]
        for p, rede in D.c[ref]["pinos"].items():
            vx, vy, ox, oy = D.pino_rel(ref, p, rot)
            L = dist + (CH * len(rede) + 2.54 if rede else 1.27)
            xs += [vx, vx + ox * L]; ys += [vy, vy + oy * L]
        return min(xs), min(ys), max(xs), max(ys)

    def rot_em_pe(ref):
        return next(rr for rr in (0, 90, 270, 180) if
                    (lambda a, b: abs(b[0] - a[0]) < 0.01 and b[1] > a[1])(D.pino_rel(ref, "1", rr), D.pino_rel(ref, "2", rr)))

    def rotular(ref, dist):
        vistos = {}
        for p, rede in D.c[ref]["pinos"].items():
            pt = D.ponta(f"{ref}.{p}")[:2]
            if pt in vistos:                           # pinos empilhados (saídas das PROFET): uma etiqueta só
                assert vistos[pt] == rede, (ref, p)
                D.ligados.add(f"{ref}.{p}")
                continue
            vistos[pt] = rede
            if rede:
                D.etiqueta(f"{ref}.{p}", dist)
            else:
                D.nc(f"{ref}.{p}")

    for titulo, refs in grupos:
        k = min(range(colunas), key=lambda i: alt_col[i])
        bx0, by0 = x0 + k * (larg_col + 10.16), alt_col[k] + 7.62
        bx1 = bx0 + larg_col
        x, y, linha_h = bx0 + 5.08, by0 + 5.08, 0.0
        multi = [rf for rf in refs if len(D.c[rf]["pinos"]) != 2]
        duo = [rf for rf in refs if len(D.c[rf]["pinos"]) == 2]
        for grupo_refs, dist, em_pe in ((multi, 5.08, False), (duo, 2.54, True)):
            if not grupo_refs:
                continue
            for rf in grupo_refs:
                rot = rot_em_pe(rf) if em_pe else 0
                cx0, cy0, cx1, cy1 = caixa(rf, rot, dist)
                w, h = cx1 - cx0 + 2.54, cy1 - cy0 + 2.54
                if x + w > bx1 - 2.54 and x > bx0 + 5.08:
                    x, y, linha_h = bx0 + 5.08, y + linha_h + 2.54, 0.0
                ox, oy = r(x - cx0), r(y - cy0)
                D.pos[rf] = (ox, oy, rot, False, False)
                rotular(rf, dist)
                x += w
                linha_h = max(linha_h, h)
            x, y, linha_h = bx0 + 5.08, y + linha_h + 5.08, 0.0
        by1 = y
        rects.append((bx0, by0, bx1, by1, titulo))
        alt_col[k] = by1 + 7.62
    faltam = [f"{c['ref']}.{p}" for c in pcb for p in c["pinos"] if f"{c['ref']}.{p}" not in D.ligados]
    assert not faltam, f"pinos sem ligação no desenho da PCB: {faltam}"
    for c in pcb:
        for p, rede in c["pinos"].items():
            px, py, *_ = D.ponta(f"{c['ref']}.{p}")
            D.F.pontas.append((px, py, rede))
    return D, rects, max(alt_col)
