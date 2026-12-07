"""Guia de bancada do chicote (guia-bancada.html), gerado de dados/chicote.json.

Por zona da moto: componentes a ligar, conectores a montar (pino a pino) e emendas. Depois: lista de corte com
comprimento estimado, cabos prontos, passagens, teste de continuidade e folha de etiquetas. A numeração dos fios (W1, W2…)
é a mesma do diagrama do WireViz (chicote.html).

Comprimentos: estimados pela posição de cada zona na moto (ZONA_XY) e pelo caminho ao longo do quadro; medir na moto com
um barbante e corrigir em dados/chicote.json -> "comprimentos" ({"W12": 1.35} ou {"frente-direita": 1.6}).
"""
import html
import json
import math
import os
from collections import Counter, defaultdict

import gerar_montagem as gm
import ilustracoes as il

AQUI = os.path.dirname(os.path.abspath(__file__))
# posição aproximada de cada zona (m): x ao longo da moto a partir do farol, z altura do chão
ZONA_XY = {"frente": (0.0, 0.90), "tanque_e": (0.35, 0.75), "sob_tanque": (0.50, 0.65), "direita": (0.85, 0.60),
           "motor": (0.55, 0.35), "rabeta": (1.40, 0.75)}
FOLGA = 0.20           # m por fio: 10 cm em cada ponta para crimpar, refazer e acomodar
LACO_DIRECAO = 0.25    # m a mais em quem passa pela articulação: o laço que acompanha o giro do guidão
MESMA_ZONA = 0.40      # m entre dois pontos da mesma zona
# conectores fora dos blocos do chicote
ZONA_FIXA = {"BAT": "direita", "FUS_PRINC": "direita", "ESTATOR": "motor", "BOB_FORCA_M": "motor", "MASSA_MOTOR": "motor",
             "BOB_FAISCA": "sob_tanque", "VELA": "sob_tanque"}


def zonas_dos_conectores(d):
    z = dict(ZONA_FIXA)
    for b in d["blocos"]:
        for k in b["conectores"]:
            z[k] = b["zona"]
    return z


def terminal(d, ponta, g):
    """O que crimpar na ponta do fio."""
    ref = ponta.split(".")[0]
    if ref == "J1":
        return "terminal Mini-Fit HCS (fêmea, 16–24 AWG)"
    if ref == "J2":
        return "terminal Micro-Fit 43030 (fêmea, 20–24 AWG)"
    if ref == "J3":
        return "terminal Mega-Fit (fêmea, 12–14 AWG)"
    m = d["conectores"][ref].get("modelo", "")
    if m.startswith("Deutsch"):
        return "contato Deutsch tam. 16 (soquete 0462-201-16141)"
    if "olhal" in m.lower():
        return f"olhal para {g} mm²"
    if "original" in m:
        return "terminal da contraparte original (medir na peça)"
    if ref == "FUS_PRINC":
        return "terminal do porta-fusível"
    return "emenda no fio do componente (luva + termorretrátil com cola)"


def comprimento(d, f, zona_de):
    manual = d.get("comprimentos", {})
    if f["id"] in manual:
        return manual[f["id"]], True
    za, zb = zona_de(f["a"]), zona_de(f["b"])
    chave = "-".join(sorted((za, zb)))
    if chave in manual:
        return manual[chave], True
    if za == zb:
        L = MESMA_ZONA
    else:
        (xa, ya), (xb, yb) = ZONA_XY[za], ZONA_XY[zb]
        L = abs(xa - xb) + abs(ya - yb) + (LACO_DIRECAO if "frente" in (za, zb) else 0)
    return math.ceil((L + FOLGA) * 20) / 20, False


