"""Desenho da montagem dos dois andares de cada caixa (vista de cima e vista lateral, com as medidas da pilha),
a partir de renders/medidas.json gravado por gerar_pcb.py. Saída: kicad/controladora/renders/montagem.svg.
  python3 kicad/montagem_andares.py
"""
import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))


def svg(m):
    e, g, t = m["espessura_mm"], m["espaco_entre_andares_mm"], m["altura_pecas_mm"]
    fz = m["folga_caixa_mm"]
    base = t["baixo"] + fz                     # espaçador do fundo da caixa até o andar de baixo
    cb, cc = m["contornos"]["baixo"], m["contornos"]["cima"]
    x0 = min(cb[0], cc[0]); x1 = max(cb[2], cc[2]); y1 = max(cb[3], cc[3])
    total = base + e + g + e + t["cima"] + fz
    S = 5.0                                     # px por mm
    W = (x1 - x0) * S
    ox, oy = 110, 40
    lat_y = oy + (y1 + 2) * S + 90              # vista lateral abaixo da vista de cima
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W + 640:.0f}" height="{lat_y + total * S + 110:.0f}" '
           f'font-family="sans-serif" font-size="13">',
           '<rect width="100%" height="100%" fill="white"/>',
           f'<text x="{ox}" y="22" font-size="16" font-weight="bold">{m["placa"]}: dois andares (medidas em mm)</text>']
    X = lambda x: ox + (x - x0) * S
    Y = lambda y: oy + (y + 2) * S
    # ---- vista de cima: contornos dos dois andares, furos e interligação
    out.append(f'<text x="{ox}" y="{oy - 4}" fill="#555">Vista de cima</text>')
    for (q, c), cor in zip((("baixo", cb), ("cima", cc)), ("#3a6", "#36c")):
        out.append(f'<rect x="{X(c[0]):.1f}" y="{Y(c[1]):.1f}" width="{(c[2] - c[0]) * S:.1f}" height="{(c[3] - c[1]) * S:.1f}" '
                   f'fill="{cor}" fill-opacity="0.12" stroke="{cor}" stroke-width="2"/>')
        out.append(f'<text x="{X(c[2]) + 6:.1f}" y="{Y(c[1]) + (16 if q == "baixo" else 34):.1f}" fill="{cor}">andar de {q}: '
                   f'{c[2] - c[0]:.0f} × {c[3] - c[1]:.0f}</text>')
    for fx, fy in m["furos"]:
        out.append(f'<circle cx="{X(fx):.1f}" cy="{Y(fy):.1f}" r="{1.6 * S:.1f}" fill="white" stroke="#000" stroke-width="1.5"/>')
    for q, cor in (("baixo", "#3a6"), ("cima", "#36c")):
        for fx, fy in m.get("furos_so_de", {}).get(q, []):
            out.append(f'<circle cx="{X(fx):.1f}" cy="{Y(fy):.1f}" r="{1.6 * S:.1f}" fill="white" stroke="{cor}" stroke-width="2.5"/>')
    out.append(f'<text x="{X(x1) + 6:.1f}" y="{Y(cc[1]) + 52:.1f}" fill="#000">○ furos M3 nos dois andares</text>')
    out.append(f'<text x="{X(x1) + 6:.1f}" y="{Y(cc[1]) + 70:.1f}" fill="#3a6">○ furo só do andar de baixo (espaçador do fundo)</text>')
    # ---- vista lateral (corte), de baixo para cima
    out.append(f'<text x="{ox}" y="{lat_y - 10}" fill="#555">Vista lateral (fundo da caixa embaixo)</text>')
    Z = lambda z: lat_y + (total - z) * S      # z = altura a partir do fundo da caixa
    def placa(z, c, cor, nome):
        out.append(f'<rect x="{X(c[0]):.1f}" y="{Z(z + e):.1f}" width="{(c[2] - c[0]) * S:.1f}" height="{e * S:.1f}" fill="{cor}"/>')
        out.append(f'<text x="{X(x1) + 60:.1f}" y="{Z(z + e / 2) + 4:.1f}" fill="{cor}">{nome}</text>')
    def zona(za, zb, c, cor, txt):
        out.append(f'<rect x="{X(c[0]) + 4:.1f}" y="{Z(zb):.1f}" width="{(c[2] - c[0]) * S - 8:.1f}" height="{(zb - za) * S:.1f}" '
                   f'fill="{cor}" fill-opacity="0.15" stroke="{cor}" stroke-dasharray="4 3"/>')
        out.append(f'<text x="{X(c[0]) + 10:.1f}" y="{Z((za + zb) / 2) + 4:.1f}" fill="{cor}">{txt}</text>')
    zb = base; zc = base + e + g
    out.append(f'<line x1="{X(x0) - 20:.1f}" y1="{Z(0):.1f}" x2="{X(x1) + 20:.1f}" y2="{Z(0):.1f}" stroke="#000" stroke-width="3"/>')
    out.append(f'<line x1="{X(x0) - 20:.1f}" y1="{Z(total):.1f}" x2="{X(x1) + 20:.1f}" y2="{Z(total):.1f}" stroke="#000" stroke-width="3" stroke-dasharray="8 4"/>')
    out.append(f'<text x="{X(x1) + 60:.1f}" y="{Z(0) + 4:.1f}">fundo da caixa</text>')
    out.append(f'<text x="{X(x1) + 60:.1f}" y="{Z(total) + 4:.1f}">tampa</text>')
    zona(zb - t["baixo"], zb, cb, "#3a6", f"peças e todos os conectores do chicote (até ~{t['baixo']:.0f})")
    placa(zb, cb, "#2a5", "andar de baixo (potência), peças viradas para baixo")
    zona(zb + e, zc, cc, "#888", f"só a interligação e pontas de pinos ({g:.0f})")
    placa(zc, cc, "#25b", "andar de cima (lógica), peças para cima")
    zona(zc + e, zc + e + t["cima"], cc, "#36c", f"ESP32 e USB-C vertical (até ~{t['cima']:.0f})")
    for fx, _ in m["furos"]:                   # colunas de espaçadores
        for za, zb_, cor in ((0, zb, "#a70"), (zb + e, zc, "#c90")):
            out.append(f'<rect x="{X(fx) - 2.75 * S:.1f}" y="{Z(zb_):.1f}" width="{5.5 * S:.1f}" height="{(zb_ - za) * S:.1f}" '
                       f'fill="{cor}" fill-opacity="0.8"/>')
    # cotas
    xc = ox - 30
    for za, zb_, txt in ((0, base, f"{base:.0f}"), (base, base + e, f"{e}"), (base + e, zc, f"{g:.0f}"), (zc, zc + e, f"{e}"),
                         (zc + e, total, f"{total - zc - e:.1f}")):
        out.append(f'<line x1="{xc}" y1="{Z(za):.1f}" x2="{xc}" y2="{Z(zb_):.1f}" stroke="#000"/>')
        out.append(f'<line x1="{xc - 4}" y1="{Z(za):.1f}" x2="{xc + 4}" y2="{Z(za):.1f}" stroke="#000"/>')
        out.append(f'<text x="{xc - 6}" y="{Z((za + zb_) / 2) + 4:.1f}" text-anchor="end">{txt}</text>')
    out.append(f'<text x="{ox}" y="{Z(0) + 30:.1f}">Altura interna da caixa: ~{total:.0f} mm.</text>')
    out.append(f'<text x="{ox}" y="{Z(0) + 50:.1f}">Espaçadores: M3 × {base:.0f} do fundo até o andar de baixo (escuro), '
               f'M3 × {g:.0f} entre os andares (claro); parafuso M3 por cima.</text>')
    out.append(f'<text x="{ox}" y="{Z(0) + 70:.1f}">Planta da caixa: {x1 - x0:.0f} × {y1 + 2:.0f} mm de placa, mais a folga das paredes e dos plugues.</text>')
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    for pasta in (os.path.join(AQUI, "controladora"),):
        arq = os.path.join(pasta, "renders", "medidas.json")
        if os.path.exists(arq):
            m = json.load(open(arq, encoding="utf-8"))
            if "contornos" in m:
                open(os.path.join(pasta, "renders", "montagem.svg"), "w", encoding="utf-8").write(svg(m))
                print("montagem:", os.path.join(pasta, "renders", "montagem.svg"))
