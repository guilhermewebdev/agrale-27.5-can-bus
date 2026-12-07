"""Orçamento local da JLCPCB (placa + montagem SMT + peças), por andar e em painel, a partir do que gerar.py escreveu:
fabricacao/<andar>/bom-jlcpcb.csv e contas.json (pontos de solda e medidas) de cada caixa, mais kicad/pecas_lcsc.json
(preço e se a peça é basic, de buscar_lcsc.py). Escreve kicad/fabricacao/orcamento.md e orcamento.json.

A JLCPCB não publica a fórmula do preço. Os valores abaixo vêm da tabela levantada pela tscircuit
(github.com/tscircuit/circuit-json-to-jlcpcb-quote, lib/jlcpcb-price-table.ts, versão 2026-11-12), que diz de onde veio
cada número: página de ajuda da JLCPCB, orçamento lido no site ou pedido real. Comparar com um orçamento real de vez em
quando e corrigir aqui. Fora da conta: frete, impostos de importação, peças soldadas à mão (conectores) e o pedido
das peças manuais.

    python3 kicad/orcamento.py [placas fabricadas por andar] [placas montadas por andar]     (padrão: 5 e 2)
"""
import csv
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
TABELA = "2026-11-12"
COTACAO = float(os.environ.get("COTACAO_USD", "5.40"))   # R$ por US$, só para a coluna em reais (ajustar)

# placa nua FR4 1,6 mm, 2 camadas, HASL com chumbo (padrão do site)
OFERTA_LADO_MAX = 100          # oferta vale se os dois lados têm até 100 mm
OFERTA_5 = {2: 2.0, 4: 7.0}    # US$ por pedido de até 5 placas, por número de camadas
OFERTA_10 = {2: 5.0, 4: 15.0}  # até 10 placas (estimativa)
AREA = {2: (8.0, 110.0), 4: (25.0, 123.2)}   # fora da oferta: taxa de engenharia + US$/m² (2 camadas: estimativa ±35 %)
HASL_SEM_CHUMBO = 1.0          # opcional (estimativa)
# painel com vários projetos ("Panel by Customer", Different Design > 1): taxa de painel. Orçamento no site em
# 2026-12-06 (3 projetos, 288 × 107 mm, 4 camadas, 5 unidades): R$ 178,50 ≈ US$ 33; aqui por projeto a mais
PAINEL_POR_PROJETO = 33.06 / 2
COBRE_2OZ = {2: 8.0, 4: 36.0}   # 4 camadas: orçamento no site em 2026-12-06, R$ 237 contra R$ 43 com 1 oz (~US$ 36)   # acréscimo do cobre externo de 2 oz por pedido de até 5–10 placas (estimativa; conferir no site)

ECONOMICA = dict(preparo=8.24, estencil=1.55, nitrogenio=0.91, por_extended=3.09, por_ponto=0.0017, max_montadas=50)
PADRAO = dict(preparo_1=25.56, preparo_2=51.12, estencil_1=8.21, estencil_2=16.42, por_tipo=1.53, por_ponto=0.0016)
CONFERIR_POSICAO = 0.45        # a JLCPCB confere o posicionamento antes de montar (recomendado no primeiro pedido)


def placa_nua(larg, alt, qtd, camadas=2):
    c = f"{camadas} camadas"
    if max(larg, alt) <= OFERTA_LADO_MAX and qtd <= 5:
        return OFERTA_5[camadas], f"{c}, oferta (até 100 × 100 mm, 5 unidades)"
    if max(larg, alt) <= OFERTA_LADO_MAX and qtd <= 10:
        return OFERTA_10[camadas], f"{c}, oferta (até 100 × 100 mm, 10 unidades; estimativa)"
    area = larg * alt * qtd / 1e6
    fixo, m2 = AREA[camadas]
    return fixo + m2 * area, f"{c}, por área ({area:.3f} m²; estimativa)"


