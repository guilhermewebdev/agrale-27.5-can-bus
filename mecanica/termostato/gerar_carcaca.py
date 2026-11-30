#!/usr/bin/env python3
"""Carcaça de termostato em linha para a mangueira de 3/4" da Agrale 27.5 (motor 2 tempos a carburador).

Termostato: o de motor de popa Yamaha 2 tempos (6E5-12411-30, 50 °C; equivalentes 688-12411, 6H3-12411,
Sierra 18-3622, GHmarine 18-3540), vendido no Brasil em lojas náuticas. A aba metálica do termostato, sobre a
junta Yamaha 688-12414 (ou de papelão hidráulico), fica presa entre as duas metades: é a vedação entre a entrada
e a saída. Um anel de borracha externo veda a carcaça para fora.

Peça feita em TORNO MANUAL: cada metade é um perfil de revolução. Fora do torno só há os 4 furos dos parafusos
(furadeira, com as metades presas juntas) e a sangria (um rasgo de lima na face de saída e na parede do rebaixo,
mais um recorte na junta). A carcaça é presa no quadro por uma abraçadeira tipo "P" com borracha.

Saídas em mecanica/termostato/saida/ (fora do git): desenho_torno.pdf (cotado, para o torneiro), STEP de cada
metade (CNC/CAD), STL (protótipo impresso), montagem.step e imagens (vista e corte).
Uso: ./ferramentas.sh /opt/cad/bin/python mecanica/termostato/gerar_carcaca.py

As medidas do termostato marcadas PROVISÓRIO vêm de anúncio ou estimativa: medir a peça e corrigir antes de usinar.
"""
import math
import os
import subprocess

import cadquery as cq

AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(AQUI, "saida")

# ------------------------------------------------------------------ mangueira (medida da moto)
MANG_DI = 19.05            # mangueira de 3/4"
BICO_DE = 19.4             # diâmetro do tubo do bico (leve aperto na mangueira)
BICO_RESSALTO = 21.0       # ressaltos que seguram a mangueira
BICO_DI = 15.5             # passagem interna do bico
BICO_COMPR = 28.0          # comprimento do bico (não entra no limite de 10 cm)

# ------------------------------------------------------------------ termostato Yamaha 6E5-12411-30 (50 °C)
T_ABA_D = 34.0             # diâmetro externo da aba (anúncio: 34 mm)
T_PASSAGEM = 27.0          # passagem da válvula (anúncio: 27 mm)
T_ALTURA = 17.0            # altura total (anúncio: 17 mm)
T_ABA_E = 1.2              # PROVISÓRIO: espessura da aba metálica
T_CERA_ALT = 12.0          # PROVISÓRIO: altura abaixo da aba (elemento de cera, vai na entrada, lado do motor)
T_CERA_D = 22.0            # PROVISÓRIO: maior diâmetro abaixo da aba
T_VALV_ALT = T_ALTURA - T_CERA_ALT - T_ABA_E   # altura acima da aba (lado da saída)
T_CURSO = 6.0              # PROVISÓRIO: curso de abertura (folga dada dos dois lados)
JUNTA_E = 0.8              # junta 688-12414 (ou papelão hidráulico de 0,8 mm)
JUNTA_APERTO = 0.25        # compressão da junta

# ------------------------------------------------------------------ carcaça
PAREDE = 4.0
CAV = 30.0                 # cavidades dos dois lados (deixa 2 mm de apoio para a aba de 34 mm)
FLANGE_D = 66.0            # diâmetro das abas de fixação
FLANGE_E = 8.0             # espessura de cada aba
PARAF_N, PARAF_CIRC = 4, 54.0
PARAF_PASSANTE = 4.5       # M4 passante na metade de entrada
PARAF_ROSCA = 3.3          # furo para rosca M4 na metade de saída
ORING_DI, ORING_SECAO = 40.0, 2.0   # anel externo (40 × 2 mm, EPDM)
SANGRIA = 1.5              # rasgo de sangria (lima): ~2 mm²
FOLGA_ABA = 0.15           # folga radial da aba no rebaixo
COMPR_MAX, DIAM_MAX = 100.0, 100.0   # limites medidos na moto (comprimento sem os bicos; diâmetro)

