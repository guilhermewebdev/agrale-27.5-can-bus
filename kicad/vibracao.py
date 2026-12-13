"""Vibração da placa: análise modal por elementos finitos (CalculiX) e resposta à vibração aleatória da moto.

A placa vira uma chapa fina (casca S4 de FR-4 com o cobre somado na densidade), engastada em volta de cada furo de
fixação (raio de apoio do espaçador/ilhós); cada peça entra como massa distribuída nos nós do seu pátio (courtyard),
sem somar rigidez (conservador). O CalculiX dá as frequências naturais, os modos (normalizados pela massa) e os fatores
de participação; a resposta à aceleração da base, perpendicular à placa, é a superposição modal com amortecimento de
placa de circuito (Q = raiz de fn, Steinberg), integrada no espectro (PSD) de entrada.

Critérios:
  - 1ª frequência natural acima de 2× a maior frequência do motor (ordens 1 e 2 até RPM_MAX) e da faixa de 5–200 Hz do
    perfil (regra de Steinberg para separar a placa da excitação);
  - deslocamento 3σ em cada peça abaixo do admissível de Steinberg, Z = 0,00022·B/(c·h·√L) pol (≈ 20 milhões de ciclos
    sem trincar a solda): B = lado da placa paralelo à peça, L = comprimento da peça, h = espessura, c = fator do tipo
    de terminal. Usa o deslocamento no lugar da peça (r = 1).

Entrada padrão: perfil Z (o mais severo) derivado por Hooper et al., "Defining a vibration test profile for assessing
the durability of electric motorcycle battery assemblies", J. Power Sources 557 (2023) 232541, tabela 5 — medido no
quadro de uma moto elétrica grande (sem motor a combustão: as ordens do motor ficam no critério de frequência). Um
espectro medido na própria moto (CSV "Hz;g²/Hz", ex.: exportado do phyphox) substitui o perfil: ESPECTRO_CSV.

Uso: ./ferramentas.sh python3 kicad/vibracao.py [placa.kicad_pcb]   (relatório em kicad/fabricacao/vibracao.md)
"""
import math
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
G = 9806.65                                   # mm/s²

# ---------------------------------------------------------------- parâmetros
E_MPA, NU = 22000.0, 0.15                     # FR-4 no plano (laminado); o cobre só entra na massa
RHO_FR4 = 1.85e-9                             # t/mm³
COBRE_KG_M2 = 0.6                             # 4 camadas de 1 oz com ~60 % de cobre (planos de terra internos)
RAIO_APOIO = 3.0                              # mm: anel engastado em volta do furo (espaçador M3 de 6 mm)
MALHA = 1.5                                   # mm
N_MODOS = 8
RPM_MAX = 12000                               # giro máximo do motor (usuário, 2026-12-06: até 12 mil); ordens 1 e 2
ORDENS = (1, 2)
ESPECTRO_CSV = os.path.join(AQUI, "..", "dados", "vibracao-moto.csv")
# Hooper et al. 2023, tabela 5, eixo Z (g²/Hz)
PERFIL_Z = [(5, 0.04809), (6, 0.043), (8, 0.07677), (10, 0.07462), (12, 0.06853), (14, 0.1868), (16, 0.0598),
            (17, 0.08164), (19, 0.07341), (21, 0.156), (25, 0.03131), (28, 0.03784), (33, 0.01445), (35, 0.01511),
            (39, 0.01135), (41, 0.01298), (49, 0.003239), (200, 0.0002766)]