def cobrado(peca, usadas):
    """Quantas peças a JLCPCB cobra: basic exatamente as usadas; extended com sobra e mínimo (estimativa da tscircuit)."""
    if peca["basic"]:
        return usadas
    preco = peca["preco_usd"] or 0
    if preco < 0.03:
        return max(usadas + 6, 20)
    if preco < 0.2:
        return usadas + 4
    return usadas


def andares():
    for caixa, pasta in (("Caixa traseira", os.path.join(AQUI, "fabricacao")), ("Caixa da frente", os.path.join(AQUI, "frente", "fabricacao"))):
        arq_m = os.path.join(os.path.dirname(pasta), "renders", "medidas.json")
        arranjo = (json.load(open(arq_m, encoding="utf-8")).get("arranjo") or {}) if os.path.exists(arq_m) else {}
        quais = arranjo.get("placas") or (("unica",) if arranjo.get("andares") == 1 else ("baixo", "cima"))
        for qual in quais:     # ignora saídas de outro arranjo
            d = os.path.join(pasta, qual)
            if os.path.exists(os.path.join(d, "contas.json")):
                yield (f"{caixa}, " + ("placa única" if qual == "unica" else f"andar de {qual}"), list(csv.DictReader(open(os.path.join(d, "bom-jlcpcb.csv"), encoding="utf-8"))),
                       json.load(open(os.path.join(d, "contas.json"))))


def linhas_smt(bom, pecas):
    for l in bom:
        if l["Montagem"].startswith("SMT"):
            yield l, len(l["Designator"].split(",")), pecas.get(f'{l["Footprint"]}|{l["Comment"]}')


def orcar_andar(bom, contas, pecas, fab, mont):
    itens, avisos = [], []
    preco, como = placa_nua(contas["largura_mm"], contas["altura_mm"], fab, contas.get("camadas", 2))
    itens.append((f'Placa {contas["largura_mm"]:g} × {contas["altura_mm"]:g} mm, {fab} unidades: {como}', preco))
    if contas.get("cobre_oz", 1) > 1:
        itens.append((f'Cobre externo de {contas["cobre_oz"]:g} oz (estimativa)', COBRE_2OZ[contas.get("camadas", 2)]))
    e = ECONOMICA
    duas = len(contas.get("faces", [contas.get("face")])) > 1
    # montagem padrão: peças nas duas faces, ou placa fora das opções da econômica. No site em 2026-12-06 o cobre de 2 oz
    # (empilhamento especial) tirou a opção da montagem econômica; a página de capacidades só aceita "standard stack-up"
    padrao = duas or contas.get("cobre_oz", 1) > 1
    if padrao:
        p = PADRAO
        if duas:
            itens += [("Montagem padrão, duas faces: preparação", p["preparo_2"]), ("Estênceis (duas faces)", p["estencil_2"])]
        else:
            itens += [("Montagem padrão (o cobre de 2 oz não entra na econômica): preparação", p["preparo_1"]),
                      ("Estêncil", p["estencil_1"])]
        itens.append(("Conferência do posicionamento pela JLCPCB", CONFERIR_POSICAO))
        if min(contas["largura_mm"], contas["altura_mm"]) < 70:
            avisos.append("montagem padrão pede placa de pelo menos 70 × 70 mm (ou bordas de manuseio)")
    else:
        itens += [("Montagem econômica: preparação", e["preparo"]), ("Estêncil", e["estencil"]), ("Solda com nitrogênio (padrão do site)", e["nitrogenio"]),
                  ("Conferência do posicionamento pela JLCPCB", CONFERIR_POSICAO)]
    extended, custo_pecas, sem_preco = [], 0.0, []
    for l, n, p in linhas_smt(bom, pecas):
        if not p:
            sem_preco.append(l["Comment"])
            extended.append(l["Comment"])              # sem código: conta como extended (pior caso)
            continue
        if not p["basic"] and not p["preferred"]:
            extended.append(l["Comment"])
        q = cobrado(p, n * mont)
        custo_pecas += q * (p["preco_usd"] or 0)
        if p.get("estoque") is not None and p["estoque"] < q:
            avisos.append(f'{l["Comment"]} ({p["lcsc"]}): estoque {p["estoque"]} < {q}')
    if padrao:
        ntipos = len({(p["lcsc"] if p else l["Comment"]) for l, n, p in linhas_smt(bom, pecas)})
        itens.append((f"Carregar peças: {ntipos} tipos × US$ {PADRAO['por_tipo']} (basic também paga)", ntipos * PADRAO["por_tipo"]))
        itens.append((f'Pontos de solda SMT: {contas["pontos_smt"]} × {mont} placas', contas["pontos_smt"] * mont * PADRAO["por_ponto"]))
    else:
        itens.append((f"Carregar peças extended: {len(extended)} tipos × US$ {e['por_extended']}", len(extended) * e["por_extended"]))
        itens.append((f'Pontos de solda SMT: {contas["pontos_smt"]} × {mont} placas', contas["pontos_smt"] * mont * e["por_ponto"]))
    itens.append((f"Peças para {mont} placas (com as sobras que a JLCPCB cobra)", custo_pecas))
    if sem_preco:
        avisos.append("sem código/preço (fora da soma das peças): " + ", ".join(sem_preco))
    if mont > e["max_montadas"]:
        avisos.append(f"montagem econômica vai até {e['max_montadas']} placas")
    return itens, avisos, extended


