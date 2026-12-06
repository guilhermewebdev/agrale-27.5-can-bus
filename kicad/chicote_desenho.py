"""Desenha a folha Chicote com fios contínuos a partir de dados/chicote.json.

Layout: blocos lado a lado (frente → centro → motor → traseira). Em cada bloco, os componentes
ficam em cima, ligados por fios ao(s) conector(es) logo abaixo. De cada pino do conector desce um
fio até o canal de barramentos, onde cada circuito é uma linha horizontal com o nome da rede.
Fios cruzam sem se ligar; ligações só existem onde há ponto de junção.
"""
import math
import re

import gerar_kicad as g

G = 2.54
COR_RGB = {"BK": (0, 0, 0), "RD": (220, 0, 0), "YE": (200, 170, 0), "TQ": (0, 170, 190), "BU": (0, 60, 220),
           "BN": (140, 70, 0), "VT": (140, 40, 220), "GN": (0, 150, 40), "PK": (230, 60, 160), "OG": (240, 120, 0),
           "GY": (130, 130, 130), "WH": (180, 180, 180)}


def r127(v):
    return round(v / 1.27) * 1.27


def transformar(px, py, ang, rot, espelho):
    """Pino do símbolo (y para cima) -> deslocamento na folha (y para baixo) e direção para fora."""
    vx, vy = px, -py
    ox, oy = -math.cos(math.radians(ang)), math.sin(math.radians(ang))
    for _ in range((rot // 90) % 4):
        vx, vy = vy, -vx
        ox, oy = oy, -ox
    if espelho:  # o KiCad espelha depois de girar
        vx, ox = -vx, -ox
    return vx, vy, round(ox), round(oy)


class Folha:
    def __init__(self):
        self.simbolos, self.segs, self.textos, self.retangulos, self.nc, self.rotulos = [], [], [], [], [], []
        self.zonas = []   # molduras dos lugares na moto (x0, y0, x1, y1) em mm
        self.pontas = []  # (x, y, rede) de pinos de símbolos

    def fio(self, rede, cor, x1, y1, x2, y2):
        x1, y1, x2, y2 = map(r127, (x1, y1, x2, y2))
        if (x1, y1) != (x2, y2):
            assert x1 == x2 or y1 == y2, "fio não ortogonal"
            self.segs.append((rede, cor, x1, y1, x2, y2))


def caixa(nomes, valor):
    nome = "Caixa_" + re.sub(r"[^A-Za-z0-9]+", "_", valor).strip("_")
    if nome not in g.CUSTOM:
        g.CUSTOM[nome] = g.simbolo_custom(nome, "E", 17.78, [], nomes)
    return "Agrale:" + nome


ESCALA = 0.10  # células da grade (2,54 mm) por pixel da aba Refatoração do draw.io
FOLGA = 5  # células livres mínimas entre blocos (corredor para os fios)


def _pontos_graficos(no, out):
    if not isinstance(no, list) or not no:
        return
    if no[0] in ("pin", "property", "text"):
        return
    if no[0] in ("start", "end", "xy", "mid") and len(no) >= 3:
        out.append((float(no[1]), float(no[2])))
    if no[0] == "circle":
        c = next(x for x in no if isinstance(x, list) and x[0] == "center")
        r = float(next(x for x in no if isinstance(x, list) and x[0] == "radius")[1])
        out += [(float(c[1]) - r, float(c[2]) - r), (float(c[1]) + r, float(c[2]) + r)]
    for x in no[1:]:
        _pontos_graficos(x, out)


def modelo(lib, rot, esp):
    """Pinos (células relativas à origem), direção de saída, células ocupadas pelo corpo e ajuste para cair na grade."""
    defn = g.definicao(lib)
    pins = g.pinos_de(defn)
    tr = {n: transformar(px, py, a, rot, esp) for n, (px, py, a) in pins.items()}
    v0 = next(iter(tr.values()))
    off = tuple(round(((-v) % G) / 1.27) * 1.27 % G for v in v0[:2])
    pc = {}
    for n, (vx, vy, ox, oy) in tr.items():
        cx, cy = (vx + off[0]) / G, (vy + off[1]) / G
        assert abs(cx - round(cx)) < 1e-3 and abs(cy - round(cy)) < 1e-3, f"pinos fora da grade em {lib}"
        pc[n] = (round(cx), round(cy), ox, oy)
    pts = []
    _pontos_graficos(defn, pts)
    gp = [transformar(x, y, 0, rot, esp)[:2] for x, y in pts]
    x0 = min(p[0] for p in gp) + off[0]; x1 = max(p[0] for p in gp) + off[0]
    y0 = min(p[1] for p in gp) + off[1]; y1 = max(p[1] for p in gp) + off[1]
    corpo = {(x, y) for x in range(math.floor(x0 / G - 0.05), math.ceil(x1 / G + 0.05) + 1)
             for y in range(math.floor(y0 / G - 0.05), math.ceil(y1 / G + 0.05) + 1)
             if x0 - 0.3 <= x * G <= x1 + 0.3 and y0 - 0.3 <= y * G <= y1 + 0.3}
    linhas = {}  # trecho do pino entre a ponta e o corpo
    for n, (px, py, ox, oy) in pc.items():
        k = 1
        while (px - ox * k, py - oy * k) not in corpo and k < 4:
            linhas[(px - ox * k, py - oy * k)] = n; k += 1
    for n, (px, py, _, _) in pc.items():
        corpo.discard((px, py))
    todos = list(corpo) + [(p[0], p[1]) for p in pc.values()]
    caixa_ = (min(c[0] for c in todos), min(c[1] for c in todos), max(c[0] for c in todos), max(c[1] for c in todos))
    corpo_bb = (min(c[0] for c in corpo), min(c[1] for c in corpo), max(c[0] for c in corpo), max(c[1] for c in corpo))
    return dict(pinos=pc, corpo=corpo, linhas=linhas, off=off, caixa=caixa_, corpo_bb=corpo_bb)


def conector_lib(n):
    nome = f"Conector_{n:02d}"
    if nome not in g.CUSTOM:
        F_ = g.FONTE
        pins = [["pin", "passive", "line", ["at", "5.08", g.f2(-G * i), "180"], ["length", "2.54"], ["name", '"~"', F_],
                 ["number", g.q(i + 1), F_]] for i in range(n)]
        g.CUSTOM[nome] = ["symbol", g.q("Agrale:" + nome), ["pin_names", ["offset", "0"], "hide"], ["exclude_from_sim", "no"],
                          ["in_bom", "yes"], ["on_board", "yes"],
                          ["property", '"Reference"', '"X"', ["at", "0", "3.81", "0"], F_],
                          ["property", '"Value"', g.q(nome), ["at", "0", g.f2(-G * n - 1.27), "0"], F_],
                          ["property", '"Footprint"', '""', ["at", "0", "0", "0"], F_ + ["hide"]],
                          ["property", '"Datasheet"', '""', ["at", "0", "0", "0"], F_ + ["hide"]],
                          ["symbol", g.q(nome + "_0_1"), ["rectangle", ["start", "-2.54", "1.27"], ["end", "2.54", g.f2(-G * (n - 1) - 1.27)],
                                                          ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "none"]]]],
                          ["symbol", g.q(nome + "_1_1")] + pins]
    return "Agrale:" + nome