def gerar(destino=None):
    d = gm.carregar()
    fios, emendas = gm.topologia(d)
    zc = zonas_dos_conectores(d)
    zonas = dict(d["zonas"])
    # emenda: na zona da maioria dos conectores que ela junta
    membros = defaultdict(list)
    for f in fios:
        for x, y in ((f["a"], f["b"]), (f["b"], f["a"])):
            if x in emendas and y not in emendas:
                membros[x].append(zc[y.split(".")[0]])
    zona_emenda = {sp: Counter(m).most_common(1)[0][0] if m else "direita" for sp, m in membros.items()}
    zona_de = lambda x: zona_emenda.get(x, "direita") if x in emendas else zc[x.split(".")[0]]
    for i, f in enumerate(fios, 1):
        f["id"] = f"W{i}"
        f["L"], f["medido"] = comprimento(d, f, zona_de)
    n0 = len(fios)
    prontos = []
    for k, (nome, vias) in enumerate(gm.cabos(d).items(), 1):
        a0, b0 = vias[0][1].split(".")[0], vias[0][2].split(".")[0]
        f = dict(id=f"W{n0 + k}", rede=f"cabo {nome}", a=vias[0][1], b=vias[0][2], g="cabo")
        L, med = comprimento(d, f, zona_de)
        prontos.append(dict(nome=nome, id=f["id"], vias=vias, a=a0, b=b0, L=L, medido=med, **d["cabos"].get(nome, {})))
    E = html.escape
    cor = lambda rede: d["redes"][rede]["cor"] if rede in d["redes"] else ""
    nome_ponta = lambda x: (f"emenda {x}" if x in emendas else x)

    # ---- por conector: pino -> fio
    por_pino = {}
    for f in fios:
        for x, y in ((f["a"], f["b"]), (f["b"], f["a"])):
            if x not in emendas:
                por_pino[x] = (f, y)
    for c in prontos:
        for k, (rede, a, b) in enumerate(c["vias"], 1):
            por_pino[a] = (dict(id=f"{c['id']}/{k}", rede=rede, g=0.5), b)
            por_pino[b] = (dict(id=f"{c['id']}/{k}", rede=rede, g=0.5), a)
    descricao = {k: c["descricao"] for k, c in d["conectores"].items()}

    s = ["<!DOCTYPE html><html lang='pt-br'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
         "<title>Chicote Agrale 27.5 — guia de bancada</title><style>"
         "body{font:14px/1.4 system-ui,sans-serif;max-width:1100px;margin:auto;padding:12px;color:#222}"
         "h1{font-size:22px}h2{border-bottom:2px solid #36c;margin-top:32px}h3{margin:18px 0 6px}"
         "table{border-collapse:collapse;width:100%;margin:6px 0 12px}td,th{border:1px solid #ccc;padding:3px 6px;text-align:left;vertical-align:top}"
         "th{background:#eef}.nota{color:#555;font-size:13px}.est{color:#a60}.box{background:#f6f6f6;padding:8px 12px;border-left:4px solid #36c}"
         ".etq{display:inline-block;border:1px dashed #999;width:46mm;height:12mm;margin:1mm;padding:1mm;font:9pt monospace;overflow:hidden}"
         "@media print{h2{page-break-before:always}h2.primeiro{page-break-before:avoid}}"
         "</style></head><body>"]
    s.append("<h1>Chicote Agrale 27.5 — guia de bancada</h1>"
             "<p class='nota'>Gerado de <code>dados/chicote.json</code>. Os números dos fios (W…) são os mesmos do diagrama "
             "<code>chicote.html</code>. Comprimentos em <span class='est'>laranja</span> são estimados: confira na moto com um "
             f"barbante antes de cortar. Fio: {E(d['fio']['tipo'])}.</p>")
    s.append("<div class='box'><b>Ordem de trabalho</b><ol>"
             "<li>Cortar e etiquetar os fios (lista de corte e folha de etiquetas no fim).</li>"
             "<li>Montar zona por zona, na ordem abaixo: conectores pino a pino, depois as emendas da zona.</li>"
             "<li>Juntar as zonas pelos troncos; passar o feixe pela articulação com o laço folgado e o guidão virado aos dois lados.</li>"
             "<li>Teste de continuidade, ainda na bancada, antes de ligar a bateria.</li></ol></div>")

    # ---- mapa
    troncos = Counter()
    for f in fios + [dict(a=c["a"] + ".1", b=c["b"] + ".1") for c in prontos]:
        za, zb = zona_de(f["a"]), zona_de(f["b"])
        if za != zb:
            troncos[tuple(sorted((za, zb)))] += 1
    por_zona = defaultdict(list)
    for k in d["conectores"]:
        if any(p.split(".")[0] == k for p in por_pino):
            por_zona[zc[k]].append(k)
    emendas_zona = defaultdict(list)
    for sp in emendas:
        emendas_zona[zona_emenda.get(sp, "direita")].append(sp)
    rotulos = {k: k[2:] if k.startswith("X_") else k for k in d["conectores"]}
    s.append("<h2 class='primeiro'>Mapa do chicote na moto</h2>"
             + il.mapa(zonas, ZONA_XY, por_zona, emendas_zona, troncos, rotulos)
             + "<p class='nota'>Os troncos ligam o centro das zonas; o caminho real segue o quadro (por baixo do tanque, "
               "pela coluna da direção e pelo subquadro até a rabeta).</p>")

    # ---- zonas
    s.append("<h2>Por zona da moto</h2>")
    for zid, ztit in zonas.items():
        blocos = [b for b in d["blocos"] if b["zona"] == zid]
        conectores = [k for k in d["conectores"] if zc.get(k) == zid]
        sps = sorted(sp for sp in emendas if zona_emenda.get(sp) == zid)
        s.append(f"<h3>{E(ztit)}</h3><p><b>Componentes a ligar:</b> "
                 + "; ".join(E(b["nome"]) + (" (" + ", ".join(E(c["valor"]) for c in b.get("componentes", [])) + ")"
                                            if b.get("componentes") else "") for b in blocos) + "</p>")
        for k in conectores:
            pinos = sorted((p for p in por_pino if p.split(".")[0] == k), key=lambda p: int(p.split(".")[1]))
            if not pinos:
                continue
            c = d["conectores"][k]
            mapa_pinos = {}
            for p in pinos:
                f, _ = por_pino[p]
                mapa_pinos[int(p.split(".")[1])] = (f["rede"], cor(f["rede"]), f["id"])
            s.append(f"<div style='display:flex;gap:14px;align-items:flex-start;margin-top:14px'>"
                     f"<div>{il.face(k, c['pinos'], c.get('modelo', ''), mapa_pinos)}</div>"
                     f"<p><b>{E(k)}</b> — {E(descricao[k])}<br><span class='nota'>{E(c.get('modelo', ''))}</span><br>"
                     "<span class='nota'>Numeração das cavidades conforme o padrão do fabricante; confira na peça "
                     "(o número vem moldado na carcaça).</span></p></div>"
                     "<table><tr><th>pino</th><th>circuito</th><th>cor</th><th>mm²</th><th>fio</th><th>terminal</th><th>vai até</th></tr>")
            for p in pinos:
                f, y = por_pino[p]
                g = d["redes"].get(f["rede"], {}).get("bitola_pinos", {}).get(p, f["g"])
                s.append(f"<tr><td>{p.split('.')[1]}</td><td>{E(f['rede'])}</td><td>{E(cor(f['rede']))}</td><td>{g}</td>"
                         f"<td>{f['id']}</td><td>{E(terminal(d, p, g))}</td><td>{E(nome_ponta(y))}</td></tr>")
            livres = c.get("livres") or [n for n in range(1, c["pinos"] + 1) if f"{k}.{n}" not in por_pino]
            if livres:
                s.append(f"<tr><td colspan='7' class='nota'>Sem fio (tampão de vedação): pino {', '.join(map(str, livres))}</td></tr>")
            s.append("</table>")
        if sps:
            s.append("<p><b>Emendas desta zona</b></p><table><tr><th>emenda</th><th>circuito</th><th>desenho</th><th>como fazer</th></tr>")
            for sp in sps:
                fs = [f for f in fios if sp in (f["a"], f["b"])]
                gs = [f["g"] for f in fs if isinstance(f["g"], (int, float))]
                outra = lambda f: f["b"] if f["a"] == sp else f["a"]
                desenho = il.emenda(sp, [(f["id"], outra(f), cor(f["rede"]), f["g"]) for f in fs],
                                    tronco=next((f["id"] for f in fs if f["tronco"]), None),
                                    barra=gm.estrategia(emendas[sp]["rede"], emendas[sp]["regiao"], gs).startswith(("Barra", "Parafuso", "Pino")))
                s.append(f"<tr><td>{E(sp)}</td><td>{E(emendas[sp]['rede'])}</td><td>{desenho}</td>"
                         f"<td>{E(gm.estrategia(emendas[sp]['rede'], emendas[sp]['regiao'], gs))}</td></tr>")
            s.append("</table>")

    # ---- cabos prontos
    if prontos:
        s.append("<h2>Cabos prontos</h2>")
        for c in prontos:
            s.append(f"<p><b>{c['id']} — cabo {E(c['nome'])}</b>: {E(c.get('tipo', ''))}. Comprimento "
                     f"<span class='{'' if c['medido'] else 'est'}'>{c['L']:.2f} m</span>, de {E(c['a'])} a {E(c['b'])}."
                     + (f" <span class='nota'>{E(c['obs'])}</span>" if c.get("obs") else "") + "</p>"
                     "<table><tr><th>via</th><th>circuito</th><th>cor no projeto</th><th>ponta A</th><th>ponta B</th></tr>")
            for k, (rede, a, b) in enumerate(c["vias"], 1):
                s.append(f"<tr><td>{k}</td><td>{E(rede)}</td><td>{E(cor(rede))}</td><td>{E(a)}</td><td>{E(b)}</td></tr>")
            s.append("</table><p class='nota'>As cores do cabo comprado não serão as do projeto: anote aqui qual cor do "
                     "cabo ficou em cada via e use a mesma nas duas pontas.</p>")

    # ---- passagens
    s.append("<h2>Passagens entre regiões</h2>")
    awg = {float(k): v for k, v in d["fio"].get("awg", {}).items()}
    for div, fs in sorted(gm.passagens(d).items()):
        s.append(f"<p><b>{E(div)}</b>: {len(fs)} itens, feixe ~{gm.diametro_feixe(fs, awg, d):.0f} mm — "
                 + ", ".join(E(f["rede"]) for f in sorted(fs, key=lambda f: f["rede"])) + "</p>")
    s.append("<p class='nota'>Na articulação: feixe em espiral ou malha trançada, preso no quadro e na mesa da direção, "
             "com um laço que não estica nem dobra com o guidão todo virado a cada lado.</p>")

    # ---- lista de corte
    s.append("<h2>Lista de corte</h2><table><tr><th>fio</th><th>circuito</th><th>cor</th><th>mm²</th><th>m</th>"
             "<th>ponta A</th><th>terminal A</th><th>ponta B</th><th>terminal B</th></tr>")
    total = defaultdict(float)
    for f in fios:
        g = f["g"]
        ta = terminal(d, f["a"], g) if f["a"] not in emendas else "luva da emenda"
        tb = terminal(d, f["b"], g) if f["b"] not in emendas else "luva da emenda"
        total[(g, cor(f["rede"]))] += f["L"]
        s.append(f"<tr><td>{f['id']}</td><td>{E(f['rede'])}{' (tronco)' if f['tronco'] else ''}</td><td>{E(cor(f['rede']))}</td>"
                 f"<td>{E(str(g))}</td><td class='{'' if f['medido'] else 'est'}'>{f['L']:.2f}</td>"
                 f"<td>{E(nome_ponta(f['a']))}</td><td>{E(ta)}</td><td>{E(nome_ponta(f['b']))}</td><td>{E(tb)}</td></tr>")
    s.append("</table><h3>Fio a comprar (soma da lista de corte + 20 %)</h3><table><tr><th>mm²</th><th>cor</th><th>m</th></tr>")
    for (g, c), L in sorted(total.items(), key=lambda x: (str(x[0][0]), x[0][1])):
        s.append(f"<tr><td>{E(str(g))}</td><td>{E(c)}</td><td>{math.ceil(L * 1.2 * 2) / 2:.1f}</td></tr>")
    s.append("</table>")

    # ---- teste de continuidade
    s.append("<h2>Teste de continuidade</h2><p class='nota'>Com o multímetro em continuidade: cada linha deve apitar entre todos "
             "os pontos listados, e não pode apitar contra a linha GND nem contra as vizinhas do mesmo conector.</p>"
             "<table><tr><th>circuito</th><th>pontos que devem apitar juntos</th></tr>")
    pontos = defaultdict(set)
    for f in fios:
        for x in (f["a"], f["b"]):
            if x not in emendas:
                pontos[f["rede"]].add(x)
    for c in prontos:
        for rede, a, b in c["vias"]:
            pontos[rede] |= {a, b}
    for rede in sorted(pontos):
        s.append(f"<tr><td>{E(rede)}</td><td>{', '.join(sorted(pontos[rede]))}</td></tr>")
    s.append("</table>")

    # ---- etiquetas
    s.append("<h2>Etiquetas</h2><p class='nota'>Duas por fio, uma em cada ponta, sob termorretrátil transparente.</p><div>")
    for f in fios + [dict(id=c["id"], rede="cabo " + c["nome"]) for c in prontos]:
        for _ in range(2):
            s.append(f"<span class='etq'><b>{f['id']}</b> {E(f['rede'])}</span>")
    s.append("</div></body></html>")
    destino = destino or os.path.join(AQUI, "guia-bancada.html")
    open(destino, "w", encoding="utf-8").write("".join(s))
    medidos = sum(f["medido"] for f in fios)
    return f"Guia de bancada: {len(fios)} fios + {len(prontos)} cabo(s) pronto(s), {sum(f['L'] for f in fios):.0f} m de fio; " \
           f"comprimentos medidos {medidos}/{len(fios)}"


if __name__ == "__main__":
    print(gerar())
