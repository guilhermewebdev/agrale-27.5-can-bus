"""Desenho da montagem dos dois andares de cada caixa (vista de cima e vista lateral, com as medidas da pilha),
a partir de renders/medidas.json gravado por gerar_pcb.py. Saída: renders/montagem.svg de cada caixa.
  python3 kicad/montagem_andares.py
"""
import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
# ilhós de silicone M3 (amortecedor de controladora de drone) pela altura total do anúncio: cabeça ~1 mm + canaleta da
# placa (1,6) + corpo. Embaixo a mais alta (menos espaçador rígido), em cima a mais baixa (pouca altura até a tampa).
ILHOS_BAIXO, ILHOS_CIMA = 10.0, 4.5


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
    quadro = m.get("quadro", False)
    if quadro:
        for px, py in m.get("postes", []):
            out.append(f'<rect x="{X(px) - 2 * S:.1f}" y="{Y(py) - 2 * S:.1f}" width="{4 * S:.1f}" height="{4 * S:.1f}" fill="#bbb" stroke="#000"/>')
        out.append(f'<text x="{X(x1) + 6:.1f}" y="{Y(cc[1]) + 52:.1f}" fill="#000">○ furo dos dois andares (coluna do quadro impresso)</text>')
        out.append(f'<text x="{X(x1) + 6:.1f}" y="{Y(cc[1]) + 70:.1f}" fill="#3a6">○ furo só do andar de baixo (coluna do quadro)</text>')
        out.append(f'<text x="{X(x1) + 6:.1f}" y="{Y(cc[1]) + 88:.1f}" fill="#555">borda de 3 mm sem peças: apoio na borracha do quadro</text>')
    else:
        out.append(f'<text x="{X(x1) + 6:.1f}" y="{Y(cc[1]) + 52:.1f}" fill="#000">○ furos de 4,2 mm (ilhós) nos dois andares</text>')
        out.append(f'<text x="{X(x1) + 6:.1f}" y="{Y(cc[1]) + 70:.1f}" fill="#3a6">○ furo só do andar de baixo (ilhós + espaçador do fundo)</text>')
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
    def cotas():
        xc = ox - 30
        for za, zb_, txt in ((0, base, f"{base:.0f}"), (base, base + e, f"{e}"), (base + e, zc, f"{g:.0f}"), (zc, zc + e, f"{e}"),
                             (zc + e, total, f"{total - zc - e:.1f}")):
            out.append(f'<line x1="{xc}" y1="{Z(za):.1f}" x2="{xc}" y2="{Z(zb_):.1f}" stroke="#000"/>')
            out.append(f'<line x1="{xc - 4}" y1="{Z(za):.1f}" x2="{xc + 4}" y2="{Z(za):.1f}" stroke="#000"/>')
            out.append(f'<text x="{xc - 6}" y="{Z((za + zb_) / 2) + 4:.1f}" text-anchor="end">{txt}</text>')
    out.append(f'<line x1="{X(x0) - 20:.1f}" y1="{Z(0):.1f}" x2="{X(x1) + 20:.1f}" y2="{Z(0):.1f}" stroke="#000" stroke-width="3"/>')
    out.append(f'<line x1="{X(x0) - 20:.1f}" y1="{Z(total):.1f}" x2="{X(x1) + 20:.1f}" y2="{Z(total):.1f}" stroke="#000" stroke-width="3" stroke-dasharray="8 4"/>')
    out.append(f'<text x="{X(x1) + 60:.1f}" y="{Z(0) + 4:.1f}">fundo da caixa</text>')
    out.append(f'<text x="{X(x1) + 60:.1f}" y="{Z(total) + 4:.1f}">tampa</text>')
    zona(zb - t["baixo"], zb, cb, "#3a6", f"peças e todos os conectores do chicote (até ~{t['baixo']:.0f})")
    placa(zb, cb, "#2a5", "andar de baixo (potência), peças viradas para baixo")
    zona(zb + e, zc, cc, "#888", f"só a interligação e pontas de pinos ({g:.0f})")
    placa(zc, cc, "#25b", "andar de cima (lógica), peças para cima")
    zona(zc + e, zc + e + t["cima"], cc, "#36c", f"peças da lógica (até ~{t['cima']:.0f})" if quadro or not m.get("modulo", True)
         else f"ESP32 (antena externa) e conector de gravação (até ~{t['cima']:.0f})")
    if quadro:
        # quadro impresso: as placas apoiadas pela borda numa borracha, entre a base, o anel do meio e o de cima
        for c_, z_ in ((cb, zb), (cc, zc)):
            for xa in (c_[0], c_[2]):
                for za, zb_, cor in ((z_ - 1.5, z_, "#222"), (z_ + e, z_ + e + 1.5, "#222")):
                    out.append(f'<rect x="{X(xa) - 3 * S:.1f}" y="{Z(zb_):.1f}" width="{6 * S:.1f}" height="{(zb_ - za) * S:.1f}" fill="{cor}"/>')
        for xa, sx in ((x0, -1), (x1, 1)):
            out.append(f'<rect x="{X(xa) + (sx * 3 * S if sx > 0 else -5.4 * S):.1f}" y="{Z(total):.1f}" width="{2.4 * S:.1f}" '
                       f'height="{total * S:.1f}" fill="#c8a" fill-opacity="0.6"/>')
        for fx, _ in m["furos"]:                   # colunas do quadro nos furos: da base até o andar de cima
            out.append(f'<rect x="{X(fx) - 2.5 * S:.1f}" y="{Z(zc):.1f}" width="{5 * S:.1f}" height="{zc * S:.1f}" fill="#c8a" fill-opacity="0.6"/>')
        cotas()
        out.append(f'<text x="{ox}" y="{Z(0) + 30:.1f}">Altura interna da caixa: ~{total:.0f} mm.</text>')
        out.append(f'<text x="{ox}" y="{Z(0) + 50:.1f}">Quadro impresso (rosa): base, anel do meio e anel de cima com 4 parafusos M3 nos cantos; '
                   f'cada placa presa pela borda entre duas tiras de borracha EPDM de 1,5 mm (preto). Sem furo na caixa além do prensa-cabo.</text>')
        out.append(f'<text x="{ox}" y="{Z(0) + 70:.1f}">Planta: {x1 - x0:.0f} × {y1 + 2:.0f} mm de placa, mais as paredes do quadro (2,4 mm) e a folga.</text>')
        out.append("</svg>")
        return "\n".join(out)
    # colunas: parafuso M3 longo preso no fundo; espaçador rígido até a ilhós de silicone do andar de baixo; tubo entre as
    # cabeças das duas ilhós; ilhós do andar de cima com o corpo para cima e porca. As placas só encostam no silicone.
    IB, IC, CAB = ILHOS_BAIXO - 2.6, ILHOS_CIMA - 2.6, 1.0     # corpo de cada ilhós fora da placa e cabeça (mm)
    for fx, _ in m["furos"]:
        for za, zb_, cor, lw in ((0, zb - IB, "#a70", 5.5), (zb - IB, zb, "#f80", 6.0), (zb + e, zb + e + CAB, "#f80", 6.0),
                                 (zb + e + CAB, zc - CAB, "#c90", 5.5), (zc - CAB, zc, "#f80", 6.0),
                                 (zc + e, zc + e + IC, "#f80", 6.0), (zc + e + IC, zc + e + IC + 2.4, "#555", 5.5)):
            out.append(f'<rect x="{X(fx) - lw / 2 * S:.1f}" y="{Z(zb_):.1f}" width="{lw * S:.1f}" height="{(zb_ - za) * S:.1f}" '
                       f'fill="{cor}" fill-opacity="0.85"/>')
        out.append(f'<line x1="{X(fx):.1f}" y1="{Z(0):.1f}" x2="{X(fx):.1f}" y2="{Z(zc + e + IC + 2.4):.1f}" stroke="#222" stroke-width="1.5"/>')
    cotas()
    out.append(f'<text x="{ox}" y="{Z(0) + 30:.1f}">Altura interna da caixa: ~{total:.0f} mm.</text>')
    out.append(f'<text x="{ox}" y="{Z(0) + 50:.1f}">Coluna (um parafuso M3 preso no fundo): espaçador rígido M3 × {base - IB:.0f} (marrom), '
               f'ilhós de silicone M3×{ILHOS_BAIXO:g} no andar de baixo e M3×{ILHOS_CIMA:g} no de cima (laranja), '
               f'tubo de {g - 2 * CAB:.0f} mm entre as cabeças (ocre) e porca.</text>')
    out.append(f'<text x="{ox}" y="{Z(0) + 70:.1f}">Planta da caixa: {x1 - x0:.0f} × {y1 + 2:.0f} mm de placa, mais a folga das paredes e dos plugues.</text>')
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    for pasta in (AQUI, os.path.join(AQUI, "frente")):
        arq = os.path.join(pasta, "renders", "medidas.json")
        if os.path.exists(arq):
            m = json.load(open(arq, encoding="utf-8"))
            if "cima" in m.get("contornos", {}):        # caixa de um andar só (frente simples): sem pilha para desenhar
                open(os.path.join(pasta, "renders", "montagem.svg"), "w", encoding="utf-8").write(svg(m))
                print("montagem:", os.path.join(pasta, "renders", "montagem.svg"))
