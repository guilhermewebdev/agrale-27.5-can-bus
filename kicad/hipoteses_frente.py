"""Estimativa das hipóteses para a caixa da frente, com as peças reais do projeto (sem redesenhar nem rotear):

  Hoje  duas caixas, cada uma com dois andares, ligadas por rede CAN
  A     sem caixa na frente: as chaves das lâmpadas da frente, as entradas dos punhos e as luzes do painel vão para a
        caixa traseira; sai a rede CAN; o chicote da frente passa todo pela articulação do guidão
  B     placa simples na frente (um andar, sem ESP32, sem CAN): só as chaves das lâmpadas, com a lógica em hardware
        (farol baixo por padrão, alto pelo seletor, pisca por um 555); 4 fios de sinal até a traseira no lugar do CAN

Área de cada placa: soma das áreas das peças (pátio) × o fator de ocupação da placa atual de onde ela vem, mantendo
a proporção. Preço: o mesmo cálculo de kicad/orcamento.py (JLCPCB, 5 placas, 2 montadas). Itens fora da placa:
preços típicos de mercado (estimativa, ajustar com as cotações).

    ./ferramentas.sh python3 kicad/hipoteses_frente.py      # depois de um gerar.py (usa as disposições e as listas)
"""
import csv
import json
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
AQUI = os.environ.get("PASTA_KICAD") or os.path.dirname(os.path.abspath(__file__))   # onde estão as saídas do gerar.py
import orcamento  # noqa: E402

ROTA = os.path.join(AQUI, ".rota")
PLACAS = {"tras-baixo": ("agrale-baixo", os.path.join(AQUI, "fabricacao", "baixo")),
          "tras-cima": ("agrale-cima", os.path.join(AQUI, "fabricacao", "cima")),
          "frente-baixo": ("frente-baixo", os.path.join(AQUI, "frente", "fabricacao", "baixo")),
          "frente-cima": ("frente-cima", os.path.join(AQUI, "frente", "fabricacao", "cima"))}

F = lambda refs: {f"{r[0]}{int(r[1:]) + 200}" if r[:1] in "URCDQ" else r for r in refs}   # numeração da frente
# blocos da frente (kicad/gerar_frente.py, numeração local)
FAROL = ["U3", "R100", "C80", "R105", "R106", "R110", "Q43", "R46", "R47", "U4", "R101", "C81", "R107", "R111"]
POSICAO = ["U5", "R102", "C82", "R109", "R112"]
ACC_F = ["U8", "R119", "C85", "R120", "R121", "R122"]
SETAS = ["U6", "U7", "R103", "C83", "R113", "R114", "R104", "C84", "R115", "R116", "R117", "R118", "D8"]
POTENCIA_F = F(FAROL + POSICAO + ACC_F + SETAS)
COMANDOS_F = F([f"R{k}" for k in range(140, 160)] + [f"Q{k}" for k in range(50, 55)])
PAINEL_F = F(["U9", "C90", "Q41", "Q42", "R41", "R42", "R44", "R45", "Q31", "Q32", "R48", "R49", "Q33", "R50"])
PROTECAO_F = F(["D1", "D9"])
CAN_T = {"U11", "C150", "C151", "R150", "R151", "C152", "D11", "R180", "R181", "J6"}
WG_FRENTE = {"U23", "R83", "R85", "C67"}      # chave da alimentação da frente (traseira; era Wire Guard)

# itens fora da placa (US$, preço típico; estimativa)
FORA = {
    "Caixa de alumínio fundido 1590BB2 (clone)": 15.0,
    "Caixa plástica vedada IP65 pequena (ABS)": 6.0,
    "Cabo M12 5 pinos PUR blindado, 2 m": 18.0,
    "Conector M12 de painel": 6.0,
    "Antena 2,4 GHz SMA + cabinho U.FL": 4.0,
    "Par Mini-Fit Jr. (placa + plugue + terminais)": 1.8,
    "Par Micro-Fit 3.0 (rabicho do M12)": 1.5,
    "Prensa-cabo com inserto de vários furos": 3.0,
    "Espaçadores, ilhós e parafusos de uma caixa": 3.0,
    "Fio flexível por metro (0,5 mm², TXL/GXL)": 0.35,
    "Fio por metro (1,0–1,5 mm²)": 0.6,
    "Cabo multivias de alta flexão 12 × 0,34 mm², por metro": 3.5,
    "Par Mini-Fit Jr. 24 vias (placa + plugue + terminais)": 6.0,
}