assento = T_ABA_E + JUNTA_E * (1 - JUNTA_APERTO)     # profundidade do rebaixo da aba na metade de entrada
LA = PAREDE + T_CERA_ALT + T_CURSO + 2 + assento      # metade de entrada (lado do motor)
LB = PAREDE + max(T_VALV_ALT, 1) + T_CURSO + 2        # metade de saída (lado do radiador)
CORPO_D = max(CAV, T_ABA_D, ORING_DI + 2 * ORING_SECAO * 1.35) + 2 * PAREDE
R_REB = T_ABA_D / 2 + FOLGA_ABA


def conferir():
    assert CAV > T_CERA_D + 2 and CAV > T_PASSAGEM + 2, "cavidade apertada para o termostato"
    assert (T_ABA_D - CAV) / 2 >= 1.5, "pouco apoio para a aba do termostato"
    assert T_VALV_ALT >= 0, "medidas do termostato incoerentes (altura total)"
    assert LA + LB <= COMPR_MAX, f"carcaça com {LA + LB:.0f} mm passa do limite de {COMPR_MAX:.0f} mm"
    assert FLANGE_D <= DIAM_MAX, "carcaça larga demais"
    assert ORING_DI > 2 * R_REB + 2 * SANGRIA + 1, "o anel externo precisa ficar fora do rebaixo e da sangria"
    assert PARAF_CIRC / 2 - PARAF_PASSANTE / 2 - 1.5 > ORING_DI / 2 + ORING_SECAO * 1.35, "parafusos em cima do anel"
    assert FLANGE_D / 2 - PARAF_CIRC / 2 - PARAF_PASSANTE / 2 >= 3, "parafusos perto demais da borda da aba"


# ------------------------------------------------------------------ perfis de torno (r, z): os mesmos para o 3D e o desenho
def perfil_bico(z_base, sentido):
    """Contorno externo do bico, da base até a ponta; ressaltos em rampa para a ponta (a mangueira entra e não sai)."""
    pts = [(BICO_DE / 2, z_base)]
    for frac in (0.25, 0.65):
        zc = z_base + sentido * BICO_COMPR * frac
        pts += [(BICO_DE / 2, zc), (BICO_RESSALTO / 2, zc), (BICO_DE / 2, zc + sentido * 3.0)]
    pts.append((BICO_DE / 2, z_base + sentido * BICO_COMPR))
    return pts


def perfis_entrada():
    ext = [(0, -BICO_COMPR)] + list(reversed(perfil_bico(0, -1))) + [
        (CORPO_D / 2, 0), (CORPO_D / 2, LA - FLANGE_E), (FLANGE_D / 2, LA - FLANGE_E), (FLANGE_D / 2, LA), (0, LA)]
    ext = [ext[0]] + [p for p in ext[1:] if p != ext[0]]
    furo = [(0, -BICO_COMPR - 1), (BICO_DI / 2, -BICO_COMPR - 1), (BICO_DI / 2, PAREDE), (CAV / 2, PAREDE),
            (CAV / 2, LA - assento), (R_REB, LA - assento), (R_REB, LA + 1), (0, LA + 1)]
    canal = [(ORING_DI / 2, LA - ORING_SECAO * 0.75), (ORING_DI / 2 + ORING_SECAO * 1.35, LA - ORING_SECAO * 0.75),
             (ORING_DI / 2 + ORING_SECAO * 1.35, LA + 1), (ORING_DI / 2, LA + 1)]
    return ext, furo, canal


def perfis_saida():
    zt = LA + LB
    ext = [(0, LA), (FLANGE_D / 2, LA), (FLANGE_D / 2, LA + FLANGE_E), (CORPO_D / 2, LA + FLANGE_E), (CORPO_D / 2, zt)] + \
        perfil_bico(zt, +1) + [(0, zt + BICO_COMPR)]
    furo = [(0, LA - 1), (CAV / 2, LA - 1), (CAV / 2, zt - PAREDE), (BICO_DI / 2, zt - PAREDE),
            (BICO_DI / 2, zt + BICO_COMPR + 1), (0, zt + BICO_COMPR + 1)]
    return ext, furo


