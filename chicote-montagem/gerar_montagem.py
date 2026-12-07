#!/usr/bin/env python3
"""Gera o documento de montagem do chicote (WireViz) a partir de ../dados/chicote.json.

Topologia: redes com 2 pontas viram um fio; com 3 ou mais, uma emenda por região da moto (Frente, Centro, Rabeta)
e um fio de tronco ligando cada região à região central (a da caixa/PCB). Assim cada circuito atravessa cada divisa
(por exemplo a articulação do guidão) com um fio só.
Saídas: chicote.yml/.html/.svg/.bom.tsv (montagem e lista de materiais), emendas.tsv (estratégia de cada emenda)
e passagens.tsv (fios que atravessam cada divisa entre regiões, com o diâmetro estimado do feixe).
"""
import csv
import json
import math
import os
import shutil
import subprocess

AQUI = os.path.dirname(os.path.abspath(__file__))
WIREVIZ = shutil.which("wireviz") or os.path.expanduser("~/.local/bin/wireviz")
DIAM_GXL = {20: 2.0, 18: 2.2, 16: 2.5, 14: 2.8, 12: 3.3}   # diâmetro externo aproximado do fio GXL (mm)


def carregar():
    return json.load(open(os.path.join(AQUI, "..", "dados", "chicote.json"), encoding="utf-8"))


def regioes(dados):
    regiao = {k: c["regiao"] for k, c in dados["conectores"].items() if c.get("regiao")}
    for bl in dados["blocos"]:
        for k in bl["conectores"]:
            regiao[k] = bl["regiao"]
    sem = [k for k in dados["conectores"] if k not in regiao]
    assert not sem, f"conectores sem região: {sem}"
    return regiao


def topologia(dados):
    """Fios e emendas do chicote. Cada fio: rede, a, b (ponta 'CONECTOR.pino' ou nome de emenda), bitola, tronco,
    região de cada ponta. Cada emenda: rede e região."""
    regiao = regioes(dados)
    fios, emendas = [], {}

    def bitola(r, ponta=None, tronco=False):
        return r.get("bitola_tronco", r["bitola"]) if tronco else r.get("bitola_pinos", {}).get(ponta, r["bitola"])

    def reg_de(x):
        return emendas[x]["regiao"] if x in emendas else regiao[x.split(".")[0]]

    def fio(rede, r, a, b, ponta=None, tronco=False):
        fios.append(dict(rede=rede, a=a, b=b, g=bitola(r, ponta, tronco), tronco=tronco, ra=reg_de(a), rb=reg_de(b)))

    caixa = {k: c["caixa"] for k, c in dados["conectores"].items() if c.get("caixa")}
    diretos = {k for k, c in dados["conectores"].items() if c.get("direto")}
    for nome, r in dados["redes"].items():
        if r.get("cabo"):
            continue                                   # cabo pronto próprio (ex.: CAN): ver cabos()
        # Rabichos dos componentes estão em rabichos.tsv; pinos da mesma caixa na mesma rede se ligam pela placa.
        pts, vistas, extras = [], set(), []
        for a, p in sorted(r["pinos"], key=lambda x: (x[0] in diretos, x[0], int(x[1]) if str(x[1]).isdigit() else 0)):
            if a in diretos:
                continue
            if a in caixa:
                if caixa[a] in vistas:
                    extras.append(f"{a}.{p}")      # pino repetido da caixa: atende um ramo próprio (abaixo)
                    continue
                vistas.add(caixa[a])
            pts.append(f"{a}.{p}")
        # Pinos repetidos da caixa (ex.: SETA_E em J1.3 e J1.6): cada pino a mais leva um ramo inteiro de outra região
        # direto, sem passar por emenda no centro; o primeiro pino fica com o resto.
        if extras and len(pts) > 2:
            outras = {}
            for x in pts:
                rg = regiao[x.split(".")[0]]
                if rg != regiao[pts[0].split(".")[0]] or x.split(".")[0] not in caixa:
                    outras.setdefault(rg, []).append(x)
            centro_cx = regiao[next(x for x in pts if x.split(".")[0] in caixa).split(".")[0]]
            ramos = sorted((g for g in outras if g != centro_cx), key=lambda g: -len(outras[g]))
            for pino, reg in zip(extras, ramos):
                ps = outras[reg]
                if len(ps) == 1:
                    fio(nome, r, pino, ps[0], ponta=ps[0], tronco=True)
                else:
                    sp = "S_" + nome.replace("+", "P") + "_em_" + reg.upper()
                    emendas[sp] = dict(rede=nome, regiao=reg)
                    for x in ps:
                        fio(nome, r, x, sp, ponta=x)
                    fio(nome, r, pino, sp, tronco=True)
                pts = [x for x in pts if x not in ps]
        if len(pts) < 2:
            continue
        if len(pts) == 2:
            g1, g2 = (bitola(r, x) for x in pts)
            fio(nome, r, pts[0], pts[1], ponta=pts[0] if g1 == max([g1, g2], key=str) else pts[1])
            continue
        grupos = {}
        for x in pts:
            grupos.setdefault(regiao[x.split(".")[0]], []).append(x)
        # região central: a que tem a caixa traseira (J1–J3); senão a que tem mais pontas
        centro = next((g for g, ps in grupos.items() if any(x.split(".")[0] in ("J1", "J2", "J3") for x in ps)),
                      max(grupos, key=lambda g: len(grupos[g])))
        nos = {}
        for reg, ps in grupos.items():
            if len(ps) >= 2 or (reg == centro and len(grupos) > 2):
                sp = "S_" + nome.replace("+", "P") + "_em_" + reg.upper()
                emendas[sp] = dict(rede=nome, regiao=reg)
                for x in ps:
                    fio(nome, r, x, sp, ponta=x)
                nos[reg] = sp
            else:
                nos[reg] = ps[0]
        for reg in grupos:
            if reg != centro:
                fio(nome, r, nos[reg], nos[centro], tronco=True)
    return fios, emendas


