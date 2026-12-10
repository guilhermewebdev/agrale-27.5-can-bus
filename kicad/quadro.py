"""Quadro impresso que segura os dois andares dentro da caixa de alumínio, sem furar a caixa (2026-12-10).

O quadro é um "cartucho": base, anel do meio e anel de cima, empilhados e presos por 4 parafusos M3 nos cantos (fora
das placas), com as duas placas no meio. Montado fora da caixa, entra inteiro na Hammond; a tampa aperta o cartucho
contra o fundo (o quadro apoia duro no fundo; em cima, almofadas de borracha dão a pré-carga). Nada fura a caixa: as
abas laterais encostam nas paredes e posicionam o cartucho.

  - base: piso, paredes até o andar de baixo (abertas no lado dos conectores, por onde passam plugues e fios), ressalto
    com tira de borracha sob as bordas do andar de baixo, colunas dos furos (inserto M3 de latão prensado a quente),
    poste com ponta de silicone sob o andar de baixo (Apoio_Pilar da placa) e viga que segura a borda do andar de cima
    onde ele passa do de baixo;
  - meio: anel entre os andares (borracha nas duas faces), apertando a borda de cima do andar de baixo e a de baixo do
    de cima; tubos espaçadores dos furos comuns às duas placas;
  - topo: anel sobre a borda do andar de cima; almofadas de borracha em cima recebem a tampa.

Borracha: tira adesiva de EPDM ou silicone de 1,5 mm × 3 mm (vibracao.FAIXA_BORDA), comprimida ~25 % pelas alturas do
desenho. Impressão em ASA (ou PETG se a caixa não passar de ~60 °C), 4 perímetros, 40 % de preenchimento.

Medidas da caixa (CAIXA_*): desenho da Hammond 1590 de 120 × 120 × 38 mm. CONFERIR NA CAIXA COMPRADA: altura interna
até a face da tampa, inclinação das paredes, posição e diâmetro dos ressaltos dos parafusos da tampa e onde fica o
prensa-cabo; depois é só mudar os parâmetros no topo do quadro.scad (ou aqui) e renderizar de novo.

Uso: ./ferramentas.sh python3 kicad/quadro.py   ->  kicad/fabricacao/quadro/quadro.scad (+ STL com --stl, pela
     imagem openscad/openscad no Docker, e a vista explodida em PNG; só a vista: --stl --previa)
"""
import json
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import vibracao  # noqa: E402

SAIDA = os.path.join(AQUI, "fabricacao", "quadro")

# ------------------------------------------------------------------ caixa (conferir na caixa comprada)
CAIXA_INT = (113.0, 113.0)     # mm por dentro, no fundo
CAIXA_ALT = 33.5               # do fundo à face da tampa fechada
RESSALTO_D = 9.0               # ressaltos dos parafusos da tampa, nos cantos de dentro
RESSALTO_RECUO = 5.5           # centro do ressalto a partir das duas paredes
# ------------------------------------------------------------------ montagem
PAREDE = 2.4                   # espessura das paredes do quadro
PISO = 1.6
FOLGA = 0.5                    # entre a borda da placa e a parede do quadro
BORRACHA = 1.5                 # tira de EPDM/silicone, sem comprimir
COMPRESSAO = 0.25
FOLGA_PECAS = 1.0              # entre a peça mais alta da face de baixo e o piso
ALMOFADA = 1.5                 # almofadas de borracha entre o topo do quadro e a tampa