def larg_txt(t, tam=1.27):
    return math.ceil(len(t) * tam * 0.85 / G) + 1


class Bloco:
    """Bloco em coordenadas locais (células). Depois é transladado para a posição final."""

    def __init__(self, nome, bid):
        self.nome, self.bid = nome, bid
        self.sims = []  # dict(ref, lib, valor, rot, esp, c, m, ref_at, val_at)
        self.textos = []  # (x, y, texto, tam, negrito, just) em células (float)
        self.livres = set()  # células bloqueadas por texto
        self.pinos_dev = []  # (célula, dir, rede, tipo) tipo: "con", "direta", None
        self.pinos_con = {}  # (con, pino) -> (ponta, dir, canal)
        self.rotulos = []  # (rede, célula, ângulo)
        self.fios_fixos = []  # (rede, [células])
        self.reg = None  # (x0, y0, x1, y1)

    def caixa(self):
        xs = [self.reg[0], self.reg[2]] + [p[0][0] for p in self.pinos_con.values()]
        ys = [self.reg[1], self.reg[3]] + [p[0][1] for p in self.pinos_con.values()]
        return min(xs), min(ys), max(xs), max(ys)

    def mover(self, dx, dy):
        self.dx, self.dy = dx, dy


def _rede_alvo(alvo, rede_de, bloco):
    if not alvo:
        return None
    if alvo.startswith("="):
        return alvo[1:]
    c, p = alvo.split(".")
    return rede_de.get((c, int(p))) or f"_{bloco}_{alvo}"