def cabos(dados):
    """Cabos prontos fora do chicote (redes com "cabo"): {nome: [(rede, ponta a, ponta b)]}."""
    out = {}
    for nome, r in dados["redes"].items():
        if r.get("cabo"):
            a, b = (f"{c}.{p}" for c, p in r["pinos"])
            out.setdefault(r["cabo"], []).append((nome, a, b))
    return out


ORDEM = ["Frente", "Centro", "Rabeta"]       # caminho físico dos fios na moto
DIVISAS = {0: "Articulação do guidão (Frente | Centro)", 1: "Centro | Rabeta"}


def passagens(dados):
    """{divisa: [fios que atravessam]}: um fio entre Frente e Rabeta atravessa as duas divisas."""
    fios, _ = topologia(dados)
    out = {}
    for f in fios:
        i, j = sorted((ORDEM.index(f["ra"]), ORDEM.index(f["rb"])))
        for k in range(i, j):
            out.setdefault(DIVISAS[k], []).append(f)
    reg = regioes(dados)
    for nome, vias in cabos(dados).items():
        ra, rb = reg[vias[0][1].split(".")[0]], reg[vias[0][2].split(".")[0]]
        i, j = sorted((ORDEM.index(ra), ORDEM.index(rb)))
        for k in range(i, j):
            out.setdefault(DIVISAS[k], []).append(dict(rede=f"cabo {nome} ({len(vias)} vias)", g="cabo", a=vias[0][1].split(".")[0],
                                                       b=vias[0][2].split(".")[0], cabo=True,
                                                       diam=dados.get("cabos", {}).get(nome, {}).get("diametro_mm", DIAM_CABO)))
    return out


DIAM_CABO = 6.7     # cabo CAN M12 pronto (PUR, blindado)


def diametro_feixe(fs, awg, dados=None):
    """Diâmetro do feixe: pelo diâmetro do fio por seção (dados.fio.diametro_mm, ex.: FLRY-B) ou, sem ele, do GXL."""
    diam = {float(k): v for k, v in ((dados or {}).get("fio", {}).get("diametro_mm") or {}).items()}
    d_fio = lambda g: diam.get(g) if diam else DIAM_GXL.get(awg.get(g, 18), 2.2)
    soma = sum((d_fio(f["g"]) or 2.2) ** 2 for f in fs if isinstance(f["g"], (int, float)))
    soma += sum(f.get("diam", DIAM_CABO) ** 2 for f in fs if f.get("cabo"))
    return 1.15 * math.sqrt(soma)