# massa (g) por footprint e fator c de Steinberg (terminal): 0,75 pino passante, 1,0 gull-wing, 2,25 sem terminal/pad
# exposto (rígido). Conectores: corpo + plugue encaixado com terminais (o chicote preso no prensa-cabo segura os fios).
PECAS = [  # (prefixo do footprint, massa g, c)
    ("MiniFit_", 4.0 + 6.0, 0.75), ("MicroFit_", 2.5 + 3.5, 0.75), ("MegaFit_", 5.0 + 8.0, 0.75),
    ("Potentiometer_Bourns_3296W", 1.2, 0.75), ("Potentiometer_Bourns_3224W", 0.15, 1.8), ("Infineon_PG-TSDSO", 0.12, 2.25), ("SOIC-8", 0.08, 1.0),
    ("SOT-89", 0.05, 1.0), ("SOT-23", 0.01, 1.0), ("D_SMB", 0.1, 2.25), ("D_SOD", 0.01, 2.25), ("Fuse_1812", 0.05, 2.25),
    ("R_2512", 0.04, 2.25), ("Fuse_1206", 0.01, 2.25), ("R_1206", 0.01, 2.25), ("C_1206", 0.03, 2.25), ("R_0805", 0.005, 2.25), ("C_0805", 0.01, 2.25),
    ("R_0603", 0.002, 2.25), ("C_0603", 0.005, 2.25),
]
FURO = "Furo_Ilhos"
PILAR = "Apoio_Pilar"                         # poste do quadro impresso encostado na placa (sem furo): só Z fixo
CONECTORES = ("MiniFit_", "MicroFit_", "MegaFit_", "Fios_Soldados", "Borne_", "USB_C")

# Montagem no quadro impresso (2026-12-10): a placa fica num quadro de ASA dentro da caixa (sem furo na caixa), presa
# pelos furos dos cantos e com as bordas apertadas entre tiras de borracha EPDM (~50 Shore A, E ≈ 2,5 MPa, 1,5 mm de
# espessura, FAIXA_BORDA mm de contato, uma tira em cada face): mola em Z ao longo da borda, menos onde há conector.
# Postes do quadro (Apoio_Pilar) encostam numa área sem peça e seguram Z. MONTAGEM = "furos" volta ao modelo antigo.
MONTAGEM = "quadro"
FAIXA_BORDA = 3.0                             # mm de borda sem peça, apertada pela borracha
E_BORRACHA, ESP_BORRACHA = 2.5, 1.5           # MPa, mm
K_BORDA = 2 * E_BORRACHA * FAIXA_BORDA / ESP_BORRACHA     # N/mm por mm de borda (as duas tiras)
R_PILAR = 2.0                                 # mm: ponta de silicone do poste


def alvo_hz():
    """1º modo mínimo: o dobro da maior excitação (ordem mais alta do motor no giro máximo, ou o fim do perfil)."""
    return 2 * max(max(ORDENS) * RPM_MAX / 60, 200.0)


def peca(nome_fp, ref, caixa):
    """Peça para o modelo: massa e fator c pela tabela, caixa (x0, y0, x1, y1) em mm."""
    tipo = next((t for t in PECAS if nome_fp.startswith(t[0])), (nome_fp, 0.05, 1.0))
    a, b, c, d = caixa
    return dict(ref=ref, fp=nome_fp, m=tipo[1], c=tipo[2], x0=a, y0=b, w=c - a, h=d - b, cx=(a + c) / 2, cy=(b + d) / 2)


def primeiro_modo(contorno, furos, pecas, esp=1.6, ventre=False, pilares=()):
    """1º frequência natural (Hz) de uma placa retangular com estes furos e peças (para escolher os furos); com
    ventre=True devolve também o ponto (x, y) que mais se move nesse modo."""
    x0, y0, x1, y1 = contorno
    P = dict(x0=x0, y0=y0, W=x1 - x0, H=y1 - y0, esp=esp, dentro=lambda x, y: True, furos=list(furos),
             pecas=[p for p in pecas if not p["fp"].startswith((FURO, PILAR))], pilares=list(pilares))
    nos, elems = malhar(P)
    with tempfile.TemporaryDirectory() as pasta:
        escrever_inp(P, nos, elems, pasta, n_modos=1)
        subprocess.run(["ccx", "-i", "placa"], cwd=pasta, capture_output=True, text=True)
        fn, _, phi = ler_dat(pasta, len(nos))
    if ventre:
        k = int(np.argmax(np.abs(phi[0])))
        return float(fn[0]), list(nos.values())[k]
    return float(fn[0])