# ------------------------------------------------------------------ sólidos
def revolver(pontos):
    return cq.Workplane("XZ").polyline(pontos).close().revolve(360, (0, 0, 0), (0, 1, 0))


def furos_parafuso(peca, z, diam):
    pts = [(PARAF_CIRC / 2 * math.cos(2 * math.pi * k / PARAF_N + math.pi / 4),
            PARAF_CIRC / 2 * math.sin(2 * math.pi * k / PARAF_N + math.pi / 4)) for k in range(PARAF_N)]
    return peca.cut(cq.Workplane("XY").workplane(offset=z - 50).pushPoints(pts).circle(diam / 2).extrude(100))


def caixa(x0, x1, y, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y, z1 - z0, centered=(False, True, False)).translate((x0, 0, z0))


def metade_entrada():
    ext, furo, canal = perfis_entrada()
    corpo = revolver(ext).cut(revolver(furo)).cut(revolver(canal))
    # sangria: rasgo de lima subindo pela parede do rebaixo (a junta recortada leva o líquido até ele)
    corpo = corpo.cut(caixa(R_REB - 0.2, R_REB + SANGRIA, SANGRIA, LA - assento - 0.01, LA + 1))
    return furos_parafuso(corpo, LA, PARAF_PASSANTE)


def metade_saida():
    ext, furo = perfis_saida()
    corpo = revolver(ext).cut(revolver(furo))
    # sangria: rasgo de lima na face, da cavidade até além da borda da aba
    corpo = corpo.cut(caixa(CAV / 2 - 0.5, R_REB + SANGRIA, SANGRIA, LA - 0.01, LA + SANGRIA))
    return furos_parafuso(corpo, LA, PARAF_ROSCA)


def termostato_ilustrativo():
    z0 = LA - T_ABA_E
    aba = cq.Workplane("XY").workplane(offset=z0).circle(T_ABA_D / 2).circle(T_PASSAGEM / 2).extrude(T_ABA_E)
    cera = cq.Workplane("XY").workplane(offset=z0 - T_CERA_ALT).circle(T_CERA_D / 2 - 4).extrude(T_CERA_ALT)
    valv = cq.Workplane("XY").workplane(offset=z0 - 1).circle(T_PASSAGEM / 2 + 0.5).extrude(1)
    ponte = cq.Workplane("XY").workplane(offset=LA).rect(T_PASSAGEM, 3).extrude(max(T_VALV_ALT, 1))
    return aba.union(cera).union(valv).union(ponte)


