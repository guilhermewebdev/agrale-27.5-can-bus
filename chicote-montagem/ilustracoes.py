"""Ilustrações SVG do guia de bancada: mapa da moto com zonas, conectores, emendas e troncos; face de cada conector com
as cores dos fios; desenho de cada emenda. Desenho esquemático próprio (silhueta genérica de moto, não em escala)."""
import html
import math
from collections import Counter

E = html.escape
CORES = {"BK": "#222", "BN": "#7a4a1e", "RD": "#d22", "OG": "#f80", "YE": "#ec0", "GN": "#2a2", "BU": "#26c",
         "VT": "#84c", "GY": "#999", "WH": "#fff", "PK": "#f8b", "TQ": "#1cc"}
ESC = 430                 # px por metro no mapa
X0, Y0 = 300, 150         # posição da frente da moto no desenho (espaço em volta para os quadros das zonas)
W_MAPA, H_MAPA = 1180, 760
COR_ZONA = {"frente": "#3b6fd6", "tanque_e": "#e08a00", "sob_tanque": "#d23c3c", "direita": "#2f9a3a",
            "motor": "#666", "rabeta": "#8a4fc9"}
# canto superior esquerdo do quadro de cada zona (px)
QUADRO = {"frente": (8, 150), "tanque_e": (250, 8), "sob_tanque": (520, 8), "direita": (930, 150),
          "motor": (420, 640), "rabeta": (930, 470)}
LARG_QUADRO = 240


def cores(codigo):
    """'GYWH' -> ('#999', '#fff'): cor base e listra."""
    partes = [codigo[i:i + 2] for i in range(0, len(codigo), 2)]
    base = CORES.get(partes[0], "#ccc") if partes else "#ccc"
    return base, (CORES.get(partes[1]) if len(partes) > 1 else None)


def _p(x, z):
    """metros (x da frente para trás, z altura) -> pixels."""
    return X0 + x * ESC, Y0 + (1.10 - z) * ESC


def silhueta():
    """Moto esquemática de perfil, frente à esquerda (desenho genérico)."""
    s = []
    pts = lambda q: " ".join("%.0f,%.0f" % _p(*a) for a in q)
    linha = lambda q, w=6, c="#bdbdbd": f"<polyline fill='none' stroke='{c}' stroke-width='{w}' stroke-linejoin='round' stroke-linecap='round' points='{pts(q)}'/>"
    poly = lambda q, f: f"<polygon fill='{f}' stroke='#999' stroke-width='1.5' points='{pts(q)}'/>"
    for cx in (-0.14, 1.32):                                   # rodas
        x, y = _p(cx, 0.28)
        s.append(f"<circle cx='{x:.0f}' cy='{y:.0f}' r='{0.28 * ESC:.0f}' fill='none' stroke='#cfcfcf' stroke-width='14'/>"
                 f"<circle cx='{x:.0f}' cy='{y:.0f}' r='{0.10 * ESC:.0f}' fill='none' stroke='#ddd' stroke-width='3'/>")
    s.append(linha([(-0.14, 0.28), (0.04, 0.96)], 10))         # garfo
    s.append(linha([(0.04, 0.96), (0.10, 1.06), (0.00, 1.09)], 5))   # guidão
    s.append(linha([(0.04, 0.96), (0.72, 0.86), (1.46, 0.86)], 7))   # quadro superior e subquadro
    s.append(linha([(0.04, 0.94), (0.34, 0.38), (0.76, 0.36), (0.82, 0.84)], 7))   # berço e tubo do banco
    s.append(linha([(0.80, 0.42), (1.32, 0.28)], 8))           # balança
    s.append(linha([(0.82, 0.62), (1.30, 0.84)], 5))           # amortecedor
    s.append(poly([(0.40, 0.42), (0.36, 0.56), (0.47, 0.70), (0.72, 0.68), (0.78, 0.48), (0.66, 0.38)], "#e2e2e2"))  # motor
    s.append(linha([(0.45, 0.45), (0.55, 0.22), (1.10, 0.25), (1.30, 0.38)], 9, "#d6d6d6"))  # escape
    s.append(poly([(0.14, 0.92), (0.26, 1.04), (0.60, 1.03), (0.70, 0.90), (0.22, 0.88)], "#f0f0f0"))   # tanque
    s.append(poly([(0.66, 0.92), (0.72, 0.97), (1.38, 0.95), (1.48, 0.90), (0.74, 0.88)], "#e8e8e8"))   # banco
    x, y = _p(-0.04, 0.92)
    s.append(f"<ellipse cx='{x:.0f}' cy='{y:.0f}' rx='16' ry='24' fill='#fff7c0' stroke='#999'/>")
    x, y = _p(1.49, 0.86)
    s.append(f"<rect x='{x - 6:.0f}' y='{y - 9:.0f}' width='14' height='18' fill='#f99' stroke='#999'/>")
    return "".join(s)


