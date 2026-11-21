#!/usr/bin/env python3
"""Gera o documento de montagem do chicote (WireViz) a partir de ../dados/chicote.json.

Saídas: chicote.yml (entrada do WireViz) e chicote.html/.svg/.bom.tsv (montagem e lista de materiais).
Redes com 2 pontas viram um fio; com 3 ou mais, uma emenda com um fio para cada ponta.
"""
import json
import os
import subprocess

AQUI = os.path.dirname(os.path.abspath(__file__))
WIREVIZ = os.path.expanduser("~/.local/bin/wireviz")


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
    w = 0
    for nome, r in dados["redes"].items():
        pts = r["pinos"]
        if len(pts) == 2:
            w += 1
            cab.append(f"  W{w}:\n    wirecount: 1\n    colors: [{r['cor']}]\n    category: bundle\n    notes: {nome}\n")
            (a1, b1), (a2, b2) = pts
            lig.append(f"  -\n    - {a1}: [{b1}]\n    - W{w}: [1]\n    - {a2}: [{b2}]\n")
        else:
            sp = "S_" + nome.replace("+", "P")
            con.append(f"  {sp}:\n    style: simple\n    type: {json.dumps('Emenda ' + nome, ensure_ascii=False)}\n")
            for a, b in pts:
                w += 1
                cab.append(f"  W{w}:\n    wirecount: 1\n    colors: [{r['cor']}]\n    category: bundle\n    notes: {nome}\n")
                lig.append(f"  -\n    - {a}: [{b}]\n    - W{w}: [1]\n    - {sp}\n")
    yml = ("# GERADO por gerar_montagem.py a partir de dados/chicote.json — não editar à mão\n"
           "metadata:\n  title: Chicote Agrale — montagem\n\n"
           "connectors:\n" + "".join(con) + "\ncables:\n" + "".join(cab) + "\nconnections:\n" + "".join(lig))
    caminho = os.path.join(AQUI, "chicote.yml")
    open(caminho, "w", encoding="utf-8").write(yml)
    subprocess.run([WIREVIZ, caminho], check=True, capture_output=True)
    print(f"Montagem: {len(dados['conectores'])} conectores, {w} fios")


if __name__ == "__main__":
    gerar()