def orcar_painel(lista, pecas, fab, mont, painel):
    """Todas as placas num painel só: as de baixo têm peças na face de baixo e as de cima na de cima, então o painel
    exige montagem das duas faces, que só a montagem padrão faz."""
    larg, alt = painel["largura_mm"], painel["altura_mm"]
    # o painel é um pedido só: todas as placas saem com o maior número de camadas e o cobre mais grosso entre elas
    cam = painel.get("camadas", max(c.get("camadas", 2) for _, _, c in lista))
    oz = painel.get("cobre_oz", max(c.get("cobre_oz", 1) for _, _, c in lista))
    preco, como = placa_nua(larg, alt, fab, cam)
    p = PADRAO
    itens = [(f"Painel {larg:g} × {alt:g} mm ({painel['placas']} placas), {fab} unidades: {como}", preco)]
    if painel["placas"] > 1:
        itens.append((f"Taxa de painel com {painel['placas']} projetos diferentes", PAINEL_POR_PROJETO * (painel["placas"] - 1)))
    if oz > 1:   # acréscimo proporcional à área (o de tabela é para placas de até 100 × 100 mm; estimativa)
        itens.append((f"Cobre externo de {oz:g} oz (estimativa, proporcional à área)",
                      COBRE_2OZ[cam] * max(1.0, larg * alt / 1e4)))
    itens += [
             ("Montagem padrão, duas faces: preparação", p["preparo_2"]), ("Estênceis (duas faces)", p["estencil_2"]),
             ("Conferência do posicionamento", CONFERIR_POSICAO)]
    tipos, pontos, custo = {}, 0, 0.0
    for _, bom, contas in lista:
        pontos += contas["pontos_smt"]
        for l, n, pc in linhas_smt(bom, pecas):
            k = pc["lcsc"] if pc else l["Comment"]
            tipos.setdefault(k, [pc, 0])[1] += n
    for pc, n in tipos.values():
        if pc:
            custo += cobrado(pc, n * mont) * (pc["preco_usd"] or 0)
    itens += [(f"Carregar peças: {len(tipos)} tipos × US$ {p['por_tipo']} (basic também paga)", len(tipos) * p["por_tipo"]),
              (f"Pontos de solda SMT: {pontos} × {mont} painéis", pontos * mont * p["por_ponto"]),
              (f"Peças para {mont} painéis", custo)]
    return itens


