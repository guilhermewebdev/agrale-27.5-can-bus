"""Confere a netlist do KiCad contra as fontes (o ERC não pega pino trocado nem ligação errada):
  - chicote: cada rede de dados/chicote.json é exatamente uma rede no KiCad (sem partir, sem curto com outra);
    cada terminal de componente dos blocos está na rede do pino/rede que os dados mandam
  - placas: cada rede da tabela da caixa traseira (gerar_kicad.py) e da caixa da frente (gerar_frente.py, folha Caixa da frente)
    é exatamente uma rede do KiCad, sem curto entre redes; J4/J5 da frente levam as redes que o chicote manda
Os componentes do chicote são "fora da placa" e somem da netlist; por isso a verificação usa uma cópia com on_board yes.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile

import gerar_kicad as g

AQUI = os.path.dirname(os.path.abspath(__file__))


def netlist(pasta=AQUI, projeto=g.PROJETO):
    tmp = tempfile.mkdtemp()
    for f in os.listdir(pasta):
        if f.endswith((".kicad_sch", ".kicad_pro", ".kicad_sym")) or f == "sym-lib-table":
            t = open(os.path.join(pasta, f), encoding="utf-8").read()
            open(os.path.join(tmp, f), "w", encoding="utf-8").write(t.replace("(on_board no)", "(on_board yes)"))
    saida = os.path.join(tmp, "n.net")
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", saida, os.path.join(tmp, projeto + ".kicad_sch")],
                   check=True, capture_output=True)
    txt = open(saida, encoding="utf-8").read()
    arq_ch = os.path.join(tmp, "chicote.kicad_sch")
    ch = open(arq_ch, encoding="utf-8").read() if os.path.exists(arq_ch) else ""
    shutil.rmtree(tmp, ignore_errors=True)
    redes = {}
    for m in re.finditer(r'\(net \(code "?\d+"?\) \(name "([^"]*)"\)(.*?)(?=\(net |\Z)', txt, re.S):
        redes[m.group(1)] = set(re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"', m.group(2)))
    valores = {m.group(1): m.group(2) for m in re.finditer(
        r'\(symbol\s+\(lib_id "[^"]+"\).*?\(property "Reference" "([^"]+)".*?\(property "Value" "([^"]*)"', ch, re.S)}
    return redes, valores


def conferir_placa(tab, rede_de, erros, nome):
    """Cada rede da tabela da placa é exatamente uma rede do KiCad, sem curto entre redes."""
    tabela = {}
    for c in tab:
        if c["ref"].startswith("#"):
            continue
        for pn, r in c["pinos"].items():
            if r:
                tabela.setdefault(r, set()).add((c["ref"], pn))
    vistos = {}
    for r, pinos in tabela.items():
        ks = {rede_de.get(p) for p in pinos}
        if len(ks) != 1 or None in ks:
            erros.append(f"{nome}: rede {r} partida {ks}"); continue
        k = ks.pop()
        if k in vistos:
            erros.append(f"{nome}: {r} em curto com {vistos[k]}")
        vistos[k] = r
    return tabela


def verificar():
    redes, valores = netlist()
    rede_de = {no: k for k, nos in redes.items() for no in nos}
    d = json.load(open(os.path.join(AQUI, "..", "dados", "chicote.json"), encoding="utf-8"))
    ref = lambda c: "P" + c[1:] if re.fullmatch(r"J\d+", c) else c
    conns = {c for b in d["blocos"] for c in b["conectores"]}
    refs_con = {ref(c) for c in conns}
    erros = []
    for nome, r in d["redes"].items():
        pinos = {(ref(c), str(p)) for c, p in r["pinos"] if c in conns}
        if not pinos:
            continue
        ks = {rede_de.get(p) for p in pinos}
        if len(ks) != 1 or None in ks:
            erros.append(f"chicote: rede {nome} partida {ks}"); continue
        k = ks.pop()
        outros = {(a, b) for a, b in redes[k] if a in refs_con and (a, b) not in pinos}
        if outros:
            erros.append(f"chicote: {nome} em curto com {sorted(outros)}")
        # conectores das caixas cujo plugue não aparece na folha do chicote (J7, J8, J13, J14): o pino da placa tem que
        # estar na mesma rede que os pinos do chicote (2026-12-05: FAROL_BAIXO ficou solto do farol e isto não pegava)
        placa = {(c, str(p)) for c, p in r["pinos"] if d["conectores"].get(c, {}).get("caixa") and c not in conns}
        if not placa <= redes[k]:
            erros.append(f"chicote: {nome} não chega à placa em {sorted(placa - redes[k])}")
    por_valor = {}
    for rf, v in valores.items():
        if rf.startswith("E"):
            por_valor.setdefault(v, []).append(rf)
    for b in d["blocos"]:
        for comp in b["componentes"]:
            rfs = por_valor.get(comp["valor"], [])
            if len(rfs) != 1:
                erros.append(f"chicote: componente '{comp['valor']}' encontrado {len(rfs)} vezes"); continue
            for pn, alvo in comp["pinos"].items():
                k = rede_de.get((rfs[0], pn))
                if not alvo:
                    if k and len(redes[k]) > 1:
                        erros.append(f"chicote: {comp['valor']}.{pn} devia estar livre")
                    continue
                if alvo.startswith("="):
                    alvos = {(ref(c), str(p)) for c, p in d["redes"][alvo[1:]]["pinos"] if c in conns}
                else:
                    c, p = alvo.split(".")
                    alvos = {(ref(c), p)}
                if not alvos:
                    if not k or len(redes[k]) < 2:
                        erros.append(f"chicote: {comp['valor']}.{pn} solto")
                    continue
                if not k or not alvos <= redes[k]:
                    erros.append(f"chicote: {comp['valor']}.{pn} ({alvo}) na rede errada {k}")
    tabela = conferir_placa(g.PCB, rede_de, erros, "caixa traseira")
    import gerar_frente as gf
    tab_f = conferir_placa(gf.FRENTE, rede_de, erros, "caixa da frente")
    erros += [f"caixa da frente: {e}" for e in gf.conferir_chicote()]
    print(f"Verificação: {'OK' if not erros else str(len(erros)) + ' ERROS'} | chicote {len(d['redes'])} redes, "
          f"caixa traseira {len(tabela)} redes, caixa da frente {len(tab_f)} redes, KiCad {len(redes)} redes")
    for e in erros[:30]:
        print("  ", e)
    return not erros


if __name__ == "__main__":
    raise SystemExit(0 if verificar() else 1)