# ------------------------------------------------------------------ desenho de torno (PDF cotado)
def desenho_torno(caminho):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Polygon

    AZUL = "#14a"

    def meia_secao(ax, ext, furos, titulo, cotas_d, cotas_z):
        """Corte pelo eixo (eixo da peça na horizontal): material hachurado, furos em branco, cotas Ø e de comprimento."""
        for sinal in (1, -1):
            ax.add_patch(Polygon([(z, sinal * r) for r, z in ext], closed=True, facecolor="#dde3ea", edgecolor="black",
                                 lw=0.9, hatch="////"))
            for f in furos:
                ax.add_patch(Polygon([(z, sinal * r) for r, z in f], closed=True, facecolor="white", edgecolor="black", lw=0.9))
        ax.axhline(0, color="#c33", lw=0.6, ls="-.")
        zmin = min(z for r, z in ext); zmax = max(z for r, z in ext); rmax = max(r for r, z in ext)
        for i, (d, z, txt) in enumerate(cotas_d):
            ax.annotate("", (z, d / 2), (z, -d / 2), arrowprops=dict(arrowstyle="<->", lw=0.7, color=AZUL))
            ax.text(z + 0.5, -d / 2 + 1, f"Ø{d:.2f}".replace(".", ",") + (f" {txt}" if txt else ""),
                    fontsize=6.5, color=AZUL, rotation=90, va="bottom")
        for i, (z0, z1, txt) in enumerate(cotas_z):
            y = -rmax - 5 - 5 * i
            ax.annotate("", (z0, y), (z1, y), arrowprops=dict(arrowstyle="<->", lw=0.7, color=AZUL))
            ax.plot([z0, z0], [y - 1, -rmax], color=AZUL, lw=0.3); ax.plot([z1, z1], [y - 1, -rmax], color=AZUL, lw=0.3)
            ax.text((z0 + z1) / 2, y + 0.8, f"{abs(z1 - z0):.2f}".replace(".", ",") + (f" {txt}" if txt else ""),
                    fontsize=6.5, color=AZUL, ha="center")
        ax.set_xlim(zmin - 4, zmax + 4); ax.set_ylim(-rmax - 6 - 5 * len(cotas_z), rmax + 6)
        ax.set_aspect("equal"); ax.axis("off"); ax.set_title(titulo, fontsize=10, loc="left")

    ext_a, furo_a, canal_a = perfis_entrada()
    ext_b, furo_b = perfis_saida()
    zt = LA + LB
    paginas = (
        ("Metade de ENTRADA (lado do motor) — alumínio 6061/6082, 1 peça", ext_a, [furo_a, canal_a],
         [(BICO_DI, -BICO_COMPR * 0.9, "passagem"), (BICO_DE, -BICO_COMPR * 0.5, "bico"), (BICO_RESSALTO, -BICO_COMPR * 0.25, "ressalto"),
          (CORPO_D, (LA - FLANGE_E) * 0.3, "corpo"), (CAV, PAREDE + 4, "cavidade"), (2 * R_REB, LA - assento / 2, "rebaixo"),
          (FLANGE_D, LA - FLANGE_E / 2, "aba")],
         [(-BICO_COMPR, 0, "bico"), (0, LA, "corpo"), (LA - FLANGE_E, LA, "aba"), (PAREDE, LA - assento, "cavidade"),
          (LA - assento, LA, "rebaixo")],
         [f"Rebaixo da aba: Ø{2 * R_REB:.2f} (+0,1/0) × {assento:.2f} de profundidade (aba {T_ABA_E} mm + junta {JUNTA_E} mm apertada {JUNTA_APERTO:.0%}).",
          f"Canal do anel na face: Ø{ORING_DI:.1f} interno, {ORING_SECAO * 1.35:.2f} de largura, {ORING_SECAO * 0.75:.2f} de profundidade (anel EPDM {ORING_DI:.0f} × {ORING_SECAO:.0f} mm).",
          f"4 furos Ø{PARAF_PASSANTE} passantes no círculo de Ø{PARAF_CIRC:.0f}, a 45°/135°/225°/315° (furar com a metade de saída presa junto).",
          f"Sangria: rasgo de lima {SANGRIA} × {SANGRIA} mm subindo pela parede do rebaixo (da face até o fundo do rebaixo).",
          f"Ressaltos do bico a {BICO_COMPR * 0.25:.0f} e {BICO_COMPR * 0.65:.0f} mm da base: degrau na base, rampa de 3 mm para a ponta."]),
        ("Metade de SAÍDA (lado do radiador) — alumínio 6061/6082, 1 peça", ext_b, [furo_b],
         [(BICO_DI, zt + BICO_COMPR * 0.9, "passagem"), (BICO_DE, zt + BICO_COMPR * 0.5, "bico"), (BICO_RESSALTO, zt + BICO_COMPR * 0.25, "ressalto"),
          (CORPO_D, LA + FLANGE_E + (LB - FLANGE_E) * 0.6, "corpo"), (CAV, LA + 4, "cavidade"), (FLANGE_D, LA + FLANGE_E / 2, "aba")],
         [(LA, zt, "corpo"), (LA, LA + FLANGE_E, "aba"), (LA, zt - PAREDE, "cavidade"), (zt, zt + BICO_COMPR, "bico")],
         [f"4 furos Ø{PARAF_ROSCA} com rosca M4 no círculo de Ø{PARAF_CIRC:.0f} (furar junto com a metade de entrada).",
          f"Sangria: rasgo de lima {SANGRIA} × {SANGRIA} mm na face de união, da cavidade até Ø{2 * (R_REB + SANGRIA):.1f}, "
          "alinhado com o rasgo da metade de entrada.",
          "Face de união plana: é nela que a aba do termostato apoia.",
          f"Ressaltos do bico a {BICO_COMPR * 0.25:.0f} e {BICO_COMPR * 0.65:.0f} mm da base: degrau na base, rampa de 3 mm para a ponta."]))
    with PdfPages(caminho) as pdf:
        for titulo, ext, furos, cd, cz, notas in paginas:
            fig = plt.figure(figsize=(11.69, 8.27))
            ax = fig.add_axes([0.04, 0.24, 0.92, 0.70])
            meia_secao(ax, ext, furos, titulo, cd, cz)
            fig.text(0.04, 0.20, "Medidas em mm. Tolerância geral ±0,1. Quebrar cantos vivos externos 0,5 × 45°. "
                     "Peça de revolução: tudo no torno, exceto furos dos parafusos e rasgo de sangria.", fontsize=8)
            import re as _re
            virgula = lambda t: _re.sub(r"(\d)\.(\d)", r"\1,\2", t)
            for i, n in enumerate(notas):
                fig.text(0.04, 0.17 - 0.025 * i, "• " + virgula(n), fontsize=8)
            fig.text(0.58, 0.025, "Agrale 27.5 — carcaça de termostato em linha (mangueira 3/4\")\n"
                     "Termostato Yamaha 6E5-12411-30 (50 °C) + junta 688-12414\n"
                     "Gerado por mecanica/termostato/gerar_carcaca.py — medidas do termostato a conferir",
                     fontsize=7, color="#444")
            pdf.savefig(fig); plt.close(fig)