def bloco_dispositivos(b, dados, rede_de, bid):
    B = Bloco(b["nome"], bid)
    D = b["saida"] == "D"
    saida = (1, 0) if D else (-1, 0)
    devs = []
    for d in b["componentes"]:
        lib = d.get("lib") or caixa(d["caixa"], d["valor"])
        rot, esp = d.get("rot", 0), d.get("espelho", False)
        if not D:
            esp = not esp
        m = modelo(lib, rot, esp)
        if "rot" not in d and len(m["pinos"]) == 2:
            # dois terminais: o "vivo" aponta para o conector, o de massa para o outro lado
            redes = {n: _rede_alvo(d["pinos"].get(n), rede_de, b["nome"]) for n in m["pinos"]}
            vivo = next((n for n in sorted(m["pinos"], reverse=True) if redes[n] and redes[n] != "GND"), None)
            if vivo:
                for r in (0, 90, 180, 270):
                    mm = modelo(lib, r, esp)
                    if tuple(mm["pinos"][vivo][2:]) == saida:
                        rot, m = r, mm
                        break
        devs.append((d, lib, rot, esp, m))
    nfios = sum(1 for d in b["componentes"] for v in d["pinos"].values() if v)
    vias = nfios + 3
    txt = {id(d): larg_txt(d["valor"]) for d in b["componentes"]}
    lx = max([-m["caixa"][0] for *_, m in devs] + [0])
    rx = max([max(m["caixa"][2], m["corpo_bb"][0] - 1 + txt[id(d)]) for d, *_, m in devs] + [0])
    if D:
        xd = 1 + 3 + lx
        xcon = xd + rx + vias + 1
    else:
        xcon = 2
        xd = xcon + 1 + vias + lx + 1
    # dispositivos empilhados, nome em cima de cada um
    y = 4
    for d, lib, rot, esp, m in devs:
        cb = m["corpo_bb"]
        topo = min(m["caixa"][1], cb[1] - 1)
        cy = y - topo + 1
        B.sims.append(dict(lib=lib, valor=d["valor"], rot=rot, esp=esp, c=(xd, cy), m=m, ref_at=None))
        tx, ty = xd + cb[0] - 0.3, cy + cb[1] - 0.6
        B.textos.append((tx, ty, d["valor"], 1.27, True, "left"))
        B.livres |= {(x, cy + cb[1] - 1) for x in range(xd + cb[0] - 1, xd + cb[0] + txt[id(d)])}
        for n, (px, py, ox, oy) in m["pinos"].items():
            alvo = d["pinos"].get(n)
            cel = (xd + px, cy + py)
            rede = _rede_alvo(alvo, rede_de, b["nome"])
            if not alvo:
                B.pinos_dev.append((cel, (ox, oy), None, None))
            elif alvo.startswith("="):
                B.pinos_dev.append((cel, (ox, oy), rede, "direta"))
            else:
                c, p = alvo.split(".")
                B.pinos_dev.append((cel, (ox, oy), rede, (c, int(p))))
        y = cy + m["caixa"][3] + 4
    fundo = y
    # conectores
    yc = 5
    for c in b["conectores"]:
        n = dados["conectores"][c]["pinos"]
        alvo_y = [cel[1] - (t[1] - 1) for (cel, _, _, t) in B.pinos_dev if isinstance(t, tuple) and t[0] == c]
        if alvo_y:
            yc = max(yc, round(sum(alvo_y) / len(alvo_y)))
        lib = conector_lib(n)
        m = modelo(lib, 0, not D)
        B.sims.append(dict(lib=lib, valor=dados["conectores"][c]["descricao"], rot=0, esp=not D, c=(xcon, yc), m=m,
                           ref=c, ref_at=(xcon - 1, yc - 1.5, "left"), mostrar_valor=False))
        B.livres |= {(x, yc - 2) for x in range(xcon - 1, xcon + larg_txt(c))}
        for p, (px, py, ox, oy) in m["pinos"].items():
            ponta = (xcon + px, yc + py)
            canal = [(xcon + x, yc + py) for x in (-1, 0, 1)]
            B.pinos_con[(c, int(p))] = (ponta, (ox, oy), canal)
            rede = rede_de.get((c, int(p)))
            if dados["conectores"][c].get("direto") and rede:
                # o dispositivo encaixa direto na caixa: sem fio de chicote, só o rótulo da rede da placa
                fim = (ponta[0] + 3 * ox, ponta[1] + 3 * oy)
                B.fios_fixos.append((rede, [ponta, fim]))
                B.rotulos.append((rede, fim, 0 if ox > 0 else 180))
        yc += n + 4
    fundo = max(fundo, yc - 2)
    extra = 4 if any(dados["conectores"][c].get("direto") for c in b["conectores"]) else 0
    if D:
        x1 = xcon + 1 + extra if b["conectores"] else xd + rx + 2
        B.reg = (0, 0, x1, fundo)
    else:
        x0 = xcon - 1 - extra if b["conectores"] else xd - lx - 2
        B.reg = (x0, 0, xd + rx + 3, fundo)
    B.textos.append((B.reg[0] + 0.3, 1.2, b["nome"], 1.778, True, "left"))
    B.livres |= {(x, y_) for x in range(B.reg[0], B.reg[0] + larg_txt(b["nome"], 1.778) + 1) for y_ in (0, 1, 2)}
    pendencias_no_bloco(B, b)
    return B


VERMELHO = (200, 0, 0)
CAIXAS = {}   # conector da caixa (PCB) -> "traseira"/"frente": definido em desenhar()


def pendencias_no_bloco(B, b):
    """Pendências do bloco em vermelho, numa faixa acrescentada embaixo da região (o roteador desvia do texto)."""
    import textwrap
    if not b.get("pendencias"):
        return
    x0, y0, x1, y1 = B.reg
    largura = max(int((x1 - x0 - 2) * G / (1.27 * 0.85)), 12)   # cabe na largura do bloco (não empurra os pinos)
    linhas = []
    for t in b["pendencias"]:
        linhas += textwrap.wrap("PENDÊNCIA: " + t, largura)
    y = y1 + 1
    for i, l in enumerate(linhas):
        B.textos.append((x0 + 0.3, y + i + 0.45, l, 1.27, True, "left", VERMELHO))
        B.livres |= {(x, y + i) for x in range(x0, min(x1, x0 + larg_txt(l)) + 1)}
    B.reg = (x0, y0, x1, y + len(linhas))


def plugue(j):
    """Referência do plugue do chicote que encaixa no conector J<n> de uma caixa (PCB)."""
    return "P" + j[1:] if j[:1] == "J" and j[1:].isdigit() else j