def mapa(zonas, zona_xy, conectores_por_zona, emendas_por_zona, troncos, rotulos):
    """Mapa da moto: troncos entre as zonas e um quadro por zona com os conectores e emendas."""
    s = [f"<svg viewBox='0 0 {W_MAPA} {H_MAPA}' width='100%' xmlns='http://www.w3.org/2000/svg' "
         "style='font:12px sans-serif;background:#fff;max-width:1180px'>", silhueta()]
    for (a, b), n in sorted(troncos.items(), key=lambda t: -t[1]):
        (xa, ya), (xb, yb) = _p(*zona_xy[a]), _p(*zona_xy[b])
        s.append(f"<line x1='{xa:.0f}' y1='{ya:.0f}' x2='{xb:.0f}' y2='{yb:.0f}' stroke='#1d4fb8' stroke-opacity='.6' "
                 f"stroke-width='{2 + 2.2 * math.sqrt(n):.1f}' stroke-linecap='round'/>")
    for (a, b), n in troncos.items():
        (xa, ya), (xb, yb) = _p(*zona_xy[a]), _p(*zona_xy[b])
        mx, my = (xa + xb) / 2, (ya + yb) / 2
        txt = f"{n} fio" + ("s" if n > 1 else "")
        s.append(f"<rect x='{mx - 22:.0f}' y='{my - 9:.0f}' width='44' height='17' rx='8' fill='#1d4fb8'/>"
                 f"<text x='{mx:.0f}' y='{my + 4:.0f}' fill='#fff' text-anchor='middle' font-size='11'>{txt}</text>")
    for zid, titulo in zonas.items():
        cx, cy = _p(*zona_xy[zid])
        cor = COR_ZONA[zid]
        refs = [rotulos.get(r, r) for r in conectores_por_zona.get(zid, [])]
        ne = len(emendas_por_zona.get(zid, []))
        qx, qy = QUADRO[zid]
        linhas, atual = [], ""
        for r in refs:                                         # quebra a lista em linhas
            if len(atual) + len(r) + 2 > 31:
                linhas.append(atual)
                atual = ""
            atual += (", " if atual else "") + r
        if atual:
            linhas.append(atual)
        if ne:
            linhas.append(f"◆ {ne} emenda" + ("s" if ne > 1 else ""))
        h = 26 + 16 * len(linhas)
        ax = qx + LARG_QUADRO / 2
        ay = qy + h if qy + h < cy else qy
        s.append(f"<line x1='{cx:.0f}' y1='{cy:.0f}' x2='{ax:.0f}' y2='{ay:.0f}' stroke='{cor}' stroke-width='1.5' stroke-dasharray='5 3'/>"
                 f"<circle cx='{cx:.0f}' cy='{cy:.0f}' r='11' fill='{cor}' stroke='#fff' stroke-width='3'/>"
                 f"<rect x='{qx}' y='{qy}' width='{LARG_QUADRO}' height='{h}' rx='6' fill='#fff' stroke='{cor}' stroke-width='2'/>"
                 f"<rect x='{qx}' y='{qy}' width='{LARG_QUADRO}' height='20' rx='6' fill='{cor}'/>"
                 f"<text x='{qx + 8}' y='{qy + 14}' fill='#fff' font-weight='bold'>{E(titulo.split(':')[0].split(',')[0])}</text>")
        for k, l in enumerate(linhas):
            s.append(f"<text x='{qx + 8}' y='{qy + 36 + 16 * k}' fill='{'#c60' if l.startswith('◆') else '#222'}'>{E(l)}</text>")
    s.append(f"<g transform='translate(8,{H_MAPA - 26})'><line x1='0' y1='6' x2='40' y2='6' stroke='#1d4fb8' stroke-width='7' "
             "stroke-opacity='.6'/><text x='48' y='10'>tronco entre zonas (espessura ∝ nº de fios)</text>"
             "<text x='0' y='24' fill='#777' font-size='11'>Desenho esquemático, fora de escala, frente à esquerda. "
             "O caminho real segue o quadro.</text></g></svg>")
    return "".join(s)