# Entrega no Brasil (pessoa física, remessa internacional; regra desde 12/05/2026, Portaria MF 1.342/2026):
#  - loja certificada no Remessa Conforme: imposto de importação 0 % até US$ 50; acima, 60 % com desconto de US$ 30
#  - loja não certificada: 60 % sobre tudo
#  - ICMS estadual "por dentro" nos dois casos: (valor + frete + II) × ICMS / (1 − ICMS)
# A base (valor aduaneiro) inclui o frete. A JLCPCB NÃO está na lista oficial de certificadas (gov.br/receitafederal,
# "Empresas Certificadas no Programa Remessa Conforme", conferida em 2026-12-07): o cenário que vale é o não certificado.
FRETE_USD = float(os.environ.get("FRETE_USD", "20"))     # estimativa por remessa (Global Standard Direct Line, ~0,5 kg)
ICMS = float(os.environ.get("ICMS", "0.20"))             # 17–20 % conforme o estado


def entregue(valor, frete=None):
    """Custo no Brasil de uma remessa: {"frete", "certificada": (ii, icms, total), "nao_certificada": (...)}."""
    frete = FRETE_USD if frete is None else frete
    base = valor + frete
    res = {"frete": frete, "base": round(base, 2)}
    for nome, ii in (("certificada", 0.0 if base <= 50 else max(0.0, 0.60 * base - 30)), ("nao_certificada", 0.60 * base)):
        icms = (base + ii) * ICMS / (1 - ICMS)
        res[nome] = (round(ii, 2), round(icms, 2), round(base + ii + icms, 2))
    return res