def bloco_pcb(b, dados, rede_de, globais, bid):
    B = Bloco(b["nome"], bid)
    # conector maior embaixo (saída para baixo); os outros à esquerda (saída para a esquerda)
    cons = list(b["conectores"])
    baixo = max(cons, key=lambda j: dados["conectores"][j]["pinos"])
    y = 5
    for j in [x for x in cons if x != baixo]:
        n = dados["conectores"][j]["pinos"]
        lib = conector_lib(n); m = modelo(lib, 0, True)
        B.sims.append(dict(lib=lib, valor="", rot=0, esp=True, c=(4, y), m=m, ref=plugue(j), ref_at=(3, y - 1.5, "left"), mostrar_valor=False))
        for p, (px, py, ox, oy) in m["pinos"].items():
            ponta = (4 + px, y + py)
            B.pinos_con[(j, int(p))] = (ponta, (ox, oy), [])
            rede = rede_de.get((j, int(p)))
            if rede:
                B.fios_fixos.append((rede, [ponta, (7, ponta[1])]))
                B.rotulos.append((rede, (7, ponta[1]), 0))
        y += n + 4
    n1 = dados["conectores"][baixo]["pinos"]
    lib1 = conector_lib(n1); m1 = modelo(lib1, 270, False)
    yb = y + 12
    B.sims.append(dict(lib=lib1, valor="", rot=270, esp=False, c=(5 + n1, yb), m=m1, ref=plugue(baixo), ref_at=(6 + n1 + 1, yb + 0.3, "left"), mostrar_valor=False))
    for p, (px, py, ox, oy) in m1["pinos"].items():
        ponta = (5 + n1 + px, yb + py)
        B.pinos_con[(baixo, int(p))] = (ponta, (ox, oy), [])
        rede = rede_de.get((baixo, int(p)))
        if rede:
            B.fios_fixos.append((rede, [ponta, (ponta[0], yb - 3)]))
            B.rotulos.append((rede, (ponta[0], yb - 3), 90))
    B.reg = (3, 0, 6 + n1 + 1 + larg_txt(plugue(baixo)) + 1, yb + 1)
    B.textos.append((3.3, 1.2, b["nome"], 1.778, True, "left"))
    ps = sorted(cons, key=lambda j: int(j[1:]) if j[1:].isdigit() else 0)
    B.textos.append((3.3, y - 1, f"{'/'.join(plugue(j) for j in ps)} = plugues do chicote que encaixam\nem {'/'.join(ps)} da placa", 1.27, False, "left"))
    return B