def ler():
    import pcbnew
    import gerar_pcb as gp
    dados = {}
    for qual in ("baixo", "cima"):
        b = pcbnew.LoadBoard(os.path.join(AQUI, f"agrale-{qual}.kicad_pcb"))
        bb = b.GetBoardEdgesBoundingBox()
        c = [pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())]
        furos, postes, conectores, inter = [], [], [], []
        for fp in b.GetFootprints():
            nome = fp.GetFPID().GetLibItemName().wx_str()
            p = fp.GetPosition()
            xy = (round(pcbnew.ToMM(p.x), 2), round(pcbnew.ToMM(p.y), 2))
            if nome.startswith(vibracao.FURO):
                furos.append(xy)
            elif nome.startswith(vibracao.PILAR):
                postes.append(xy)
            else:
                fp.BuildCourtyardCaches()
                cy = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
                r = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)
                caixa = [round(pcbnew.ToMM(v), 2) for v in (r.GetLeft(), r.GetTop(), r.GetRight(), r.GetBottom())]
                if nome.startswith(vibracao.CONECTORES):
                    conectores.append(caixa)
                elif nome.startswith(("PinHeader", "PinSocket", "Interliga")):
                    inter.append(caixa)
        dados[qual] = dict(contorno=[round(v, 2) for v in c], furos=furos, postes=postes, conectores=conectores, inter=inter)
    dados["alturas"] = dict(pecas_baixo=gp.ALTURA_PECAS["baixo"], pecas_cima=gp.ALTURA_PECAS["cima"],
                            espessura=gp.ESPESSURA, entre=gp.ESPACO_ANDARES)
    return dados


def scad(d):
    cb, cc = d["baixo"]["contorno"], d["cima"]["contorno"]
    comuns = [f for f in d["baixo"]["furos"] if f in d["cima"]["furos"]]
    so_b = [f for f in d["baixo"]["furos"] if f not in comuns]
    so_c = [f for f in d["cima"]["furos"] if f not in comuns]
    a = d["alturas"]
    # placa em coordenadas do KiCad (y para baixo) -> OpenSCAD (y para cima): Y = -y
    def pt(p):
        return f"[{p[0]:.2f}, {-p[1]:.2f}]"

    def ret(c):
        return f"[{c[0]:.2f}, {-c[3]:.2f}, {c[2]:.2f}, {-c[1]:.2f}]"     # [x0, y0, x1, y1] com y para cima

    L = [
        "// Quadro impresso dos dois andares (gerado por kicad/quadro.py a partir das placas; não editar os dados)",
        "// Medidas da caixa: desenho da Hammond 1590 120x120x38 -- CONFERIR NA CAIXA COMPRADA e ajustar aqui.",
        "$fn = 48;",
        f"caixa_int = [{CAIXA_INT[0]}, {CAIXA_INT[1]}];  caixa_alt = {CAIXA_ALT};",
        f"ressalto_d = {RESSALTO_D};  ressalto_recuo = {RESSALTO_RECUO};",
        f"parede = {PAREDE};  piso = {PISO};  folga = {FOLGA};  faixa = {vibracao.FAIXA_BORDA};",
        f"borracha = {BORRACHA};  compressao = {COMPRESSAO};  almofada = {ALMOFADA};",
        f"pecas_baixo = {a['pecas_baixo']};  pecas_cima = {a['pecas_cima']};  esp = {a['espessura']};  entre = {a['entre']};",
        f"folga_pecas = {FOLGA_PECAS};",
        "",
        "// dados das placas (mm, y para cima)",
        f"placa_baixo = {ret(cb)};",
        f"placa_cima = {ret(cc)};",
        f"furos_comuns = [{', '.join(pt(f) for f in comuns)}];",
        f"furos_so_baixo = [{', '.join(pt(f) for f in so_b)}];",
        f"furos_so_cima = [{', '.join(pt(f) for f in so_c)}];",
        f"postes = [{', '.join(pt(f) for f in d['baixo']['postes'])}];",
        f"conectores = [{', '.join(ret(c) for c in d['baixo']['conectores'])}];",
        f"interligacao = [{', '.join(ret(c) for c in d['baixo']['inter'] + d['cima']['inter'])}];",
        "",
        open(os.path.join(AQUI, "quadro_modelo.scad"), encoding="utf-8").read(),
    ]
    return "\n".join(L)


