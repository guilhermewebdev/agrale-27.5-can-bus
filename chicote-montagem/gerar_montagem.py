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

    def bitola(r, ponta=None, tronco=False):
        v = r.get("bitola_tronco", r["bitola"]) if tronco else r.get("bitola_pinos", {}).get(ponta, r["bitola"])
        return v

    def fio(r, nome, a, b, ponta=None, tronco=False):
        nonlocal w
        w += 1
        g = bitola(r, ponta, tronco)
        cab.append(f"  W{w}:\n    wirecount: 1\n    colors: [{r['cor']}]\n    category: bundle\n"
                   + (f"    gauge: {g} mm2\n" if isinstance(g, (int, float)) else "")
                   + f"    notes: {json.dumps(nome + ('' if isinstance(g, (int, float)) else ' — ' + g) + (' (tronco)' if tronco else ''), ensure_ascii=False)}\n")
        lig.append(f"  -\n    - {a}\n    - W{w}: [1]\n    - {b}\n")

    def emenda(nome, reg):
        sp = "S_" + nome.replace("+", "P") + "_em_" + reg.upper()
        con.append(f"  {sp}:\n    style: simple\n    type: {json.dumps(f'Emenda {nome} ({reg})', ensure_ascii=False)}\n")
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
    yml = ("# GERADO por gerar_montagem.py a partir de dados/chicote.json — não editar à mão\n"
           "metadata:\n  title: Chicote Agrale — montagem\n\n"
           "connectors:\n" + "".join(con) + "\ncables:\n" + "".join(cab) + "\nconnections:\n" + "".join(lig))
    caminho = os.path.join(AQUI, "chicote.yml")
    open(caminho, "w", encoding="utf-8").write(yml)
    subprocess.run([WIREVIZ, caminho], check=True, capture_output=True)
    print(f"Montagem: {len(dados['conectores'])} conectores, {w} fios, {emendas} emendas")


if __name__ == "__main__":
    gerar()