def desenhar(dados, globais):
    global CAIXAS
    CAIXAS = {k: c["caixa"] for k, c in dados["conectores"].items() if c.get("caixa")}
    diretos = {k for k, c in dados["conectores"].items() if c.get("direto")}
    import roteador as rt
    rede_de = {}
    for nome, r in dados["redes"].items():
        for c, p in r["pinos"]:
            rede_de[(c, p)] = nome
    cor_de = {n: r["cor"] for n, r in dados["redes"].items()}
    blocos = []
    for i, b in enumerate(dados["blocos"]):
        blocos.append(bloco_pcb(b, dados, rede_de, globais, i) if b["saida"] == "PCB" else bloco_dispositivos(b, dados, rede_de, i))
    # posição: coordenadas do draw.io em escala; depois afasta blocos que se sobrepõem
    px0 = min(b["pos"][0] for b in dados["blocos"]); py0 = min(b["pos"][1] for b in dados["blocos"])
    pos = [[round((b["pos"][0] - px0) * ESCALA), round((b["pos"][1] - py0) * ESCALA)] for b in dados["blocos"]]

    def cx(i):
        x0, y0, x1, y1 = blocos[i].caixa()
        return x0 + pos[i][0] - FOLGA, y0 + pos[i][1] - FOLGA, x1 + pos[i][0] + FOLGA, y1 + pos[i][1] + FOLGA
    zonas = dados.get("zonas") if all("zona" in b for b in dados["blocos"]) else None
    if zonas:
        # lugar na moto: uma faixa por zona, da frente (esquerda) para a rabeta (direita); dentro da zona, colunas de
        # blocos na ordem vertical do draw.io, cada coluna até ALTURA_ZONA células
        ALTURA_ZONA, TITULO_Z, GAP_Z = 150, 5, 6
        x = 0
        for chave, _ in zonas:
            membros = sorted((i for i, b in enumerate(dados["blocos"]) if b["zona"] == chave),
                             key=lambda i: (dados["blocos"][i]["pos"][1], dados["blocos"][i]["pos"][0]))
            if not membros:
                continue
            col_x, col_w, y = x, 0, TITULO_Z
            for i in membros:
                x0, y0, x1, y1 = blocos[i].caixa()
                w, h = x1 - x0 + 2 * FOLGA, y1 - y0 + 2 * FOLGA
                if y > TITULO_Z and y + h > ALTURA_ZONA:      # coluna cheia: começa outra ao lado
                    col_x, col_w, y = col_x + col_w, 0, TITULO_Z
                pos[i] = [col_x - x0 + FOLGA, y - y0 + FOLGA]
                col_w, y = max(col_w, w), y + h
            x = col_x + col_w + GAP_Z
    for _ in range(2000):
        mexeu = False
        for i in range(len(blocos)):
            for j in range(i + 1, len(blocos)):
                a, c = cx(i), cx(j)
                ox = min(a[2], c[2]) - max(a[0], c[0]); oy = min(a[3], c[3]) - max(a[1], c[1])
                if ox <= 0 or oy <= 0:
                    continue
                mexeu = True
                if ox < oy:
                    s = 1 if (c[0] + c[2]) >= (a[0] + a[2]) else -1
                    pos[j][0] += s * (ox // 2 + 1); pos[i][0] -= s * (ox - ox // 2)
                else:
                    s = 1 if (c[1] + c[3]) >= (a[1] + a[3]) else -1
                    pos[j][1] += s * (oy // 2 + 1); pos[i][1] -= s * (oy - oy // 2)
        if not mexeu:
            break
    assert not mexeu, "não consegui separar os blocos"
    mx = min(cx(i)[0] for i in range(len(blocos))); my = min(cx(i)[1] for i in range(len(blocos)))
    MARG = 8
    for i in range(len(blocos)):
        pos[i][0] += MARG - mx; pos[i][1] += MARG + 6 - my
    W = max(cx(i)[2] for i in range(len(blocos))) + MARG
    H = max(cx(i)[3] for i in range(len(blocos))) + MARG
    # ---------------------------------------------------------------- grade
    Gd = rt.Grade(W, H)
    F = Folha()
    for x_ in range(W):                   # margem da folha: os fios não passam por cima da moldura do KiCad
        for y_ in list(range(0, 5)) + list(range(H - 3, H)):
            Gd.bloq.add((x_, y_))
    for y_ in range(H):
        for x_ in list(range(0, 4)) + list(range(W - 4, W)):
            Gd.bloq.add((x_, y_))
    if zonas:                             # moldura e título de cada zona (o título fica fora do caminho dos fios)
        for chave, titulo in zonas:
            ms = [i for i, b in enumerate(dados["blocos"]) if b["zona"] == chave]
            if not ms:
                continue
            zx0 = min(cx(i)[0] for i in ms) + 1; zy0 = min(cx(i)[1] for i in ms) - 4
            zx1 = max(cx(i)[2] for i in ms) - 1; zy1 = max(cx(i)[3] for i in ms)
            F.zonas.append((zx0 * G, zy0 * G, zx1 * G, zy1 * G))
            F.textos.append(((zx0 + 0.5) * G, (zy0 + 2.5) * G, titulo, 2.54, True, "left", (30, 90, 160)))
            for tx in range(int(zx0), int(zx0 + len(titulo) * 1.1 + 2)):
                for ty in range(int(zy0), int(zy0 + 4)):
                    Gd.bloq.add((tx, ty))
    T = lambda i, c: (c[0] + pos[i][0], c[1] + pos[i][1])
    pinos_con, pinos_dev = {}, []
    nref = 0
    for i, B in enumerate(blocos):
        x0, y0, x1, y1 = B.reg
        Gd.bloquear(x0 + pos[i][0], y0 + pos[i][1], x1 + pos[i][0], y1 + pos[i][1], regiao=i)
        F.retangulos.append(((x0 + pos[i][0] - 0.5) * G, (y0 + pos[i][1] - 0.5) * G, (x1 + pos[i][0] + 0.5) * G, (y1 + pos[i][1] + 0.5) * G))
        for c in B.livres:
            Gd.bloq.add(T(i, c))
        for txt in B.textos:
            tx, ty = txt[:2]
            F.textos.append(((tx + pos[i][0]) * G, (ty + pos[i][1]) * G) + tuple(txt[2:]))
        for s in B.sims:
            m = s["m"]
            ox, oy = T(i, s["c"])
            for c in m["corpo"]:
                Gd.bloq.add((ox + c[0], oy + c[1]))
            for c in m["linhas"]:
                Gd.bloq.add((ox + c[0], oy + c[1]))
            if "ref" not in s:
                nref += 1; s["ref"] = f"E{nref}"
            ref = plugue(s["ref"])
            ra = s["ref_at"]
            va = s.get("val_at")
            F.simbolos.append(dict(ref=ref, lib=s["lib"], valor=s["valor"], x=ox * G + m["off"][0], y=oy * G + m["off"][1], rot=s["rot"],
                                   espelho=s["esp"], pinos=list(m["pinos"]),
                                   ref_at=None if ra is None else ((ra[0] + pos[i][0]) * G, (ra[1] + pos[i][1]) * G, ra[2]),
                                   mostrar_valor=s.get("mostrar_valor", False)))
        for (cel, d, rede, tipo) in B.pinos_dev:
            pinos_dev.append((i, T(i, cel), d, rede, tipo))
        for k, (ponta, d, canal) in B.pinos_con.items():
            pinos_con[k] = (i, T(i, ponta), d, [T(i, c) for c in canal])
        for rede, cam in B.fios_fixos:
            cam = [T(i, c) for c in cam]
            cel = [cam[0]]
            dx = (cam[1][0] > cam[0][0]) - (cam[1][0] < cam[0][0]); dy = (cam[1][1] > cam[0][1]) - (cam[1][1] < cam[0][1])
            while cel[-1] != cam[1]:
                cel.append((cel[-1][0] + dx, cel[-1][1] + dy))
            for c in cel:
                Gd.bloq.discard(c)
            Gd.marcar(cel, rede)
            F.fio(rede, cor_de.get(rede, "BK"), cam[0][0] * G, cam[0][1] * G, cam[1][0] * G, cam[1][1] * G)
        for rede, c, ang in B.rotulos:
            c = T(i, c)
            F.rotulos.append((rede, c[0] * G, c[1] * G, rede in globais, ang))
    # canais dos conectores e pontas
    usados = {}
    for (i, cel, d, rede, tipo) in pinos_dev:
        if tipo not in (None, "direta"):
            usados.setdefault(tipo, rede)
    for k, (i, ponta, d, canal) in pinos_con.items():
        rede = rede_de.get(k) or usados.get(k)
        for c in canal:
            Gd.canal[c] = (rede, "h" if d[0] else "v")
        if rede:
            Gd.no[ponta] = rede
        F.pontas.append((ponta[0] * G, ponta[1] * G, rede))
        if rede is None:
            F.nc.append((ponta[0] * G, ponta[1] * G))
    for (i, cel, d, rede, tipo) in pinos_dev:
        F.pontas.append((cel[0] * G, cel[1] * G, rede))
        if rede is None:
            F.nc.append((cel[0] * G, cel[1] * G))
        else:
            Gd.no[cel] = rede
    Gd.preparar()
    caminhos = []

    def guardar(rede, cam):
        Gd.marcar(cam, rede)
        caminhos.append((rede, cam))
    # ---------------------------------------------------------------- fase 1: dentro dos blocos
    import random
    grupos = {}
    for (i, cel, d, rede, tipo) in pinos_dev:
        if tipo not in (None, "direta"):
            grupos.setdefault(tipo, []).append((cel, d))
    por_bloco = {}
    for k in grupos:
        por_bloco.setdefault(pinos_con[k][0], []).append(k)
    for i, ks in sorted(por_bloco.items()):
        est = Gd.salvar()
        ordens = [sorted(ks, key=lambda k: (pinos_con[k][1][1], k)), sorted(ks, key=lambda k: (-pinos_con[k][1][1], k))]
        rnd = random.Random(i)
        for _ in range(60):
            o = list(ks); rnd.shuffle(o); ordens.append(o)
        for o in ordens:
            Gd.restaurar(est)
            novos = []
            try:
                for k in o:
                    _, ponta, d, canal = pinos_con[k]
                    rede = rede_de.get(k) or usados[k]
                    alvos = {ponta: d}
                    for cel, dd in sorted(grupos[k], key=lambda t: abs(t[0][0] - ponta[0]) + abs(t[0][1] - ponta[1])):
                        cam = Gd.rotear(rede, cel, dd, alvos, {i})
                        Gd.marcar(cam, rede); novos.append((rede, cam))
                        for c in cam[1:-1]:
                            alvos.setdefault(c, None)
                break
            except rt.SemRota:
                continue
        else:
            raise rt.SemRota(f"bloco {blocos[i].nome}: não consegui ligar os componentes ao conector")
        caminhos.extend(novos)
    # ---------------------------------------------------------------- fase 2: chicote entre blocos
    terms = {}
    vistos = set()
    for k, (i, ponta, d, canal) in sorted(pinos_con.items(), key=lambda kv: (kv[0][0] in diretos, kv[0])):
        if k in rede_de:
            if k[0] in diretos:
                continue                      # encaixe direto na caixa: ligado pela placa (rótulo global)
            cx = CAIXAS.get(k[0])
            if cx and (rede_de[k], cx) in vistos:
                continue                      # outro pino da mesma caixa na mesma rede: a placa já liga
            if cx:
                vistos.add((rede_de[k], cx))
            terms.setdefault(rede_de[k], []).append((ponta, d, None, bool(cx)))
    for (i, cel, d, rede, tipo) in pinos_dev:
        if tipo == "direta":
            terms.setdefault(rede, []).append((cel, d, i, False))
    # pontas únicas (rede que só tem um pino nesta folha, ex.: SW_ALERTA reservado no J2) primeiro: o toco reto até o
    # rótulo global não tem desvio, então reserva o lugar antes das redes que podem contornar
    ordem = sorted(terms, key=lambda r: (len(terms[r]) >= 2, -len(terms[r])))
    # ordem gulosa (redes com mais pontas primeiro); se uma rede ficar sem caminho, ela passa para a frente e tenta de novo
    est2, n_cam, n_rot = Gd.salvar(), len(caminhos), len(F.rotulos)
    for _tentativa in range(len(ordem)):
        try:
            _fase2(ordem, terms, globais, guardar, Gd, F)
            break
        except rt.SemRota as e:
            falhou = str(e).split(":")[0]
            if falhou not in ordem or ordem[0] == falhou:
                raise
            Gd.restaurar(est2); del caminhos[n_cam:]; del F.rotulos[n_rot:]
            ordem.remove(falhou); ordem.insert(0, falhou)
    else:
        raise rt.SemRota("chicote: nenhuma ordem de redes fechou")
    for rede, cam in caminhos:
        ini = cam[0]
        for a, b, c in zip(cam, cam[1:], cam[2:] + [None]):
            if c is None or (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
                F.fio(rede, cor_de.get(rede, "BK"), ini[0] * G, ini[1] * G, b[0] * G, b[1] * G)
                ini = b
    return F, H * G, W * G, H * G + 75



def _fase2(ordem, terms, globais, guardar, Gd, F):
    """Fase 2 do desenho do chicote: liga as pontas de cada rede entre os blocos, na ordem dada."""
    for rede in ordem:
        ts = terms[rede]
        if len(ts) < 2:
            if ts and rede in globais:
                # único ponto da rede nesta folha (o resto está na placa, por um conector cujo plugue não é desenhado
                # aqui, como o J7 do farol): sem o rótulo global o pino ficaria solto
                ponta, d = ts[0][0], ts[0][1]
                cam = [(ponta[0] + k * d[0], ponta[1] + k * d[1]) for k in range(4)]
                guardar(rede, cam)
                # ponta reservada: um fio de outra rede cruzando ali encostaria na ponta do toco (curto)
                Gd.bloq.add(cam[-1])
                F.rotulos.append((rede, cam[-1][0] * G, cam[-1][1] * G, True, 0 if d[0] > 0 else 180))
            continue
        ok = {None} | {t[2] for t in ts if t[2] is not None}
        ts = sorted(ts, key=lambda t: not t[3])
        alvos = {ts[0][0]: (-ts[0][1][0], -ts[0][1][1])}
        resto = ts[1:]
        while resto:
            resto.sort(key=lambda t: min(abs(t[0][0] - a[0]) + abs(t[0][1] - a[1]) for a in alvos))
            t = resto.pop(0)
            cam = Gd.rotear(rede, t[0], t[1], alvos, ok)
            guardar(rede, cam)
            alvos[t[0]] = (-t[1][0], -t[1][1])
            for c in cam[1:-1]:
                alvos.setdefault(c, None)

def validar(F):
    """Nenhum fio de uma rede pode encostar em fio ou pino de outra."""
    def no_seg(px, py, s):
        _, _, x1, y1, x2, y2 = s
        return min(x1, x2) - 1e-6 <= px <= max(x1, x2) + 1e-6 and min(y1, y2) - 1e-6 <= py <= max(y1, y2) + 1e-6 \
            and (abs(x1 - x2) < 1e-6 and abs(px - x1) < 1e-6 or abs(y1 - y2) < 1e-6 and abs(py - y1) < 1e-6)
    erros = []
    S = F.segs
    for i, a in enumerate(S):
        for b in S[i + 1:]:
            if a[0] == b[0]:
                continue
            for (px, py) in ((a[2], a[3]), (a[4], a[5])):
                if no_seg(px, py, b):
                    erros.append((a[0], b[0], px, py))
            for (px, py) in ((b[2], b[3]), (b[4], b[5])):
                if no_seg(px, py, a):
                    erros.append((b[0], a[0], px, py))
            # sobreposição colinear
            if a[2] == a[4] == b[2] == b[4]:
                if max(min(a[3], a[5]), min(b[3], b[5])) < min(max(a[3], a[5]), max(b[3], b[5])):
                    erros.append((a[0], b[0], a[2], "colinear V"))
            if a[3] == a[5] == b[3] == b[5]:
                if max(min(a[2], a[4]), min(b[2], b[4])) < min(max(a[2], a[4]), max(b[2], b[4])):
                    erros.append((a[0], b[0], a[3], "colinear H"))
    for px, py, rede in F.pontas:
        for s in S:
            if s[0] != rede and no_seg(px, py, s):
                erros.append(("pino", rede, s[0], px, py))
    return erros


def dividir_em_T(F):
    """O KiCad só liga fios ponta com ponta: divide cada fio nos pontos onde outro fio da mesma rede termina."""
    por_rede = {}
    for s in F.segs:
        por_rede.setdefault(s[0], []).append(s)
    novos = []
    for rede, S in por_rede.items():
        pts = {(s[2], s[3]) for s in S} | {(s[4], s[5]) for s in S}
        vistos = set()
        for (_, cor, x1, y1, x2, y2) in S:
            if x1 == x2:
                cortes = sorted({y1, y2} | {py for (px, py) in pts if px == x1 and min(y1, y2) < py < max(y1, y2)})
                partes = [(x1, a, x1, b) for a, b in zip(cortes, cortes[1:])]
            else:
                cortes = sorted({x1, x2} | {px for (px, py) in pts if py == y1 and min(x1, x2) < px < max(x1, x2)})
                partes = [(a, y1, b, y1) for a, b in zip(cortes, cortes[1:])]
            for pt in partes:
                if pt not in vistos:
                    vistos.add(pt); novos.append((rede, cor) + pt)
    F.segs = novos


def juncoes(F):
    pts = []
    por_rede = {}
    for s in F.segs:
        por_rede.setdefault(s[0], []).append(s)
    for rede, S in por_rede.items():
        cand = {(s[2], s[3]) for s in S} | {(s[4], s[5]) for s in S}
        for (px, py) in cand:
            n = 0
            for s in S:
                ends = {(s[2], s[3]), (s[4], s[5])}
                if (px, py) in ends:
                    n += 1
                elif (s[2] == s[4] == px and min(s[3], s[5]) < py < max(s[3], s[5])) or \
                        (s[3] == s[5] == py and min(s[2], s[4]) < px < max(s[2], s[4])):
                    n += 2
            if n >= 3:
                pts.append((px, py))
    return pts


def emitir(F, raiz, folha_uuid, largura, altura, extras):
    q, f2, U, FONTE = g.q, g.f2, g.U, g.FONTE
    caminho = f"/{raiz}/{folha_uuid}"
    usados, corpo = {}, []
    dividir_em_T(F)
    for s in F.simbolos:
        defn = g.definicao(s["lib"]); usados[s["lib"]] = defn
        ra = s.get("ref_at")
        rx, ry, rj = ra if ra else (s["x"], s["y"], "left")
        props = [["property", '"Reference"', q(s["ref"]), ["at", f2(rx), f2(ry), "90" if s["rot"] in (90, 270) else "0"],
                  ["effects", ["font", ["size", "1.27", "1.27"], "bold"], ["justify", rj]] + ([] if ra else ["hide"])],
                 ["property", '"Value"', q(s["valor"]), ["at", f2(s["x"]), f2(s["y"]), "0"], FONTE + ["hide"]],
                 ["property", '"Footprint"', '""', ["at", f2(s["x"]), f2(s["y"]), "0"], FONTE + ["hide"]],
                 ["property", '"Datasheet"', '""', ["at", f2(s["x"]), f2(s["y"]), "0"], FONTE + ["hide"]]]
        sim = ["symbol", ["lib_id", q(s["lib"])], ["at", f2(s["x"]), f2(s["y"]), str(s["rot"])]]
        if s["espelho"]:
            sim.append(["mirror", "y"])
        sim += [["unit", "1"], ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "no"], ["dnp", "no"],
                ["uuid", U("ch", s["ref"])]] + props + [["pin", q(n), ["uuid", U("chp", s["ref"], n)]] for n in s["pinos"]] + \
               [["instances", ["project", q(g.PROJETO), ["path", q(caminho), ["reference", q(s["ref"])], ["unit", "1"]]]]]
        corpo.append(sim)
    for i, (rede, cor, x1, y1, x2, y2) in enumerate(F.segs):
        r, gg, bb = COR_RGB.get(cor[:2], (0, 0, 0))  # cor base (a listra fica na tabela de fios)
        corpo.append(["wire", ["pts", ["xy", f2(x1), f2(y1)], ["xy", f2(x2), f2(y2)]],
                      ["stroke", ["width", "0.3"], ["type", "dash" if rede == "GND" else "default"], ["color", str(r), str(gg), str(bb), "1"]], ["uuid", U("chw", i)]])
    for i, (x, y) in enumerate(juncoes(F)):
        corpo.append(["junction", ["at", f2(x), f2(y)], ["diameter", "0"], ["color", "0", "0", "0", "0"], ["uuid", U("chj", i)]])
    for i, (x, y) in enumerate(F.nc):
        corpo.append(["no_connect", ["at", f2(x), f2(y)], ["uuid", U("chn", i)]])
    for i, rot in enumerate(F.rotulos):
        rede, x, y, glob = rot[:4]
        ang = rot[4] if len(rot) > 4 else 180
        just = "left" if ang in (0, 90) else "right"
        if glob:
            corpo.append(["global_label", q(rede), ["shape", "passive"], ["at", f2(x), f2(y), str(ang)], ["fields_autoplaced", "yes"],
                          FONTE + [["justify", just]], ["uuid", U("chg", rede, i)],
                          ["property", '"Intersheetrefs"', '"${INTERSHEET_REFS}"', ["at", f2(x), f2(y), "0"], FONTE + [["justify", just], "hide"]]])
        else:
            corpo.append(["label", q(rede), ["at", f2(x), f2(y), str(ang)], ["fields_autoplaced", "yes"],
                          FONTE + [["justify", just, "bottom"]], ["uuid", U("chl", rede, i)]])
    for i, (x1, y1, x2, y2) in enumerate(F.retangulos):
        corpo.append(["rectangle", ["start", f2(x1), f2(y1)], ["end", f2(x2), f2(y2)],
                      ["stroke", ["width", "0.2"], ["type", "dash"], ["color", "90", "90", "90", "1"]], ["fill", ["type", "none"]], ["uuid", U("chr", i)]])
    for i, (x1, y1, x2, y2) in enumerate(F.zonas):
        corpo.append(["rectangle", ["start", f2(x1), f2(y1)], ["end", f2(x2), f2(y2)],
                      ["stroke", ["width", "0.5"], ["type", "solid"], ["color", "30", "90", "160", "1"]],
                      ["fill", ["type", "color"], ["color", "30", "90", "160", "0.04"]], ["uuid", U("chz", i)]])
    for i, tx in enumerate(F.textos + extras):
        x, y, t, tam, neg = tx[:5]
        just = tx[5] if len(tx) > 5 else "left"
        cor = [["color", *map(str, tx[6]), "1"]] if len(tx) > 6 else []
        corpo.append(["text", q(t), ["exclude_from_sim", "no"], ["at", f2(x), f2(y), "0"],
                      ["effects", ["font", ["size", f2(tam), f2(tam)]] + (["bold"] if neg else []) + cor, ["justify", just, "top" if "\n" in t else "bottom"]],
                      ["uuid", U("cht", i, t[:30])]])
    return ["kicad_sch", ["version", "20231120"], ["generator", '"eeschema"'], ["generator_version", '"8.0"'],
            ["uuid", folha_uuid], ["paper", '"User"', f2(largura), f2(altura)],
            ["title_block", ["title", '"Chicote — fios contínuos"'], ["company", '"Agrale"'],
             ["comment", "1", '"Gerado por kicad/gerar_kicad.py a partir de dados/chicote.json — não editar à mão"']],
            ["lib_symbols"] + list(usados.values())] + corpo