def brl(v):
    return f"R$ {v * COTACAO:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def gerar(fab=5, mont=2):
    arq = os.path.join(AQUI, "pecas_lcsc.json")
    pecas = json.load(open(arq, encoding="utf-8")) if os.path.exists(arq) else {}
    lista = list(andares())
    if not lista:
        return print("Orçamento: sem placas aprovadas (rode gerar.py)")
    md = [f"# Orçamento local da JLCPCB ({fab} placas de cada, {mont} montadas)", "",
          f"Tabela de preços de {TABELA} (tscircuit, levantada de páginas e orçamentos da JLCPCB). Reais a R$ {COTACAO:.2f}/US$. "
          "Fora: conectores e demais peças soldadas à mão. Frete e impostos de importação estimados no fim. Confirmar no orçamento do site antes de pedir.", ""]
    total, resumo = 0.0, {"tabela": TABELA, "fabricadas": fab, "montadas": mont, "cotacao": COTACAO, "andares": []}
    for titulo, bom, contas in lista:
        itens, avisos, extended = orcar_andar(bom, contas, pecas, fab, mont)
        soma = sum(v for _, v in itens)
        total += soma
        resumo["andares"].append({"titulo": titulo, "face": contas.get("face", "?"), "total": round(soma, 2),
                                  "itens": [[t, round(v, 2)] for t, v in itens], "extended": extended, "avisos": avisos})
        md += [f"## {titulo} (peças na face de {contas.get('face', '?')})", "", "| Item | US$ |", "|---|---:|"]
        md += [f"| {t} | {v:.2f} |" for t, v in itens] + [f"| **Total** | **{soma:.2f}** ({brl(soma)}) |", ""]
        if extended:
            md += ["Peças extended (cada tipo paga a taxa): " + ", ".join(extended), ""]
        md += [f"- aviso: {a}" for a in avisos] + ([""] if avisos else [])
    resumo["total_separado"] = round(total, 2)
    tamanhos = {}
    for caixa, pasta in (("Caixa traseira", AQUI), ("Caixa da frente", os.path.join(AQUI, "frente"))):
        arq_m = os.path.join(pasta, "renders", "medidas.json")
        if os.path.exists(arq_m):
            m = json.load(open(arq_m, encoding="utf-8"))
            h = m.get("altura_interna_mm") or 0
            tamanhos[caixa] = {"largura_mm": m["largura_mm"], "comprimento_mm": m["altura_mm"], "altura_mm": h,
                               "volume_cm3": round(m["largura_mm"] * m["altura_mm"] * h / 1000, 1), "arranjo": m.get("arranjo")}
    resumo["tamanhos"] = tamanhos
    if tamanhos:
        md += ["## Tamanho (área das placas × altura interna da caixa)", "", "| Caixa | Largura | Comprimento | Altura | Volume |", "|---|---:|---:|---:|---:|"]
        md += [f"| {c} | {t['largura_mm']:.0f} mm | {t['comprimento_mm']:.0f} mm | {t['altura_mm']:.0f} mm | {t['volume_cm3']:.0f} cm³ |" for c, t in tamanhos.items()]
        md += [""]
    md += [f"## Total, cada andar num pedido separado: US$ {total:.2f} ({brl(total)})", "",
           "Os pedidos vão no mesmo carrinho (um frete só).", ""]
    e = entregue(total)
    resumo["entregue"] = e
    md += ["## Entregue no Brasil (estimativa: frete + impostos de importação)", "",
           f"Frete estimado US$ {e['frete']:.2f} por remessa; ICMS {ICMS:.0%}. Regra de 12/05/2026 (Portaria MF 1.342/2026) para "
           "pessoa física: loja certificada no Remessa Conforme paga 0 % de imposto de importação até US$ 50 e 60 % menos US$ 30 "
           "acima; loja não certificada paga 60 %. A JLCPCB não está na lista oficial de empresas certificadas da Receita "
           "(conferida em 2026-12-07): vale a linha \"não certificada\".", "",
           "| Cenário | Placas + frete | Imposto de importação | ICMS | Total |", "|---|---:|---:|---:|---:|"]
    for nome, rot in (("nao_certificada", "JLCPCB não certificada (situação real)"), ("certificada", "Se fosse certificada (comparação)")):
        ii, icms, tot = e[nome]
        md.append(f"| {rot} | {e['base']:.2f} | {ii:.2f} | {icms:.2f} | **{tot:.2f}** ({brl(tot)}) |")
    md.append("")
    painel_arq = os.path.join(AQUI, "painel", "medidas.json")
    if os.path.exists(painel_arq) and len(lista) >= 2 and all(len(c.get("faces", [1])) == 1 for _, _, c in lista):
        itens = orcar_painel(lista, pecas, fab, mont, json.load(open(painel_arq)))
        soma = sum(v for _, v in itens)
        resumo["total_painel"] = round(soma, 2)
        resumo["painel_itens"] = [[t, round(v, 2)] for t, v in itens]
        md += ["## Comparação: todas as placas num painel só (montagem padrão, duas faces)", "", "| Item | US$ |", "|---|---:|"]
        md += [f"| {t} | {v:.2f} |" for t, v in itens] + [f"| **Total** | **{soma:.2f}** ({brl(soma)}) |", ""]
    os.makedirs(os.path.join(AQUI, "fabricacao"), exist_ok=True)
    open(os.path.join(AQUI, "fabricacao", "orcamento.md"), "w", encoding="utf-8").write("\n".join(md))
    json.dump(resumo, open(os.path.join(AQUI, "fabricacao", "orcamento.json"), "w"), ensure_ascii=False, indent=1)
    extra = f"; painel único US$ {resumo['total_painel']:.2f}" if "total_painel" in resumo else ""
    print(f"Orçamento JLCPCB ({fab} placas, {mont} montadas por andar): andares separados US$ {total:.2f} ({brl(total)}){extra}"
          f"; entregue no Brasil US$ {e['certificada'][2]:.2f}–{e['nao_certificada'][2]:.2f} "
          f"({brl(e['certificada'][2])}–{brl(e['nao_certificada'][2])}, com frete e impostos estimados); detalhes em kicad/fabricacao/orcamento.md")


if __name__ == "__main__":
    a = [int(x) for x in sys.argv[1:3]]
    gerar(*a)