def espectro():
    """[(Hz, g²/Hz)] e a origem: o CSV medido na moto, se existir; senão o perfil de Hooper et al."""
    if os.path.exists(ESPECTRO_CSV):
        pts = []
        for linha in open(ESPECTRO_CSV, encoding="utf-8"):
            p = re.split(r"[;,\t ]+", linha.strip())
            try:
                pts.append((float(p[0]), float(p[1])))
            except (ValueError, IndexError):
                continue
        return sorted(pts), f"medido na moto ({os.path.relpath(ESPECTRO_CSV, os.path.join(AQUI, '..'))})"
    return PERFIL_Z, "Hooper et al. 2023, moto elétrica, eixo Z (tabela 5)"


def psd_em(f, pts):
    """Interpolação log-log do espectro (zero fora da faixa)."""
    fs = np.array([p[0] for p in pts]); ps = np.array([p[1] for p in pts])
    out = np.zeros_like(f)
    m = (f >= fs[0]) & (f <= fs[-1])
    out[m] = np.exp(np.interp(np.log(f[m]), np.log(fs), np.log(ps)))
    return out


def ler_placa(arq):
    import pcbnew
    b = pcbnew.LoadBoard(arq)
    contorno = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(contorno)
    caixa = b.GetBoardEdgesBoundingBox()
    x0, y0 = pcbnew.ToMM(caixa.GetX()), pcbnew.ToMM(caixa.GetY())
    W, H = pcbnew.ToMM(caixa.GetWidth()), pcbnew.ToMM(caixa.GetHeight())
    esp = pcbnew.ToMM(b.GetDesignSettings().GetBoardThickness())
    dentro = lambda x, y: contorno.Contains(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
    furos, pecas, pilares = [], [], []
    for fp in b.GetFootprints():
        nome = fp.GetFPID().GetLibItemName().wx_str()
        p = fp.GetPosition()
        cx, cy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
        if nome.startswith(FURO):
            furos.append((cx, cy))
            continue
        if nome.startswith(PILAR):
            pilares.append((cx, cy))
            continue
        tipo = next((t for t in PECAS if nome.startswith(t[0])), None)
        if tipo is None:
            print(f"aviso: {fp.GetReference()} ({nome}) sem massa na tabela; usando 0,05 g", file=sys.stderr)
            tipo = (nome, 0.05, 1.0)
        bb = fp.GetCourtyard(pcbnew.F_CrtYd if not fp.IsFlipped() else pcbnew.B_CrtYd).BBox()
        if bb.GetWidth() <= 0:
            bb = fp.GetBoundingBox(False)
        xa, ya = pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY())
        wa, ha = pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())
        pecas.append(dict(ref=fp.GetReference(), fp=nome, m=tipo[1], c=tipo[2], x0=xa, y0=ya, w=wa, h=ha, cx=cx, cy=cy))
    return dict(x0=x0, y0=y0, W=W, H=H, esp=esp, dentro=dentro, furos=furos, pecas=pecas, pilares=pilares)