def _grade(n, modelo):
    """Posições (coluna, linha) das cavidades, numeração na ordem do fabricante (aproximada)."""
    if n <= 2:
        return [(i, 0) for i in range(n)]
    if n == 3 and "Deutsch" in modelo:
        return [(0, 1), (1, 0), (2, 1)]                         # DT 3 vias em triângulo
    cols = math.ceil(n / 2)
    if "Deutsch" in modelo:                                    # DT: 1..cols numa fileira, volta pela outra
        return [(i, 0) if i < cols else (2 * cols - 1 - i, 1) for i in range(n)]
    return [(i % cols, i // cols) for i in range(n)]            # Molex: 1..cols em cima, cols+1.. embaixo


def face(ref, n, modelo, pinos):
    """Face do conector: cavidades com a cor do fio e o número. pinos: {nº: (circuito, código de cor, fio)}."""
    pos = _grade(n, modelo)
    cols = max(c for c, _ in pos) + 1
    linhas = max(l for _, l in pos) + 1
    passo = 34
    w, h = cols * passo + 30, linhas * passo + 40
    s = [f"<svg viewBox='0 0 {w} {h}' width='{w}' height='{h}' xmlns='http://www.w3.org/2000/svg' style='font:10px sans-serif'>",
         f"<rect x='5' y='5' width='{w - 10}' height='{h - 25}' rx='8' fill='#f4f4f4' stroke='#555'/>",
         f"<rect x='{w / 2 - 12:.0f}' y='1' width='24' height='6' fill='#555'/>"]   # trava
    for i, (c, l) in enumerate(pos, 1):
        x, y = 20 + c * passo, 22 + l * passo
        if i in pinos:
            circ, cod, fio = pinos[i]
            base, listra = cores(cod)
            s.append(f"<circle cx='{x}' cy='{y}' r='12' fill='{base}' stroke='#333'><title>{E(f'{i}: {circ} ({cod}, {fio})')}</title></circle>")
            if listra:
                s.append(f"<path d='M{x - 12},{y} A12,12 0 0 1 {x + 12},{y}' fill='none' stroke='{listra}' stroke-width='5' "
                         f"transform='rotate(-45 {x} {y})'/>")
            claro = base in ("#fff", "#ec0", "#1cc", "#f8b", "#999")
            s.append(f"<text x='{x}' y='{y + 4}' text-anchor='middle' font-weight='bold' fill='{'#000' if claro else '#fff'}'>{i}</text>")
        else:
            s.append(f"<circle cx='{x}' cy='{y}' r='12' fill='#fff' stroke='#bbb' stroke-dasharray='3 2'/>"
                     f"<text x='{x}' y='{y + 4}' text-anchor='middle' fill='#bbb'>{i}</text>")
    s.append(f"<text x='{w / 2:.0f}' y='{h - 6}' text-anchor='middle' fill='#666'>{E(ref)}: lado dos fios</text></svg>")
    return "".join(s)


def emenda(nome, fios, tronco=None, barra=False):
    """Emenda de ponta (todos os fios entram pelo mesmo lado da luva) ou, com barra=True, barra/parafuso com olhais.
    fios: [(id, destino, código de cor, mm²)]."""
    n = len(fios)
    h = 18 + n * 17
    w, x0, lx = 440, 190, 360
    cy = h / 2
    s = [f"<svg viewBox='0 0 {w} {h}' width='{w}' height='{h}' xmlns='http://www.w3.org/2000/svg' style='font:10px sans-serif'>"]
    for i, (fid, dest, cod, g) in enumerate(fios):
        y = 12 + i * 17
        ty = (cy - 6 + 12 * i / max(1, n - 1)) if not barra else y
        base, listra = cores(cod)
        larg = 2 + 3 * (g if isinstance(g, (int, float)) else 0.5)
        d = f"M{x0},{y} C{x0 + 90},{y} {lx - 90},{ty} {lx},{ty}"
        s.append(f"<path d='{d}' fill='none' stroke='#333' stroke-width='{larg + 2:.1f}'/>"
                 f"<path d='{d}' fill='none' stroke='{base}' stroke-width='{larg:.1f}'/>")
        if listra:
            s.append(f"<path d='{d}' fill='none' stroke='{listra}' stroke-width='{larg / 2:.1f}' stroke-dasharray='5 5'/>")
        if barra:
            s.append(f"<circle cx='{lx + 6}' cy='{ty}' r='6' fill='#c9a227' stroke='#765'/>")
        s.append(f"<text x='{x0 - 6}' y='{y + 3}' text-anchor='end'><tspan font-weight='bold'>{E(fid)}</tspan> "
                 f"{E(dest)}{' (tronco)' if fid == tronco else ''}</text>")
    if barra:
        s.append(f"<rect x='{lx + 12}' y='4' width='14' height='{h - 8}' rx='3' fill='#b87333' stroke='#654'/>"
                 f"<text x='{lx + 34}' y='{cy + 3}' fill='#555'>barra</text>")
    else:
        s.append(f"<rect x='{lx - 4}' y='{cy - 9}' width='40' height='18' rx='3' fill='#c9a227' stroke='#765'/>"
                 f"<rect x='{lx - 12}' y='{cy - 13}' width='70' height='26' rx='9' fill='#333' fill-opacity='.18' stroke='#333'/>")
    s.append("</svg>")
    return "".join(s)