def pecas_da_placa(nome):
    """ref -> (área do pátio mm², pontos de solda SMT, é SMT?) a partir da disposição gravada pelo roteamento."""
    b = pcbnew.LoadBoard(os.path.join(ROTA, nome + "-disposicao.kicad_pcb"))
    saida = {}
    for fp in b.GetFootprints():
        fp.BuildCourtyardCaches()
        cy = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
        bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False)
        area = pcbnew.ToMM(bb.GetWidth()) * pcbnew.ToMM(bb.GetHeight())
        smt = all(p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD for p in fp.Pads() if p.GetNumber())
        n = sum(1 for p in fp.Pads() if p.GetNumber())
        saida[fp.GetReference()] = (area, n if smt else 0, smt)
    eb = b.GetBoardEdgesBoundingBox()
    return saida, (pcbnew.ToMM(eb.GetWidth()), pcbnew.ToMM(eb.GetHeight()))


def bom(pasta):
    return list(csv.DictReader(open(os.path.join(pasta, "bom-jlcpcb.csv"), encoding="utf-8")))


def filtrar(linhas, refs):
    saida = []
    for l in linhas:
        ds = [d for d in l["Designator"].split(",") if d in refs]
        if ds:
            saida.append(dict(l, Designator=",".join(ds)))
    return saida


def placa(titulo, origem, refs_por_placa, extras_area=0.0, extras_bom=(), extras_pontos=0, fab=5, mont=2):
    """origem: placa atual de onde vêm o fator de ocupação e a proporção; refs_por_placa: {placa atual: refs}."""
    pecas = json.load(open(os.path.join(AQUI, "pecas_lcsc.json"), encoding="utf-8"))
    area_pecas, pontos, linhas = extras_area, extras_pontos, list(extras_bom)
    for nome, refs in refs_por_placa.items():
        dados, _ = DADOS[nome]
        area_pecas += sum(dados[r][0] for r in refs if r in dados)
        pontos += sum(dados[r][1] for r in refs if r in dados)
        linhas += filtrar(BOMS[nome], refs)
    dados_o, (w0, h0) = DADOS[origem]
    fator = w0 * h0 / sum(a for a, _, _ in dados_o.values())
    area = area_pecas * fator
    w = math.sqrt(area * w0 / h0)
    h = area / w
    if max(w, h) > 100 and area <= 100 * 95:     # cabe na oferta de até 100 × 100 mudando a proporção
        w, h = (100.0, area / 100) if w > h else (area / 100, 100.0)
    contas = {"largura_mm": round(w, 1), "altura_mm": round(h, 1), "pontos_smt": pontos, "faces": ["baixo"], "camadas": 2}
    itens, avisos, extended = orcamento.orcar_andar(linhas, contas, pecas, fab, mont)
    total = sum(v for _, v in itens)
    return {"titulo": titulo, "medidas": (round(w), round(h)), "total": round(total, 2), "extended": len(extended),
            "pontos": pontos}


def resumo(nome, placas_, fora, altura_tras, altura_frente, fios_articulacao):
    pcb = sum(p["total"] for p in placas_)
    extra = sum(FORA[k] * q for k, q in fora)
    return {"nome": nome, "placas": placas_, "pcb": round(pcb, 2), "fora": round(extra, 2), "total": round(pcb + extra, 2),
            "altura_tras": altura_tras, "altura_frente": altura_frente, "fios": fios_articulacao, "fora_itens": fora}


