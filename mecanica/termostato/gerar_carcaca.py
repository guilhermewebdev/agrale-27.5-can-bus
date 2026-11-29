#!/usr/bin/env python3
"""Carcaça de termostato em linha para a mangueira de 3/4" da Agrale 27.5 (motor 2 tempos a carburador).

Duas metades de alumínio presas por parafusos; a borracha da aba do termostato fica comprimida entre elas
(é a vedação entre a entrada e a saída), e um anel de borracha externo veda a carcaça. Um caminho de sangria
estreito deixa passar um pouco de líquido com o termostato fechado (o líquido do motor não fica parado).

Saídas em mecanica/termostato/saida/ (fora do git): STEP de cada metade (para usinar em CNC), STL (impressão de
protótipo/náilon), montagem.step e imagens (vista e corte).
Uso: ./ferramentas.sh /opt/cad/bin/python mecanica/termostato/gerar_carcaca.py

TODAS as medidas do termostato abaixo são PROVISÓRIAS (termostato de 1,25" do tipo usado no Thermo-Bob, 55 °C):
medir o termostato comprado e corrigir antes de usinar.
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

# ------------------------------------------------------------------ termostato (PROVISÓRIO: medir o real)
T_ABA_D = 31.75            # diâmetro externo da borracha da aba (1,25")
T_ABA_E = 4.0              # espessura da borracha da aba
T_CERA_ALT = 22.0          # altura do lado do elemento de cera (vai na entrada, lado do motor)
T_CERA_D = 24.0            # maior diâmetro do lado da cera
T_VALV_ALT = 10.0          # altura do lado da válvula (saída, para o radiador)
T_VALV_D = 21.0            # diâmetro do disco da válvula
T_CURSO = 8.0              # curso de abertura
COMPRESSAO = 0.20          # compressão da borracha da aba (20 %)

# ------------------------------------------------------------------ carcaça
PAREDE = 4.0
FLANGE_D = 66.0            # diâmetro das abas de fixação
FLANGE_E = 8.0             # espessura de cada aba
PARAF_N, PARAF_CIRC = 4, 54.0
PARAF_PASSANTE = 4.5       # M4 passante na metade de entrada
PARAF_ROSCA = 3.3          # furo para rosca M4 na metade de saída
ORING_DI, ORING_SECAO = 38.0, 2.0   # anel externo (ex.: 38 × 2 mm, EPDM)
SANGRIA = 1.5              # largura/profundidade do caminho de sangria (~2 mm²)
ORELHA = True              # orelha com furo M6 para prender no quadro
COMPR_MAX, DIAM_MAX = 100.0, 100.0   # limites medidos na moto (comprimento sem os bicos; diâmetro)

assento = T_ABA_E * (1 - COMPRESSAO)            # profundidade do rebaixo da aba na metade de entrada
CAV_A = T_CERA_D + 4                             # cavidade do lado da cera
CAV_B = min(T_VALV_D + 4, T_ABA_D - 5)           # cavidade do lado da válvula (deixa ~2,5 mm de borracha apoiada)
LA = PAREDE + T_CERA_ALT + 2 + assento           # comprimento da metade de entrada
LB = PAREDE + T_VALV_ALT + T_CURSO + 2           # comprimento da metade de saída
CORPO_D = max(CAV_A, T_ABA_D, ORING_DI + 2 * ORING_SECAO) + 2 * PAREDE


def conferir():
    assert CAV_A > T_CERA_D and CAV_A < T_ABA_D, "cavidade da cera precisa ficar dentro da aba do termostato"
    assert CAV_B > T_VALV_D + 2, "a válvula não teria espaço para abrir"
    assert T_ABA_D - CAV_B >= 4, "pouca borracha apoiada na metade de saída"
    assert LA + LB <= COMPR_MAX, f"carcaça com {LA + LB:.0f} mm passa do limite de {COMPR_MAX:.0f} mm"
    larg = FLANGE_D + (24 if ORELHA else 0)
    assert larg <= 2 * DIAM_MAX, "carcaça larga demais"
    assert ORING_DI > T_ABA_D + 2, "o anel externo precisa ficar fora do rebaixo da aba"
    assert PARAF_CIRC / 2 - PARAF_PASSANTE / 2 - 1.5 > ORING_DI / 2 + ORING_SECAO * 1.35, "parafusos em cima do anel"
    assert FLANGE_D / 2 - PARAF_CIRC / 2 - PARAF_PASSANTE / 2 >= 3, "parafusos perto demais da borda da aba"


def revolver(pontos):
    """Sólido de revolução em torno do eixo Z a partir de um perfil (r, z) fechado no eixo: como sai do torno."""
    return cq.Workplane("XZ").polyline(pontos).close().revolve(360, (0, 0, 0), (0, 1, 0))


def perfil_bico(z_base, sentido):
    """Contorno externo do bico (r, z), da base na carcaça até a ponta; ressaltos em rampa para a ponta
    (a mangueira entra fácil e não sai)."""
    pts = [(BICO_DE / 2, z_base)]
    for frac in (0.25, 0.65):                       # ressaltos (medidos da base)
        zc = z_base + sentido * BICO_COMPR * frac
        pts += [(BICO_DE / 2, zc), (BICO_RESSALTO / 2, zc), (BICO_DE / 2, zc + sentido * 3.0)]
    pts.append((BICO_DE / 2, z_base + sentido * BICO_COMPR))
    return pts


def furos_parafuso(peca, z, diam):
    pts = [(PARAF_CIRC / 2 * math.cos(2 * math.pi * k / PARAF_N + math.pi / 4),
            PARAF_CIRC / 2 * math.sin(2 * math.pi * k / PARAF_N + math.pi / 4)) for k in range(PARAF_N)]
    furos = cq.Workplane("XY").workplane(offset=z - 50).pushPoints(pts).circle(diam / 2).extrude(100)
    return peca.cut(furos)


def caixa(x0, x1, y, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y, z1 - z0, centered=(False, True, False)).translate((x0, 0, z0))


def metade_entrada():
    """Lado do motor: elemento de cera do termostato, rebaixo da aba, canal do anel externo, metade da sangria."""
    ext = [(0, -BICO_COMPR)] + list(reversed(perfil_bico(0, -1))) + [
        (CORPO_D / 2, 0), (CORPO_D / 2, LA - FLANGE_E), (FLANGE_D / 2, LA - FLANGE_E), (FLANGE_D / 2, LA), (0, LA)]
    ext = [ext[0]] + [p for p in ext[1:] if p != ext[0]]
    furo = [(0, -BICO_COMPR - 1), (BICO_DI / 2, -BICO_COMPR - 1), (BICO_DI / 2, PAREDE), (CAV_A / 2, PAREDE),
            (CAV_A / 2, LA - assento), (T_ABA_D / 2 + 0.15, LA - assento), (T_ABA_D / 2 + 0.15, LA + 1), (0, LA + 1)]
    canal = [(ORING_DI / 2, LA - ORING_SECAO * 0.75), (ORING_DI / 2 + ORING_SECAO * 1.35, LA - ORING_SECAO * 0.75),
             (ORING_DI / 2 + ORING_SECAO * 1.35, LA + 1), (ORING_DI / 2, LA + 1)]
    corpo = revolver(ext).cut(revolver(furo)).cut(cq.Workplane("XZ").polyline(canal).close().revolve(360, (0, 0, 0), (0, 1, 0)))
    # sangria: rasgo no fundo do rebaixo (por baixo da borracha) e subindo pela parede do rebaixo
    r0, r1 = CAV_A / 2 - 0.5, T_ABA_D / 2 + 0.15 + SANGRIA
    corpo = corpo.cut(caixa(r0, r1, SANGRIA, LA - assento - SANGRIA, LA - assento + 0.01))
    corpo = corpo.cut(caixa(T_ABA_D / 2 - 0.05, T_ABA_D / 2 + 0.15 + SANGRIA, SANGRIA, LA - assento - 0.01, LA + 1))
    return furos_parafuso(corpo, LA, PARAF_PASSANTE)


def metade_saida():
    """Lado do radiador: aperta a borracha da aba, cavidade para a válvula abrir, rasgo final da sangria, orelha."""
    zt = LA + LB
    ext = [(0, LA), (FLANGE_D / 2, LA), (FLANGE_D / 2, LA + FLANGE_E), (CORPO_D / 2, LA + FLANGE_E), (CORPO_D / 2, zt)] + \
        perfil_bico(zt, +1) + [(0, zt + BICO_COMPR)]
    furo = [(0, LA - 1), (CAV_B / 2, LA - 1), (CAV_B / 2, zt - PAREDE), (BICO_DI / 2, zt - PAREDE),
            (BICO_DI / 2, zt + BICO_COMPR + 1), (0, zt + BICO_COMPR + 1)]
    corpo = revolver(ext)
    if ORELHA:
        orelha = (cq.Workplane("XY").workplane(offset=LA).center(FLANGE_D / 2 + 6, 0).rect(24, 18).extrude(FLANGE_E)
                  .faces(">Z").workplane().center(4, 0).hole(6.4))
        corpo = corpo.union(orelha)
    corpo = corpo.cut(revolver(furo))
    # sangria: rasgo na face, da cavidade até além da borda da borracha (encontra a subida da metade de entrada)
    r0, r1 = CAV_B / 2 - 0.5, T_ABA_D / 2 + 0.15 + SANGRIA
    corpo = corpo.cut(caixa(r0, r1, SANGRIA, LA - 0.01, LA + SANGRIA))
    return furos_parafuso(corpo, LA, PARAF_ROSCA)


def termostato_ilustrativo():
    """Volume aproximado do termostato (só para a imagem e para conferir folgas)."""
    aba = cq.Workplane("XY").workplane(offset=LA - assento).circle(T_ABA_D / 2).extrude(assento)
    cera = cq.Workplane("XY").workplane(offset=LA - assento - T_CERA_ALT).circle(T_CERA_D / 2 - 3).extrude(T_CERA_ALT)
    valv = cq.Workplane("XY").workplane(offset=LA + T_VALV_ALT - 2).circle(T_VALV_D / 2).extrude(2)
    haste = cq.Workplane("XY").workplane(offset=LA).circle(3).extrude(T_VALV_ALT)
    return aba.union(cera).union(valv).union(haste)


def svg_png(forma, nome, direcao=(1, -1.2, 0.8)):
    svg = os.path.join(SAIDA, nome + ".svg")
    forma = forma.val() if hasattr(forma, "val") else forma
    cq.exporters.export(forma, svg, opt={"width": 900, "height": 700, "projectionDir": direcao, "showHidden": False,
                                         "strokeWidth": 0.4, "marginLeft": 40, "marginTop": 40})
    subprocess.run(["rsvg-convert", "-b", "white", svg, "-o", os.path.join(SAIDA, nome + ".png")], check=False)


def gerar():
    conferir()
    os.makedirs(SAIDA, exist_ok=True)
    a, b, t = metade_entrada(), metade_saida(), termostato_ilustrativo()
    for nome, peca in (("entrada", a), ("saída", b)):
        assert peca.val().isValid() and len(peca.solids().vals()) == 1, f"metade de {nome} com geometria inválida"
    for nome, peca in (("carcaca_entrada", a), ("carcaca_saida", b)):
        cq.exporters.export(peca, os.path.join(SAIDA, nome + ".step"))
        cq.exporters.export(peca, os.path.join(SAIDA, nome + ".stl"), tolerance=0.05, angularTolerance=0.1)
    montagem = cq.Assembly().add(a, name="entrada").add(b, name="saida").add(t, name="termostato_ilustrativo")
    montagem.export(os.path.join(SAIDA, "montagem.step"))
    svg_png(a.union(b), "vista")
    meio = cq.Workplane("XY").box(200, 200, 400, centered=(True, False, True))
    corte = cq.Workplane("XY").add(a.cut(meio).val()).add(b.cut(meio).val()).add(t.cut(meio).val())
    svg_png(cq.Compound.makeCompound([o for o in corte.vals()]), "corte", direcao=(0, 1, 0.0))
    area = lambda d: math.pi * d * d / 4
    print(f"Carcaça do termostato: {LA + LB:.1f} mm de comprimento (+ 2 × {BICO_COMPR:.0f} mm de bicos), "
          f"{FLANGE_D:.0f} mm de diâmetro nas abas; passagem do bico {area(BICO_DI):.0f} mm² "
          f"(mangueira {area(MANG_DI):.0f} mm²); sangria ~{SANGRIA * SANGRIA:.1f} mm². Saída em {os.path.relpath(SAIDA)}")


if __name__ == "__main__":
    gerar()
