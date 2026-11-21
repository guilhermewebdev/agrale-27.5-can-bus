#!/usr/bin/env python3
"""Gera o documento de montagem do chicote (WireViz) a partir de ../dados/chicote.json.

Saídas: chicote.yml (entrada do WireViz) e chicote.html/.svg/.bom.tsv (montagem e lista de materiais).
Redes com 2 pontas viram um fio; com 3 ou mais, uma emenda por região (Frente, Centro, Motor, Traseira)\ne um fio de tronco ligando cada região à região central (a da PCB). Cada fio leva cor e bitola.
"""
import json
import os
import shutil
import subprocess

AQUI = os.path.dirname(os.path.abspath(__file__))
WIREVIZ = shutil.which("wireviz") or os.path.expanduser("~/.local/bin/wireviz")


def gerar():
    dados = json.load(open(os.path.join(AQUI, "..", "dados", "chicote.json"), encoding="utf-8"))
    con, cab, lig = [], [], []
    for k, c in dados["conectores"].items():
        desc = c["descricao"] + (" (na PCB)" if k in ("J1", "J2", "J3") else "")
        con.append(f"  {k}:\n    type: {json.dumps(desc, ensure_ascii=False)}\n    pincount: {c['pinos']}\n")
        if c.get("modelo"):
            con.append(f"    subtype: {json.dumps(c['modelo'], ensure_ascii=False)}\n")
        if c.get("livres"):
            con.append(f"    notes: {json.dumps('Sem ligação: pino ' + ', '.join(map(str, c['livres'])), ensure_ascii=False)}\n")
    # região de cada conector (dos blocos; pontos sem conector têm "regiao" no próprio conector)
    regiao = {k: c["regiao"] for k, c in dados["conectores"].items() if c.get("regiao")}
    for bl in dados["blocos"]:
        for k in bl["conectores"]:
            regiao[k] = bl["regiao"]
    sem = [k for k in dados["conectores"] if k not in regiao]
    assert not sem, f"conectores sem região: {sem}"
    w = 0
    awg = {float(k): v for k, v in dados.get("fio", {}).get("awg", {}).items()}
    tipo_fio = dados.get("fio", {}).get("tipo", "").split(":")[0]

    def bitola(r, ponta=None, tronco=False):
        v = r.get("bitola_tronco", r["bitola"]) if tronco else r.get("bitola_pinos", {}).get(ponta, r["bitola"])
        return v

    def fio(r, nome, a, b, ponta=None, tronco=False):
        nonlocal w
        w += 1
        g = bitola(r, ponta, tronco)
        tipo = json.dumps(f"{tipo_fio} {awg.get(g, '?')} AWG", ensure_ascii=False)
        cab.append(f"  W{w}:\n    wirecount: 1\n    colors: [{r['cor']}]\n    category: bundle\n"
                   + (f"    gauge: {g} mm2\n    type: {tipo}\n" if isinstance(g, (int, float)) else "")
                   + f"    notes: {json.dumps(nome + ('' if isinstance(g, (int, float)) else ' — ' + g) + (' (tronco)' if tronco else ''), ensure_ascii=False)}\n")
        lig.append(f"  -\n    - {a}\n    - W{w}: [1]\n    - {b}\n")
        for x in (a, b):
            if x in membros:
                membros[x].append(g)

    membros = {}   # emenda -> bitolas dos fios que chegam nela
    info = {}

    def emenda(nome, reg):
        sp = "S_" + nome.replace("+", "P") + "_em_" + reg.upper()
        membros[sp] = []
        info[sp] = (nome, reg)
        return sp

    emendas = 0
    for nome, r in dados["redes"].items():
        pts = r["pinos"]
        pino = lambda a, b: f"{a}: [{b}]"
        if len(pts) == 2:
            (a1, b1), (a2, b2) = pts
            g1, g2 = bitola(r, f"{a1}.{b1}"), bitola(r, f"{a2}.{b2}")
            fio(r, nome, pino(a1, b1), pino(a2, b2), ponta=f"{a1}.{b1}" if g1 == max([g1, g2], key=str) else f"{a2}.{b2}")
            continue
        grupos = {}
        for a, b in pts:
            grupos.setdefault(regiao[a], []).append((a, b))
        # região central: a que tem a PCB; senão a que tem mais pontas
        centro = next((g for g, ps in grupos.items() if any(a in ("J1", "J2", "J3") for a, _ in ps)),
                      max(grupos, key=lambda g: len(grupos[g])))
        nos = {}
        for reg, ps in grupos.items():
            precisa = len(ps) >= 2 or (reg == centro and len(grupos) > 2)
            if precisa:
                sp = emenda(nome, reg); emendas += 1
                for a, b in ps:
                    fio(r, nome, pino(a, b), sp, ponta=f"{a}.{b}")
                nos[reg] = sp
            else:
                a, b = ps[0]
                nos[reg] = pino(a, b)
        for reg in grupos:
            if reg != centro:
                fio(r, nome, nos[reg], nos[centro], tronco=True)
    # estratégia de cada emenda pela quantidade de fios e soma das seções (ver GUIA.md)
    tabela = []
    for sp, gs in membros.items():
        nome, reg = info[sp]
        gs = [x for x in gs if isinstance(x, (int, float))]
        n, soma = len(gs), sum(gs)
        if nome in ("GND", "GND_MOTOR", "BAT+") and (n > 6 or soma > 6):
            if nome == "BAT+":
                est = "Pino de distribuição na saída do fusível principal, terminais olhal"
            elif n > 6:
                est = f"Barra de terra ({n}+ pontos) com terminais olhal, presa no quadro"
            elif reg == "Motor":
                est = "Parafuso de massa do motor/quadro, terminais olhal (máx. ~3 por parafuso)"
            else:
                est = "Parafuso de massa no quadro, terminais olhal (máx. ~3 por parafuso)"
        else:
            faixa = "0,5–1,5 mm² (22–16 AWG)" if soma <= 1.5 else "1,5–2,5 mm² (16–14 AWG)" if soma <= 2.5 else "4–6 mm² (12–10 AWG)"
            est = f"Emenda de ponta: luva sem isolamento {faixa} + termorretrátil com cola 3:1"
            if len(set(gs)) > 1:
                est += "; bitolas diferentes: enrolar os fios finos no grosso (ou luva de redução)"
        tabela.append((sp, nome, reg, n, soma, est))
        con.append(f"  {sp}:\n    style: simple\n    type: {json.dumps(f'Emenda {nome} ({reg})', ensure_ascii=False)}\n"
                   f"    subtype: {json.dumps(est, ensure_ascii=False)}\n"
                   f"    notes: {json.dumps(f'{n} fios, {soma:.2f} mm² somados'.replace('.', ','), ensure_ascii=False)}\n")
    with open(os.path.join(AQUI, "emendas.tsv"), "w", encoding="utf-8") as f:
        f.write("emenda\trede\tregião\tfios\tseção somada (mm²)\testratégia\n")
        for sp, nome, reg, n, soma, est in sorted(tabela, key=lambda t: (t[2], t[1])):
            soma_txt = f"{soma:.2f}".replace(".", ",")
            f.write(f"{sp}\t{nome}\t{reg}\t{n}\t{soma_txt}\t{est}\n")
    yml = ("# GERADO por gerar_montagem.py a partir de dados/chicote.json — não editar à mão\n"
           "metadata:\n  title: Chicote Agrale — montagem\n\n"
           "connectors:\n" + "".join(con) + "\ncables:\n" + "".join(cab) + "\nconnections:\n" + "".join(lig))
    caminho = os.path.join(AQUI, "chicote.yml")
    open(caminho, "w", encoding="utf-8").write(yml)
    subprocess.run([WIREVIZ, caminho], check=True, capture_output=True)
    print(f"Montagem: {len(dados['conectores'])} conectores, {w} fios, {emendas} emendas")


if __name__ == "__main__":
    gerar()
