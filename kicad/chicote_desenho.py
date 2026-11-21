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
    if espelho:
        vx, ox = -vx, -ox
    for _ in range((rot // 90) % 4):
        vx, vy = vy, -vx
        ox, oy = oy, -ox
    return vx, vy, round(ox), round(oy)


class Folha:
    def __init__(self):
        self.simbolos, self.segs, self.textos, self.retangulos, self.nc, self.rotulos = [], [], [], [], [], []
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


def desenhar(dados, globais):
    F = Folha()
    rede_de = {}
    for nome, r in dados["redes"].items():
        for c, p in r["pinos"]:
            rede_de[(c, p)] = nome
    cor_de = {n: r["cor"] for n, r in dados["redes"].items()}
    nref = 0
    gotas = {}  # rede -> [x das descidas]
    pend_desc = []  # (rede, x, y) descidas a completar até o barramento
    x0, topo = 25.4, 40.64
    regioes = []
    rodape = 0
    for b in dados["blocos"]:
        # ---------------- componentes (empilhados)
        y = topo + 7.62
        rotas = []  # (y_linha, x_inicio, alvo, rede)
        wtxt = max([len(d["valor"]) for d in b["componentes"]] + [0]) * 1.2
        comp_x = r127(x0 + wtxt + 7.62)
        max_dir = comp_x
        for d in b["componentes"]:
            nref += 1
            lib = d.get("lib") or caixa(d["caixa"], d["valor"])
            defn = g.definicao(lib)
            pins = g.pinos_de(defn)
            rot, esp = d.get("rot", 0), d.get("espelho", False)
            tr = {n: transformar(px, py, a, rot, esp) for n, (px, py, a) in pins.items()}
            ys = [v[1] for v in tr.values()]
            cima = min(ys) - (G if any(v[3] == -1 for v in tr.values()) else 0)
            baixo = max(ys) + (G if any(v[3] == 1 for v in tr.values()) else 0)
            sy = r127(y + 2.54 - cima)
            ref = f"E{nref}"
            F.simbolos.append(dict(ref=ref, lib=lib, valor=d["valor"], x=comp_x, y=sy, rot=rot, espelho=esp,
                                   pinos=list(pins), tx=comp_x - 5.08, ty=sy + 0.635, mostrar_ref=False))
            for n, (dx, dy, ox, oy) in tr.items():
                tx, ty = r127(comp_x + dx), r127(sy + dy)
                alvo = d["pinos"].get(n)
                rede = None
                if alvo:
                    rede = alvo[1:] if alvo.startswith("=") else rede_de.get(tuple([alvo.split(".")[0], int(alvo.split(".")[1])]))
                    rede = rede or f"_{b['nome']}_{alvo}"
                F.pontas.append((tx, ty, rede))
                if not alvo:
                    F.nc.append((tx, ty)); continue
                assert ox != -1, f"pino para a esquerda em {d['valor']}"
                sx, sy2 = tx + G * ox, ty + G * oy
                if (sx, sy2) != (tx, ty):
                    F.fio(rede, cor_de.get(rede, "BK"), tx, ty, sx, sy2)
                rotas.append((r127(sy2), r127(sx), alvo, rede))
                max_dir = max(max_dir, sx)
            y = sy + baixo + 7.62
        # ---------------- vias verticais (pinos mais altos à direita)
        nl = len(rotas)
        lane0 = r127(max_dir + 5.08)
        rotas.sort(key=lambda r: r[0])
        lanes = {}
        for i, rt in enumerate(rotas):
            lanes[i] = lane0 + G * (nl - 1 - i)
        # ---------------- conectores
        pinos_con = []  # (conector, pino, y)
        yc = max(y, topo + 7.62) + 2.54
        con_info = []
        for c in b["conectores"]:
            n = dados["conectores"][c]["pinos"]
            con_info.append((c, n, yc))
            for p in range(1, n + 1):
                pinos_con.append((c, p, yc + G * (p - 1)))
            yc += G * n + 7.62
        N = len(pinos_con)
        xj0 = lane0 + G * nl + G * (2 if nl else 0)
        xj = {(c, p): xj0 + G * i for i, (c, p, _) in enumerate(pinos_con)}
        xt = xj0 + G * N + G
        xc = xt + 5.08
        ylin = {(c, p): yy for c, p, yy in pinos_con}
        for c, n, yc0 in con_info:
            ref = {"J1": "P1", "J2": "P2"}.get(c, c)
            desc = dados["conectores"][c]["descricao"]
            if c in ("J1", "J2"):
                desc = f"Plugue do {c} da PCB"
            # Conn_01xN: pino 1 no topo, passo 2,54
            lib_c = f"Connector_Generic:Conn_01x{n:02d}"
            off = g.pinos_de(g.definicao(lib_c))["1"][1]  # y do pino 1 no símbolo (y para cima)
            F.simbolos.append(dict(ref=ref, lib=lib_c, valor=desc, x=xc, y=r127(yc0 + off),
                                   rot=0, espelho=False, pinos=[str(p) for p in range(1, n + 1)],
                                   tx=xc + 3.81, ty=yc0 - 1.27, mostrar_ref=True))
        # rotas dos componentes
        for i, (ys, xs, alvo, rede) in enumerate(rotas):
            lx = lanes[i]
            cor = cor_de.get(rede, "BK")
            F.fio(rede, cor, xs, ys, lx, ys)
            if alvo.startswith("="):
                pend_desc.append((rede, lx, ys)); gotas.setdefault(rede, []).append(lx)
            else:
                c, p = alvo.split(".")
                key = (c, int(p))
                F.fio(rede, cor, lx, ys, lx, ylin[key])
                F.fio(rede, cor, lx, ylin[key], xj[key], ylin[key])
        # pinos dos conectores: trecho até a ponta + descida ao barramento
        usados_por_comp = {tuple([a.split(".")[0], int(a.split(".")[1])]) for (_, _, a, _) in rotas if not a.startswith("=")}
        for c, p, yy in pinos_con:
            rede = rede_de.get((c, p))
            if rede is None and (c, p) not in usados_por_comp:
                F.nc.append((xt, yy)); F.pontas.append((xt, yy, None)); continue
            if rede is None:
                rede = next(r for (_, _, a, r) in rotas if a == f"{c}.{p}")
            F.pontas.append((xt, yy, rede))
            F.fio(rede, cor_de.get(rede, "BK"), xj[(c, p)], yy, xt, yy)
            if (c, p) in [(cc, pp) for cc, pp in rede_de if rede_de[(cc, pp)] == rede]:
                pend_desc.append((rede, xj[(c, p)], yy)); gotas.setdefault(rede, []).append(xj[(c, p)])
        larg_txt = max([len(dados["conectores"][c]["descricao"]) for c in b["conectores"]] + [len(b["nome"]), 12]) * 1.05
        fim = xc + 5.08 + larg_txt
        rodape = max(rodape, yc, y)
        F.textos.append((x0, topo + 2.54, b["nome"], 1.778, True))
        regioes.append((b["regiao"], x0 - 2.54, fim))
        x0 = r127(fim + 7.62)
    # ---------------- barramento
    ordem = sorted(gotas, key=lambda r: (r != "GND", r))
    ybar0 = r127(rodape + 12.7)
    ybar = {r: ybar0 + 5.08 * i for i, r in enumerate(ordem)}
    margem = 12.7
    for rede, x, y in pend_desc:
        F.fio(rede, cor_de.get(rede, "BK"), x, y, x, ybar[rede])
    for rede in ordem:
        xs = gotas[rede]
        F.fio(rede, cor_de.get(rede, "BK"), margem, ybar[rede], max(xs), ybar[rede])
        F.rotulos.append((rede, margem, ybar[rede], rede in globais))
    largura = x0 + 10
    altura = ybar0 + 5.08 * len(ordem) + 90
    # molduras por região
    for reg in dict.fromkeys(r for r, _, _ in regioes):
        xs = [(a, b2) for r, a, b2 in regioes if r == reg]
        x1, x2 = min(a for a, _ in xs), max(b2 for _, b2 in xs)
        F.retangulos.append((x1, topo - 5.08, x2, rodape + 5.08))
        F.textos.append((x1 + 1.27, topo - 6.35, reg.upper(), 2.54, True))
    F.textos.append((margem, ybar0 - 6.35, "Canal de barramentos (cada linha é um circuito do chicote)", 1.778, True))
    return F, ybar0 + 5.08 * len(ordem), largura, altura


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
        props = [["property", '"Reference"', q(s["ref"]), ["at", f2(s["tx"]), f2(s["ty"] - 2.54), "0"],
                  FONTE + [["justify", "left"]] + ([] if s["mostrar_ref"] else ["hide"])],
                 ["property", '"Value"', q(s["valor"]), ["at", f2(s["tx"]), f2(s["ty"]), "0"],
                  ["effects", ["font", ["size", "1.27", "1.27"], "bold"] if not s["mostrar_ref"] else ["font", ["size", "1.27", "1.27"]],
                   ["justify", "left" if s["mostrar_ref"] else "right"]]],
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
        r, gg, bb = COR_RGB.get(cor, (0, 0, 0))
        corpo.append(["wire", ["pts", ["xy", f2(x1), f2(y1)], ["xy", f2(x2), f2(y2)]],
                      ["stroke", ["width", "0.3"], ["type", "default"], ["color", str(r), str(gg), str(bb), "1"]], ["uuid", U("chw", i)]])
    for i, (x, y) in enumerate(juncoes(F)):
        corpo.append(["junction", ["at", f2(x), f2(y)], ["diameter", "0"], ["color", "0", "0", "0", "0"], ["uuid", U("chj", i)]])
    for i, (x, y) in enumerate(F.nc):
        corpo.append(["no_connect", ["at", f2(x), f2(y)], ["uuid", U("chn", i)]])
    for i, (rede, x, y, glob) in enumerate(F.rotulos):
        if glob:
            corpo.append(["global_label", q(rede), ["shape", "passive"], ["at", f2(x), f2(y), "180"], ["fields_autoplaced", "yes"],
                          FONTE + [["justify", "right"]], ["uuid", U("chg", rede)],
                          ["property", '"Intersheetrefs"', '"${INTERSHEET_REFS}"', ["at", f2(x), f2(y), "0"], FONTE + [["justify", "right"], "hide"]]])
        else:
            corpo.append(["label", q(rede), ["at", f2(x), f2(y), "180"], ["fields_autoplaced", "yes"],
                          FONTE + [["justify", "right", "bottom"]], ["uuid", U("chl", rede)]])
    for i, (x1, y1, x2, y2) in enumerate(F.retangulos):
        corpo.append(["rectangle", ["start", f2(x1), f2(y1)], ["end", f2(x2), f2(y2)],
                      ["stroke", ["width", "0.2"], ["type", "dash"], ["color", "90", "90", "90", "1"]], ["fill", ["type", "none"]], ["uuid", U("chr", i)]])
    for i, (x, y, t, tam, neg) in enumerate(F.textos + extras):
        corpo.append(["text", q(t), ["exclude_from_sim", "no"], ["at", f2(x), f2(y), "0"],
                      ["effects", ["font", ["size", f2(tam), f2(tam)]] + (["bold"] if neg else []), ["justify", "left", "top" if "\n" in t else "bottom"]],
                      ["uuid", U("cht", i, t[:30])]])
    return ["kicad_sch", ["version", "20231120"], ["generator", '"eeschema"'], ["generator_version", '"8.0"'],
            ["uuid", folha_uuid], ["paper", '"User"', f2(largura), f2(altura)],
            ["title_block", ["title", '"Chicote — fios contínuos"'], ["company", '"Agrale"'],
             ["comment", "1", '"Gerado por kicad/gerar_kicad.py a partir de dados/chicote.json — não editar à mão"']],
            ["lib_symbols"] + list(usados.values())] + corpo