def malhar(P):
    nx, ny = max(2, round(P["W"] / MALHA)), max(2, round(P["H"] / MALHA))
    dx, dy = P["W"] / nx, P["H"] / ny
    elems, usados = [], set()
    for j in range(ny):
        for i in range(nx):
            xc, yc = P["x0"] + (i + .5) * dx, P["y0"] + (j + .5) * dy
            if not P["dentro"](xc, yc) or any(math.hypot(xc - fx, yc - fy) < 2.1 for fx, fy in P["furos"]):
                continue
            ns = [j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i]
            elems.append(ns)
            usados.update(ns)
    nos = {n: (P["x0"] + (n % (nx + 1)) * dx, P["y0"] + (n // (nx + 1)) * dy) for n in sorted(usados)}
    return nos, elems


def escrever_inp(P, nos, elems, pasta, n_modos=N_MODOS):
    ids = {n: k + 1 for k, n in enumerate(nos)}
    xy = np.array([nos[n] for n in nos])
    rho = RHO_FR4 + COBRE_KG_M2 * 1e-9 / P["esp"]          # kg/m² -> t/mm² dividido pela espessura
    L = ["*HEADING", "Placa - analise modal", "*NODE, NSET=NALL"]
    L += [f"{ids[n]}, {x:.4f}, {-y:.4f}, 0" for n, (x, y) in nos.items()]
    L.append("*ELEMENT, TYPE=S4, ELSET=PLACA")
    L += [f"{k + 1}, " + ", ".join(str(ids[n]) for n in e) for k, e in enumerate(elems)]
    # massas das peças: divididas entre os nós dentro do pátio (ou o nó mais próximo do centro)
    ne = len(elems)
    massas = {}
    for pc in P["pecas"]:
        m = (xy[:, 0] >= pc["x0"]) & (xy[:, 0] <= pc["x0"] + pc["w"]) & (xy[:, 1] >= pc["y0"]) & (xy[:, 1] <= pc["y0"] + pc["h"])
        idx = np.nonzero(m)[0]
        if len(idx) == 0:
            idx = [int(np.argmin(np.hypot(xy[:, 0] - pc["cx"], xy[:, 1] - pc["cy"])))]
        for k in idx:
            massas[k] = massas.get(k, 0.0) + pc["m"] * 1e-6 / len(idx)     # g -> t
    for k, (no, m) in enumerate(sorted(massas.items())):
        L += [f"*ELEMENT, TYPE=MASS, ELSET=M{k}", f"{ne + k + 1}, {no + 1}", f"*MASS, ELSET=M{k}", f"{m:.6e}"]
    apoio = [k + 1 for k, (x, y) in enumerate(xy) if any(math.hypot(x - fx, y - fy) <= RAIO_APOIO for fx, fy in P["furos"])]
    L.append("*NSET, NSET=APOIO")
    L += [", ".join(map(str, apoio[i:i + 12])) for i in range(0, len(apoio), 12)]
    # postes do quadro (só Z) e borracha da borda (molas em Z nos nós da borda que não estão sob conector)
    pilar = [k + 1 for k, (x, y) in enumerate(xy) if any(math.hypot(x - px, y - py) <= R_PILAR for px, py in P.get("pilares", ()))]
    if pilar:
        L.append("*NSET, NSET=PILAR")
        L += [", ".join(map(str, pilar[i:i + 12])) for i in range(0, len(pilar), 12)]
    if MONTAGEM == "quadro":
        passo = min(P["W"] / max(2, round(P["W"] / MALHA)), P["H"] / max(2, round(P["H"] / MALHA)))
        con = [pc for pc in P["pecas"] if pc["fp"].startswith(CONECTORES)]
        borda = [k for k, (x, y) in enumerate(xy)
                 if min(x - P["x0"], P["x0"] + P["W"] - x, y - P["y0"], P["y0"] + P["H"] - y) < 0.5 * passo
                 and not any(pc["x0"] - 1 <= x <= pc["x0"] + pc["w"] + 1 and pc["y0"] - 1 <= y <= pc["y0"] + pc["h"] + 1 for pc in con)]
        base = ne + len(massas) + 1
        for j, k in enumerate(borda):
            L += [f"*ELEMENT, TYPE=SPRING1, ELSET=K{j}", f"{base + j}, {k + 1}", f"*SPRING, ELSET=K{j}", "3",
                  f"{K_BORDA * passo:.6e}"]
    L += ["*MATERIAL, NAME=FR4", "*ELASTIC", f"{E_MPA}, {NU}", "*DENSITY", f"{rho:.4e}",
          "*SHELL SECTION, ELSET=PLACA, MATERIAL=FR4", f"{P['esp']}",
          "*BOUNDARY", "APOIO, 1, 6"] + (["PILAR, 3, 3"] if pilar else []) + [
          "*STEP", "*FREQUENCY", f"{n_modos}", "*NODE PRINT, NSET=NALL", "U", "*END STEP"]
    with open(os.path.join(pasta, "placa.inp"), "w") as f:
        f.write("\n".join(L) + "\n")
    return xy, len(apoio), sum(massas.values()) * 1e6


def ler_dat(pasta, nn):
    txt = open(os.path.join(pasta, "placa.dat")).read()
    freqs, gamma = [], []
    bloco = txt.split("E I G E N V A L U E   O U T P U T")[1]
    for linha in bloco.split("P A R T I C I P A T I O N")[0].splitlines():
        p = linha.split()
        if len(p) == 5 and p[0].isdigit():
            freqs.append(float(p[3]))
    part = txt.split("P A R T I C I P A T I O N   F A C T O R S")[1].split("E F F E C T I V E")[0]
    for linha in part.splitlines():
        p = linha.split()
        if len(p) == 7 and p[0].isdigit():
            gamma.append(float(p[3]))                    # direção Z (perpendicular à placa)
    modos = []
    for b in txt.split("displacements (vx,vy,vz)")[1:]:
        w = np.zeros(nn)
        for linha in b.splitlines()[1:]:
            p = linha.split()
            if len(p) == 4 and p[0].isdigit():
                w[int(p[0]) - 1] = float(p[3])
            elif p and not p[0].lstrip("-").replace(".", "").replace("E", "").replace("+", "").isdigit():
                break
        modos.append(w)
    return np.array(freqs), np.array(gamma), np.array(modos)


def admissivel(P, pc):
    """Deslocamento admissível de Steinberg (mm) para a peça: B na direção do lado mais longo da peça."""
    L_mm = max(pc["w"], pc["h"])
    B_mm = P["W"] if pc["w"] >= pc["h"] else P["H"]
    pol = 25.4
    return 0.00022 * (B_mm / pol) / (pc["c"] * (P["esp"] / pol) * math.sqrt(max(L_mm, 1.0) / pol)) * pol


def analisar(arq):
    P = ler_placa(arq)
    nos, elems = malhar(P)
    with tempfile.TemporaryDirectory() as pasta:
        xy, n_apoio, m_pecas = escrever_inp(P, nos, elems, pasta)
        r = subprocess.run(["ccx", "-i", "placa"], cwd=pasta, capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(os.path.join(pasta, "placa.dat")):
            raise RuntimeError("CalculiX falhou:\n" + r.stdout[-2000:] + r.stderr[-2000:])
        fn, gam, phi = ler_dat(pasta, len(xy))
    pts, origem = espectro()
    f = np.geomspace(pts[0][0], max(2000.0, 1.5 * fn[-1]), 6000)
    S = psd_em(f, pts) * G ** 2                           # (mm/s²)²/Hz
    w = 2 * np.pi * f
    resp = np.zeros((len(f), len(xy)), complex)            # deslocamento relativo por unidade de aceleração da base
    Q = np.sqrt(fn)
    for k in range(len(fn)):
        wn, z = 2 * np.pi * fn[k], 1 / (2 * Q[k])
        resp += np.outer(gam[k] / (wn ** 2 - w ** 2 + 2j * z * wn * w), phi[k])
    w_rms = np.sqrt(np.trapezoid(np.abs(resp) ** 2 * S[:, None], f, axis=0))
    # aceleração absoluta da placa por unidade da base: 1 + ω²·resp (u_rel = -resp·a_base)
    a_rms = np.sqrt(np.trapezoid(np.abs(1 + (w ** 2)[:, None] * resp) ** 2 * S[:, None], f, axis=0)) / G
    g_rms = math.sqrt(np.trapezoid(S, f)) / G
    pecas = []
    for pc in P["pecas"]:
        m = (xy[:, 0] >= pc["x0"]) & (xy[:, 0] <= pc["x0"] + pc["w"]) & (xy[:, 1] >= pc["y0"]) & (xy[:, 1] <= pc["y0"] + pc["h"])
        z3 = 3 * (w_rms[m].max() if m.any() else w_rms[np.argmin(np.hypot(xy[:, 0] - pc["cx"], xy[:, 1] - pc["cy"]))])
        a = a_rms[m].max() if m.any() else a_rms[np.argmin(np.hypot(xy[:, 0] - pc["cx"], xy[:, 1] - pc["cy"]))]
        pecas.append(dict(pc, z3=z3, zadm=admissivel(P, pc), a_rms=a))
    return dict(arq=arq, P=P, xy=xy, fn=fn, gam=gam, phi=phi, w3=3 * w_rms, pecas=pecas, origem=origem, g_rms=g_rms,
                n_apoio=n_apoio, m_pecas=m_pecas, n_elem=len(elems))


def figura(R, arq_png):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    P, xy = R["P"], R["xy"]
    fig, eixos = plt.subplots(1, 2, figsize=(11, 5))
    for ax, val, tit in ((eixos[0], R["phi"][0] / np.abs(R["phi"][0]).max(), f"1º modo: {R['fn'][0]:.0f} Hz"),
                         (eixos[1], R["w3"] * 1000, "deslocamento 3σ (µm) no perfil de entrada")):
        t = ax.tricontourf(xy[:, 0], -xy[:, 1], val, 24, cmap="viridis")
        fig.colorbar(t, ax=ax, shrink=0.8)
        for fx, fy in P["furos"]:
            ax.add_patch(plt.Circle((fx, -fy), RAIO_APOIO, fill=False, color="w", lw=1.2))
        for pc in R["pecas"]:
            if pc["m"] >= 1.0:
                ax.add_patch(plt.Rectangle((pc["x0"], -pc["y0"] - pc["h"]), pc["w"], pc["h"], fill=False, color="r", lw=1))
                ax.text(pc["cx"], -pc["cy"], pc["ref"], color="r", fontsize=7, ha="center", va="center")
        ax.set_aspect("equal"); ax.set_title(tit); ax.set_xlabel("mm")
    fig.tight_layout()
    fig.savefig(arq_png, dpi=110)
    plt.close(fig)


def transmissibilidade(f, fn):
    r, q = f / fn, math.sqrt(fn)
    return 1 / math.sqrt((1 - r * r) ** 2 + (r / q) ** 2)


def relatorio(R, arq):
    P = R["P"]
    f_motor = max(ORDENS) * RPM_MAX / 60
    lim = alvo_hz()
    ok_f = R["fn"][0] >= lim
    criticas = sorted(R["pecas"], key=lambda p: -p["z3"] / p["zadm"])
    ok_z = all(p["z3"] <= p["zadm"] for p in R["pecas"])
    L = [f"# Vibração da placa ({os.path.basename(R['arq'])})", "",
         f"CalculiX: casca S4 de {P['esp']:g} mm, {R['n_elem']} elementos de ~{MALHA:g} mm, FR-4 E = {E_MPA / 1000:g} GPa; "
         f"{len(P['furos'])} furos de fixação engastados num raio de {RAIO_APOIO:g} mm ({R['n_apoio']} nós); "
         + (f"montagem no quadro impresso: borda apertada em borracha ({K_BORDA:g} N/mm por mm, menos sob os conectores)"
            + (f", {len(P['pilares'])} poste(s) do quadro (Z fixo, raio {R_PILAR:g} mm)" if P.get("pilares") else "") + "; "
            if MONTAGEM == "quadro" else "") +
         f"peças: {R['m_pecas']:.1f} g (conectores com o plugue encaixado). Amortecimento Q = √fn (Steinberg).", "",
         f"Entrada perpendicular à placa: {R['origem']}, {R['g_rms']:.2f} g rms.", "",
         "## Frequências naturais", "", "| Modo | Hz | Participação (Z) |", "|---:|---:|---:|"]
    L += [f"| {k + 1} | {f:.0f} | {g:.3g} |" for k, (f, g) in enumerate(zip(R["fn"], R["gam"]))]
    L += ["", f"Motor: ordem {max(ORDENS)} a {RPM_MAX} rpm = {f_motor:.0f} Hz; perfil até 200 Hz. "
          f"Regra da oitava (1º modo ≥ 2× a maior excitação, {lim:.0f} Hz): **{'OK' if ok_f else 'NÃO'}** ({R['fn'][0]:.0f} Hz, "
          f"{R['fn'][0] / max(f_motor, 200.0):.1f}× a maior excitação).", "",
          "Amplificação da placa (1º modo) em cada ordem do motor no giro máximo: " + "; ".join(
              f"ordem {o} ({o * RPM_MAX / 60:.0f} Hz): {transmissibilidade(o * RPM_MAX / 60, R['fn'][0]):.2f}×" for o in ORDENS)
          + ". Abaixo de ~1,3× a placa praticamente acompanha a moto; com o motor na frequência do modo ela ressoa (até Q ≈ "
          f"{math.sqrt(R['fn'][0]):.0f}×).", "",
          "## Peças mais solicitadas (deslocamento 3σ × admissível de Steinberg)", "",
          "| Peça | Footprint | 3σ (µm) | Admissível (µm) | Uso | Aceleração (g rms) |", "|---|---|---:|---:|---:|---:|"]
    L += [f"| {p['ref']} | {p['fp']} | {p['z3'] * 1000:.1f} | {p['zadm'] * 1000:.0f} | {100 * p['z3'] / p['zadm']:.0f} % | {p['a_rms']:.2f} |"
          for p in criticas[:12]]
    L += ["", "## Peças pesadas (conectores e trimpot)", "", "| Peça | Massa (g) | 3σ (µm) | Uso | Aceleração (g rms) | Pico 3σ (g) |",
          "|---|---:|---:|---:|---:|---:|"]
    L += [f"| {p['ref']} | {p['m']:g} | {p['z3'] * 1000:.1f} | {100 * p['z3'] / p['zadm']:.0f} % | {p['a_rms']:.2f} | {3 * p['a_rms']:.1f} |"
          for p in sorted(R["pecas"], key=lambda p: -p["m"]) if p["m"] >= 1.0]
    L += ["", f"Trimpot (3224W): o fabricante garante variação ≤ 1 % com 20 g de vibração; aqui o pico 3σ fica perto da entrada "
          f"({3 * R['g_rms']:.1f} g), porque a placa ressoa muito acima da faixa do perfil."]
    L += ["", f"Deslocamento máximo 3σ: {R['w3'].max() * 1000:.1f} µm. Resultado: **{'OK' if ok_z and ok_f else 'revisar'}**.", "",
          f"![modo e deslocamento]({os.path.basename(arq)[:-3]}.png)", "",
          "Limitações: as peças só somam massa (a rigidez delas aumentaria a frequência); o apoio é perfeito nos furos e nos "
          "postes (o quadro impresso é mais flexível); a rigidez da borracha da borda é estimada e depende do aperto; a fadiga segue o critério empírico de Steinberg. O perfil de "
          "entrada é de uma moto elétrica: com o espectro medido nesta moto (dados/vibracao-moto.csv, Hz;g²/Hz) o "
          "resultado fica mais próximo da realidade."]
    os.makedirs(os.path.dirname(arq), exist_ok=True)
    with open(arq, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    return ok_f and ok_z


def main():
    arq = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "agrale-baixo.kicad_pcb")
    R = analisar(arq)
    saida = os.path.join(AQUI, "fabricacao")
    figura(R, os.path.join(saida, "vibracao.png"))
    ok = relatorio(R, os.path.join(saida, "vibracao.md"))
    print(f"Vibração: 1º modo {R['fn'][0]:.0f} Hz, 3σ máx {R['w3'].max() * 1000:.1f} µm, "
          f"pior peça {max(R['pecas'], key=lambda p: p['z3'] / p['zadm'])['ref']} -> {'OK' if ok else 'revisar'}")
    cima = os.path.join(AQUI, "agrale-cima.kicad_pcb")
    if len(sys.argv) <= 1 and os.path.exists(cima):     # dois andares: o de cima também (relatório à parte)
        Rc = analisar(cima)
        figura(Rc, os.path.join(saida, "vibracao-cima.png"))
        okc = relatorio(Rc, os.path.join(saida, "vibracao-cima.md"))
        print(f"Vibração (andar de cima): 1º modo {Rc['fn'][0]:.0f} Hz, 3σ máx {Rc['w3'].max() * 1000:.1f} µm, "
              f"pior peça {max(Rc['pecas'], key=lambda p: p['z3'] / p['zadm'])['ref']} -> {'OK' if okc else 'revisar'}")


if __name__ == "__main__":
    main()