def svg_png(forma, nome, direcao=(1, -1.2, 0.8)):
    svg = os.path.join(SAIDA, nome + ".svg")
    forma = forma.val() if hasattr(forma, "val") else forma
    cq.exporters.export(forma, svg, opt={"width": 900, "height": 700, "projectionDir": direcao, "showHidden": False,
                                         "strokeWidth": 0.4, "marginLeft": 40, "marginTop": 40})
    subprocess.run(["rsvg-convert", "-b", "white", svg, "-o", os.path.join(SAIDA, nome + ".png")], check=False)


def gerar():
    conferir()
    os.makedirs(SAIDA, exist_ok=True)
    for f in os.listdir(SAIDA):                     # limpa saídas antigas (outra versão do desenho)
        os.remove(os.path.join(SAIDA, f))
    a, b, t = metade_entrada(), metade_saida(), termostato_ilustrativo()
    for nome, peca in (("entrada", a), ("saída", b)):
        assert peca.val().isValid() and len(peca.solids().vals()) == 1, f"metade de {nome} com geometria inválida"
    for nome, peca in (("carcaca_entrada", a), ("carcaca_saida", b)):
        cq.exporters.export(peca, os.path.join(SAIDA, nome + ".step"))
        cq.exporters.export(peca, os.path.join(SAIDA, nome + ".stl"), tolerance=0.05, angularTolerance=0.1)
    cq.Assembly().add(a, name="entrada").add(b, name="saida").add(t, name="termostato_ilustrativo").export(
        os.path.join(SAIDA, "montagem.step"))
    svg_png(a.union(b), "vista")
    meio = cq.Workplane("XY").box(200, 200, 400, centered=(True, False, True))
    svg_png(cq.Compound.makeCompound([a.cut(meio).val(), b.cut(meio).val(), t.cut(meio).val()]), "corte", direcao=(0, 1, 0))
    desenho_torno(os.path.join(SAIDA, "desenho_torno.pdf"))
    area = lambda d: math.pi * d * d / 4
    print(f"Carcaça do termostato: {LA + LB:.1f} mm de comprimento (+ 2 × {BICO_COMPR:.0f} mm de bicos), "
          f"{FLANGE_D:.0f} mm de diâmetro nas abas; passagem do bico {area(BICO_DI):.0f} mm², do termostato {area(T_PASSAGEM):.0f} mm² "
          f"(mangueira {area(MANG_DI):.0f} mm²). Saída em {os.path.relpath(SAIDA)}")


if __name__ == "__main__":
    gerar()