def main():
    global DADOS, BOMS
    DADOS = {k: pecas_da_placa(v[0]) for k, v in PLACAS.items()}
    BOMS = {k: bom(v[1]) for k, v in PLACAS.items()}
    todos = {k: set(DADOS[k][0]) for k in PLACAS}
    # hoje: as quatro placas como estão
    hoje = [placa(f"{k}", k, {k: todos[k]}) for k in PLACAS]
    caixa_fora = [("Caixa de alumínio fundido 1590BB2 (clone)", 1), ("Antena 2,4 GHz SMA + cabinho U.FL", 1),
                  ("Prensa-cabo com inserto de vários furos", 1), ("Espaçadores, ilhós e parafusos de uma caixa", 1)]
    can_fora = [("Cabo M12 5 pinos PUR blindado, 2 m", 1), ("Conector M12 de painel", 2), ("Par Micro-Fit 3.0 (rabicho do M12)", 2)]
    H2 = 36   # altura interna com dois andares (mm)
    r_hoje = resumo("Hoje: duas caixas com rede CAN", hoje,
                    caixa_fora * 2 + can_fora + [("Par Mini-Fit Jr. (placa + plugue + terminais)", 13),
                                                 ("Fio por metro (1,0–1,5 mm²)", 2 * 1.5), ("Fio flexível por metro (0,5 mm², TXL/GXL)", 9 * 1.5)],
                    H2, H2, "11 fios + cabo CAN")
    # A: tudo na traseira
    a_baixo = placa("traseira, andar de baixo (+ chaves da frente)", "tras-baixo",
                    {"tras-baixo": todos["tras-baixo"] - WG_FRENTE - CAN_T, "frente-baixo": POTENCIA_F | PROTECAO_F - {"D201"}},
                    extras_area=55 * 15)                       # conector de 24 vias para a frente
    a_cima = placa("traseira, andar de cima (+ punhos e painel)", "tras-cima",
                   {"tras-cima": todos["tras-cima"] - CAN_T, "frente-cima": COMANDOS_F | PAINEL_F})
    r_a = resumo("A: sem caixa na frente", [a_baixo, a_cima],
                 caixa_fora + [("Par Mini-Fit Jr. (placa + plugue + terminais)", 3), ("Par Mini-Fit Jr. 24 vias (placa + plugue + terminais)", 1),
                               ("Cabo multivias de alta flexão 12 × 0,34 mm², por metro", 1.5 * 2),
                               ("Fio por metro (1,0–1,5 mm²)", 7 * 1.5), ("Fio flexível por metro (0,5 mm², TXL/GXL)", 9 * 1.5)],
                 H2, None, "~25 (2 cabos multivias de 12 × 0,34 + 7 fios de potência + os 9 de hoje)")
    # B: frente simples (um andar) + traseira sem CAN, com 4 entradas a mais e as luzes de reserva/alerta
    pisca = [{"Comment": "NE555", "Designator": "U290", "Footprint": "SOIC-8_3.9x4.9mm_P1.27mm", "LCSC Part #": "C7593",
              "MPN": "", "Montagem": "SMT (JLCPCB)", "Especificação": "pisca"}]
    b_frente = placa("frente simples (um andar, sem ESP32)", "frente-baixo",
                     {"frente-baixo": (todos["frente-baixo"] - {"J290"} - {"J12"}) }, extras_area=6 * 30 + 8 * 6,
                     extras_bom=pisca, extras_pontos=8 + 10 * 2)   # 555 + ~10 resistores/capacitores
    b_baixo = placa("traseira, andar de baixo", "tras-baixo", {"tras-baixo": todos["tras-baixo"] - CAN_T})
    entradas4 = F([f"R{k}" for k in range(144, 160)] + [f"Q{k}" for k in range(51, 55)])
    b_cima = placa("traseira, andar de cima (+ 4 entradas, reserva e alerta)", "tras-cima",
                   {"tras-cima": todos["tras-cima"] - CAN_T,
                    "frente-cima": entradas4 | F(["Q41", "Q42", "R41", "R42", "R44", "R45", "Q33", "R50"])})
    r_b = resumo("B: placa simples na frente", [b_frente, b_baixo, b_cima],
                 caixa_fora + [("Caixa plástica vedada IP65 pequena (ABS)", 1), ("Prensa-cabo com inserto de vários furos", 1),
                               ("Par Mini-Fit Jr. (placa + plugue + terminais)", 13), ("Fio por metro (1,0–1,5 mm²)", 2 * 1.5),
                               ("Fio flexível por metro (0,5 mm², TXL/GXL)", 15 * 1.5)],
                 H2, 13 + 1.6 + 4, "~15 fios (os 11 de hoje + 4 sinais), sem cabo CAN")
    res = [r_hoje, r_a, r_b]
    md = ["# Hipóteses para a caixa da frente", "",
          "Estimativa com as peças reais (sem redesenhar nem rotear): área das peças × ocupação da placa atual de onde "
          "elas vêm; preço da JLCPCB pelo mesmo cálculo de `kicad/orcamento.py` (5 placas, 2 montadas). Itens fora da "
          "placa por preço típico de mercado. Gerado por `kicad/hipoteses_frente.py`.", "",
          "| Hipótese | Placas (US$) | Fora da placa (US$) | Total (US$) | Caixas (placas, mm) | Fios na articulação |",
          "|---|---:|---:|---:|---|---|"]
    for r in res:
        caixas = "; ".join(f"{p['titulo']} {p['medidas'][0]}×{p['medidas'][1]}" for p in r["placas"])
        md.append(f"| {r['nome']} | {r['pcb']:.0f} | {r['fora']:.0f} | **{r['total']:.0f}** | {caixas} | {r['fios']} |")
    md += ["", "Por placa:", ""]
    for r in res:
        md.append(f"- **{r['nome']}**: " + "; ".join(f"{p['titulo']}: {p['medidas'][0]}×{p['medidas'][1]} mm, US$ {p['total']:.0f}, "
                                                     f"{p['extended']} extended" for p in r["placas"]))
    texto = "\n".join(md) + "\n"
    open(os.path.join(AQUI, "..", "HIPOTESES-FRENTE.md"), "w", encoding="utf-8").write(texto)
    print(texto)


if __name__ == "__main__":
    main()