def renderizar(arq):
    pasta = os.path.dirname(arq)
    img = "openscad/openscad:latest"
    if "--previa" in sys.argv:
        return previa(pasta)
    for parte in ("base", "meio", "topo", "espacadores"):
        subprocess.run(["docker", "run", "--rm", "-u", f"{os.getuid()}:{os.getgid()}", "-v", f"{pasta}:/w", "-w", "/w", img,
                        "openscad", "-o", f"quadro-{parte}.stl", "-D", f'parte="{parte}"', "quadro.scad"], check=True)
    previa(pasta)


def _stl(arq):
    import numpy as np
    v = [list(map(float, l.split()[1:4])) for l in open(arq) if l.lstrip().startswith("vertex")]
    return np.array(v).reshape(-1, 3, 3)


def previa(pasta):
    """Vista explodida (base, placas, anel do meio, anel de cima) em PNG, a partir dos STL (matplotlib)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    d = json.load(open(os.path.join(pasta, "quadro.json")))
    a = d["alturas"]
    bc = BORRACHA * (1 - COMPRESSAO)
    z_b = PISO + a["pecas_baixo"] + FOLGA_PECAS
    z_c = z_b + a["espessura"] + a["entre"]
    z_meio0 = z_b + a["espessura"] + bc
    z_topo1 = CAIXA_ALT - ALMOFADA * (1 - COMPRESSAO)
    fig = plt.figure(figsize=(12, 10))
    ax = fig.add_subplot(111, projection="3d")
    sobe = {"base": 0, "meio": 18, "topo": 36}
    for parte, cor, z0, inverte in (("base", "#e8892b", 0, False), ("meio", "#e8c22b", z_meio0, False),
                                    ("topo", "#c9b37a", z_topo1, True)):
        t = _stl(os.path.join(pasta, f"quadro-{parte}.stl"))
        if inverte:
            t[:, :, 2] = -t[:, :, 2]
        t[:, :, 2] += z0 + sobe[parte]
        ax.add_collection3d(Poly3DCollection(t, facecolors=cor, edgecolors=cor, linewidths=0.05, alpha=0.95, shade=True))
    for qual, z, dz in (("baixo", z_b, 9), ("cima", z_c, 27)):
        x0, y0, x1, y1 = d[qual]["contorno"]
        Y0, Y1 = -y1, -y0
        e = a["espessura"]
        caixa = np.array([[[x0, Y0, z + dz], [x1, Y0, z + dz], [x1, Y1, z + dz], [x0, Y1, z + dz]],
                          [[x0, Y0, z + dz + e], [x1, Y0, z + dz + e], [x1, Y1, z + dz + e], [x0, Y1, z + dz + e]]])
        ax.add_collection3d(Poly3DCollection(list(caixa), facecolor="#1f7a3a", alpha=0.55))
    ax.set_xlim(-10, 110); ax.set_ylim(-100, 10); ax.set_zlim(0, 80)
    ax.set_box_aspect((120, 110, 80)); ax.view_init(28, -60); ax.set_axis_off()
    ax.set_title("Quadro impresso (vista explodida): base, andar de baixo, anel do meio, andar de cima, anel de cima")
    plt.savefig(os.path.join(pasta, "quadro-explodida.png"), dpi=110, bbox_inches="tight")


def main():
    os.makedirs(SAIDA, exist_ok=True)
    arq = os.path.join(SAIDA, "quadro.scad")
    if "--stl" not in sys.argv or not os.path.exists(arq):
        d = ler()
        with open(os.path.join(SAIDA, "quadro.json"), "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1)
        with open(arq, "w", encoding="utf-8") as f:
            f.write(scad(d))
        print(f"quadro: {arq}")
    if "--stl" in sys.argv:
        renderizar(arq)
        print(f"quadro: STL e PNG em {SAIDA}")


if __name__ == "__main__":
    main()