def estrategia(rede, reg, gs):
    n, soma = len(gs), sum(gs)
    if rede in ("GND", "GND_MOTOR", "BAT+") and (n > 6 or soma > 6):
        if rede == "BAT+":
            return "Pino de distribuição na saída do fusível principal, terminais olhal"
        if n > 6:
            return f"Barra de terra ({n}+ pontos) com terminais olhal, presa no quadro"
        return "Parafuso de massa no quadro/motor, terminais olhal (máx. ~3 por parafuso)"
    if n > 6:
        return (f"{n} fios é demais para uma luva: duas emendas de ponta lado a lado (até 6 fios cada), "
                "ligadas por um fio curto da seção do tronco, cada uma com termorretrátil com cola 3:1")
    faixa = "0,5–1,5 mm² (22–16 AWG)" if soma <= 1.5 else "1,5–2,5 mm² (16–14 AWG)" if soma <= 2.5 else "4–6 mm² (12–10 AWG)"
    est = f"Emenda de ponta: luva sem isolamento {faixa} + termorretrátil com cola 3:1"
    if len(set(gs)) > 1:
        est += "; bitolas diferentes: enrolar os fios finos no grosso (ou luva de redução)"
    return est


def gerar_rabichos(dados):
    """Mapa dos pinos da placa. A numeração da contraparte é medida na moto."""
    linhas = []
    for rede, info in dados["redes"].items():
        for ref, pino in info["pinos"]:
            conector = dados["conectores"][ref]
            if not conector.get("direto") and ref not in {"J6", "J12"}:
                continue
            bitola = info.get("bitola_pinos", {}).get(f"{ref}.{pino}", info["bitola"])
            linhas.append((ref, pino, rede, info["cor"], bitola, conector["descricao"]))
    with open(os.path.join(AQUI, "rabichos.tsv"), "w", encoding="utf-8", newline="") as f:
        tabela = csv.writer(f, delimiter="\t")
        tabela.writerow(("conector da placa", "pino", "rede", "cor do projeto", "seção (mm²)", "destino"))
        tabela.writerows(sorted(linhas, key=lambda linha: (int(linha[0][1:]), linha[1])))


