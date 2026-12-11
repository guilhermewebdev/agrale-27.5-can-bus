"""Faixa de temperatura de cada peça da lista de montagem contra a faixa de trabalho da caixa (2026-12-11).

A placa fica numa caixa de alumínio fechada na moto: de manhã fria (abaixo de 0 °C) a parada ao sol perto do motor. A
faixa exigida é a de eletrônica de carroceria, −40 a +85 °C dentro da caixa (FAIXA). Cada linha das listas
(fabricacao/*/bom-jlcpcb.csv e bom-manual.csv) é conferida:

  1. pela descrição da LCSC gravada em pecas_lcsc.json ("-40℃~+85℃");
  2. capacitor cerâmico pelo dielétrico (X7R/C0G −55 a 125 °C, X5R −55 a 85 °C);
  3. pela tabela MANUAIS (folha de dados de cada peça que a LCSC não informa: diodos, MOSFETs, conectores...).

Sem dado, a peça aparece como "sem dado" (conferir na folha). Saída: kicad/fabricacao/temperatura.md e um resumo para o
gerar.py, que só avisa (não barra a fabricação). Origem: os LM393 e o NE555 da lista eram de 0 a 70 °C e passaram
despercebidos; trocados por LM2903 e NA555.

    python3 kicad/temperatura_pecas.py
"""
import csv
import glob
import json
import os
import re

AQUI = os.path.dirname(os.path.abspath(__file__))
FAIXA = (-40.0, 85.0)

# faixa de operação (ou de junção, para semicondutores discretos) pela folha de dados, quando a LCSC não informa;
# chave: trecho do Comment da lista (a primeira que bater vale)
MANUAIS = [
    ("SS56", (-55, 150)), ("SS14", (-55, 150)), ("1N4148W", (-65, 150)), ("B5819W", (-65, 125)), ("MMSZ5254B", (-55, 150)),
    ("BZT52", (-65, 150)), ("BAT54", (-65, 125)), ("SMBJ", (-55, 150)), ("1N4007", (-55, 150)),
    ("2N7002BKS", (-65, 150)), ("2N7002", (-55, 150)), ("AO3401A", (-55, 150)), ("AO3400", (-55, 150)), ("NUP2105L", (-55, 150)),
    ("Ferrite", (-55, 125)), ("3224W", (-55, 125)), ("YC164", (-55, 155)),
    ("BTS70", (-40, 150)), ("BTG7007", (-40, 150)),
    # conectores e peças soldadas à mão (bom-manual)
    ("Mini-Fit", (-40, 105)), ("MiniFit", (-40, 105)), ("Micro-Fit", (-40, 105)), ("MicroFit", (-40, 105)),
    ("Mega-Fit", (-40, 105)), ("MegaFit", (-40, 105)), ("PinHeader", (-40, 105)), ("PinSocket", (-40, 105)),
    ("Barra de pinos", (-40, 105)), ("Soquete", (-40, 105)), ("Molex", (-40, 105)),
]
DIELETRICO = {"X7R": (-55, 125), "X7S": (-55, 125), "X8R": (-55, 150), "C0G": (-55, 125), "NP0": (-55, 125),
              "X5R": (-55, 85), "X6S": (-55, 105), "Y5V": (-30, 85)}
RESISTOR_FILME = (-55, 155)   # resistor SMD de filme espesso quando a LCSC não informa


def faixa_de(linha, pecas):
    chave = f'{linha["Footprint"]}|{linha["Comment"]}'
    p = pecas.get(chave) or {}
    txt = " ".join([p.get("descricao", ""), linha.get("Descrição", ""), linha.get("Descricao", "")])
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*[℃°]C?\s*~\s*\+?(-?\d+(?:\.\d+)?)\s*[℃°]", txt)
    if m:
        return (float(m.group(1)), float(m.group(2))), "LCSC"
    for d, f in DIELETRICO.items():
        if d in txt and linha["Footprint"].startswith("C_"):
            return f, f"dielétrico {d}"
    alvo = " ".join([linha["Comment"], linha["Footprint"], txt])
    for k, f in MANUAIS:
        if k.lower() in alvo.lower():
            return f, "folha de dados"
    if linha["Footprint"].startswith("R_") and not linha["Footprint"].startswith("R_Array"):
        return RESISTOR_FILME, "resistor de filme espesso"
    return None, "sem dado"


def conferir(pastas=None):
    pecas = json.load(open(os.path.join(AQUI, "pecas_lcsc.json"), encoding="utf-8"))
    pastas = pastas or sorted(glob.glob(os.path.join(AQUI, "fabricacao", "*", "")))
    linhas = []
    for pasta in pastas:
        placa = os.path.basename(os.path.dirname(pasta))
        for nome in ("bom-jlcpcb.csv", "bom-manual.csv"):
            arq = os.path.join(pasta, nome)
            if not os.path.exists(arq):
                continue
            for l in csv.DictReader(open(arq, encoding="utf-8")):
                f, fonte = faixa_de(l, pecas)
                linhas.append(dict(placa=placa, comment=l["Comment"], refs=l.get("Designator", ""), faixa=f, fonte=fonte))
    fora = [l for l in linhas if l["faixa"] and (l["faixa"][0] > FAIXA[0] or l["faixa"][1] < FAIXA[1])]
    sem = [l for l in linhas if not l["faixa"]]
    limite = min((l["faixa"][1] for l in linhas if l["faixa"]), default=None)
    no_limite = sorted({l["comment"] for l in linhas if l["faixa"] and l["faixa"][1] == limite})
    return linhas, fora, sem, limite, no_limite


def gerar():
    linhas, fora, sem, limite, no_limite = conferir()
    if not linhas:
        return "Temperatura das peças: sem listas de montagem"
    md = ["# Faixa de temperatura das peças", "",
          f"Exigido: {FAIXA[0]:.0f} a +{FAIXA[1]:.0f} °C dentro da caixa. Gerado por `kicad/temperatura_pecas.py`.", "",
          "| Placa | Peça | Referências | Faixa (°C) | Fonte | |", "|---|---|---|---|---|---|"]
    for l in linhas:
        f = l["faixa"]
        ok = "sem dado" if not f else ("ok" if l not in fora else "**FORA**")
        md.append(f'| {l["placa"]} | {l["comment"]} | {l["refs"]} | {"—" if not f else f"{f[0]:.0f} a {f[1]:+.0f}"} | {l["fonte"]} | {ok} |')
    md += ["", f"Peças que limitam a placa em cima: {', '.join(no_limite)} (até {limite:.0f} °C)." if limite is not None else ""]
    with open(os.path.join(AQUI, "fabricacao", "temperatura.md"), "w", encoding="utf-8") as f_:
        f_.write("\n".join(md) + "\n")
    txt = (f"Temperatura das peças ({FAIXA[0]:.0f} a +{FAIXA[1]:.0f} °C): "
           + ("OK" if not fora else f"ATENÇÃO, {len(fora)} fora da faixa")
           + (f"; {len(sem)} sem dado" if sem else "")
           + (f"; a placa vai até {limite:.0f} °C ({', '.join(no_limite)})" if limite is not None else ""))
    for l in fora:
        txt += f'\n  ATENÇÃO {l["comment"]} ({l["placa"]}: {l["refs"]}): {l["faixa"][0]:.0f} a {l["faixa"][1]:+.0f} °C'
    for l in sem:
        txt += f'\n  sem dado: {l["comment"]} ({l["placa"]}: {l["refs"]})'
    return txt


if __name__ == "__main__":
    print(gerar())