def gerar():
    dados = carregar()
    gerar_rabichos(dados)
    fios, emendas = topologia(dados)
    awg = {float(k): v for k, v in dados.get("fio", {}).get("awg", {}).items()}
    tipo_fio = dados.get("fio", {}).get("tipo", "").split(":")[0]
    con, cab, lig = [], [], []
    for k, c in dados["conectores"].items():
        desc = c["descricao"] + (" (na PCB)" if k[:1] == "J" and k[1:].isdigit() else "")
        con.append(f"  {k}:\n    type: {json.dumps(desc, ensure_ascii=False)}\n    pincount: {c['pinos']}\n")
        if c.get("modelo"):
            con.append(f"    subtype: {json.dumps(c['modelo'], ensure_ascii=False)}\n")
        if c.get("livres"):
            con.append(f"    notes: {json.dumps('Sem ligação: pino ' + ', '.join(map(str, c['livres'])), ensure_ascii=False)}\n")
    pino = lambda x: x if x in emendas else f"{x.split('.')[0]}: [{x.split('.')[1]}]"
    membros = {sp: [] for sp in emendas}
    for i, f in enumerate(fios, 1):
        g = f["g"]
        nota = f["rede"] + ("" if isinstance(g, (int, float)) else " — " + g) + (" (tronco)" if f["tronco"] else "")
        if f["ra"] != f["rb"]:
            nota += f" — atravessa {f['ra']} ↔ {f['rb']}"
        tipo = json.dumps(f"{tipo_fio} {awg.get(g, '?')} AWG", ensure_ascii=False)
        cab.append(f"  W{i}:\n    wirecount: 1\n    colors: [{dados['redes'][f['rede']]['cor']}]\n    category: bundle\n"
                   + (f"    gauge: {g} mm2\n    type: {tipo}\n" if isinstance(g, (int, float)) else "")
                   + f"    notes: {json.dumps(nota, ensure_ascii=False)}\n")
        lig.append(f"  -\n    - {pino(f['a'])}\n    - W{i}: [1]\n    - {pino(f['b'])}\n")
        for x in (f["a"], f["b"]):
            if x in membros and isinstance(g, (int, float)):
                membros[x].append(g)
    for nome, vias in cabos(dados).items():
        i = len(cab) + 1
        cores = [dados["redes"][r]["cor"] for r, _, _ in vias]
        cab.append(f"  W{i}:\n    wirecount: {len(vias)}\n    colors: [{', '.join(cores)}]\n"
                   + ("    shield: true\n" if dados.get("cabos", {}).get(nome, {}).get("blindado", nome not in dados.get("cabos", {})) else "")

                   + f"    type: {json.dumps(dados.get('cabos', {}).get(nome, {}).get('tipo', 'Cabo ' + nome + ' pronto (M12 5 pinos, blindado, PUR)'), ensure_ascii=False)}\n"
                   f"    notes: {json.dumps(', '.join(r for r, _, _ in vias) + ' — cabo próprio, fora do chicote', ensure_ascii=False)}\n")
        a0, b0 = vias[0][1].split(".")[0], vias[0][2].split(".")[0]
        lig.append(f"  -\n    - {a0}: [{', '.join(a.split('.')[1] for _, a, _ in vias)}]\n    - W{i}: [{', '.join(str(k + 1) for k in range(len(vias)))}]\n"
                   f"    - {b0}: [{', '.join(b.split('.')[1] for _, _, b in vias)}]\n")
    tabela = []
    for sp, e in emendas.items():
        gs = membros[sp]
        est = estrategia(e["rede"], e["regiao"], gs)
        tabela.append((sp, e["rede"], e["regiao"], len(gs), sum(gs), est))
        titulo = json.dumps(f"Emenda {e['rede']} ({e['regiao']})", ensure_ascii=False)
        con.append(f"  {sp}:\n    style: simple\n    type: {titulo}\n"
                   f"    subtype: {json.dumps(est, ensure_ascii=False)}\n"
                   f"    notes: {json.dumps(f'{len(gs)} fios, {sum(gs):.2f} mm² somados'.replace('.', ','), ensure_ascii=False)}\n")
    with open(os.path.join(AQUI, "emendas.tsv"), "w", encoding="utf-8") as f:
        f.write("emenda\trede\tregião\tfios\tseção somada (mm²)\testratégia\n")
        for sp, rede, reg, n, soma, est in sorted(tabela, key=lambda t: (t[2], t[1])):
            f.write(f"{sp}\t{rede}\t{reg}\t{n}\t{soma:.2f}\t{est}\n".replace(f"{soma:.2f}", f"{soma:.2f}".replace(".", ",")))
    resumo = []
    with open(os.path.join(AQUI, "passagens.tsv"), "w", encoding="utf-8") as f:
        f.write("divisa\trede\tbitola (mm²)\tAWG\tde\tpara\n")
        for div, fs in sorted(passagens(dados).items()):
            for x in sorted(fs, key=lambda x: x["rede"]):
                f.write(f"{div}\t{x['rede']}\t{x['g']}\t{awg.get(x['g'], '') if not x.get('cabo') else ''}\t{x['a']}\t{x['b']}\n")
            resumo.append(f"{div}: {len(fs)} fios, feixe ~{diametro_feixe(fs, awg, dados):.0f} mm")
    yml = ("# GERADO por gerar_montagem.py a partir de dados/chicote.json — não editar à mão\n"
           "metadata:\n  title: Chicote Agrale — montagem\n\n"
           "connectors:\n" + "".join(con) + "\ncables:\n" + "".join(cab) + "\nconnections:\n" + "".join(lig))
    caminho = os.path.join(AQUI, "chicote.yml")
    open(caminho, "w", encoding="utf-8").write(yml)
    subprocess.run([WIREVIZ, caminho], check=True, capture_output=True)
    print(f"Montagem: {len(dados['conectores'])} conectores, {len(fios)} fios, {len(emendas)} emendas | " + "; ".join(resumo))
    import guia_bancada
    print(guia_bancada.gerar())


if __name__ == "__main__":
    gerar()
