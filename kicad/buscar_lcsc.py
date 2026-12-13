"""Procura na base de peças da JLCPCB (jlcsearch, da tscircuit: https://jlcsearch.tscircuit.com) o código LCSC de cada
linha das listas de montagem, preferindo peças "basic" (montagem econômica sem a taxa de US$ 3 por tipo de peça), depois
"preferred", depois a de maior estoque. Grava kicad/pecas_lcsc.json, que é FONTE do projeto (versionado): o gerador de
fabricação e o orçamento leem dele, sem depender da rede.

    python3 kicad/buscar_lcsc.py            # procura só as linhas que ainda não estão no arquivo
    python3 kicad/buscar_lcsc.py --tudo     # procura de novo tudo (preço e estoque mudam), menos as linhas "fixo"

Linhas com "fixo": true foram conferidas à mão e nunca são trocadas. Os códigos de gerar_fabricacao.LCSC (escolhidos à
mão) só ganham aqui o preço e se são basic. Roda no computador (só usa a biblioteca padrão), depois de gerar.py ter
escrito as listas fabricacao/*/bom-jlcpcb.csv.
"""
import csv
import glob
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
ARQ = os.path.join(AQUI, "pecas_lcsc.json")
API = "https://jlcsearch.tscircuit.com"

# o que buscar quando o valor da lista não serve como texto de busca (chave: Comment da lista)
BUSCA = {
    "1N4007": "M7 diode", "SS14": "SS14", "BAT54": "BAT54WS", "BZT52C12 (12 V)": "BZT52C12", "LED verde": "green 0603 LED",
    "Ferrite 2A": "1206 600Ω ferrite bead", "10µH 1A": "SWPA4020S100MT", "AO3400": "AO3400A", "74HC595": "74HC595D",
    "NTC 10k B3950": "NTC 10k 3950 0603", "220µF 50V SMD automotivo": "220uF 50V 10x10", "0.5A 30V PTC": "1812L050/30PR",
}
# códigos escolhidos à mão quando a busca por texto não acha a peça certa (ela devolve no máximo 40 resultados e às vezes
# só cópias de outros fabricantes): chave = "Footprint|Comment" da lista
FIXOS = {
    "D_SMB|SMBJ36A": "C5331118",        # SMBJ36A unidirecional (a busca por texto não acha o SMBJ33A)
    "SOT-23|AO3400": "C20917",          # AO3400A (Alpha & Omega), basic
    "SOT-23|2N7002": "C8545",           # 2N7002, basic
    "SOT-23|BSS138": "C7420339",        # BSS138 50 V (preferred: sem taxa)
    "SOT-23|SI2319CDS": "C146287",      # SI2319CDS-T1-GE3 (Vishay), P 40 V, VGS ±20 V
    "SOT-23|TL431": "C23892",           # TL431AIDBZR (TI): pinagem DBZ = símbolo TL431DBZ (1 K, 2 REF, 3 A)
    "SOT-23-5|TLV333": "C473369",       # TLV333IDBVR (TI), deriva zero
    "D_SOD-123|B5819W": "C8598",        # B5819W 40 V 1 A, basic
    "D_SOD-123|1N4148W": "C81598",      # 1N4148W 75 V, basic
    "D_SOD-323|BZT52C8V2": "C2932770",  # BZT52C8V2S 8,2 V
    "SOT-23-5|LMV331": "C34731",        # LMV331IDBVR (TI)
    "SOT-23-5|MCP6001": "C116490",      # MCP6001T-I/OT (Microchip)
    "SOIC-8_3.9x4.9mm_P1.27mm|LM2903": "C57474",   # LM2903DR2G (onsemi), −40 a 125 °C (o LM393 é só 0 a 70 °C)
    "SOIC-8_3.9x4.9mm_P1.27mm|NA555": "C128415",   # NA555DR (TI), −40 a 105 °C (o NE555 é só 0 a 70 °C)
    "SOT-23-6|LMR16006YQ5": "C962072",  # LMR16006YQ5DDCRQ1 (TI): estoque quase zerado na JLCPCB em 2026-12
    "R_2512_6332Metric|18": "C175248",  # CRH2512F18R0E04Z 2 W 1 % (R60/R61: pulso com o fio do mostrador no 12 V)
    "Fuse_1206_3216Metric|0.1A 60V PTC 1206": "C7542927",  # 1206L010/60NR (Littelfuse), 0,1 A hold / 0,25 A trip
    "R_0603_1608Metric|NTC 10k B3950": "C279936",                # SDNT1608X103F3950FTF (Sunlord), 10 kΩ 1 % B3950
    "R_Array_Convex_4x0603|YC164-FR-0710KL": "C110924",          # YAGEO YC164-FR-0710KL
}
# encapsulamento da JLCPCB aceito para cada footprint (expressão regular no campo "package")
PACOTE = {
    "SOT-23": r"^SOT-23(-3)?$|^SOT-23\(TO-236\)$", "SOT-23-5": r"SOT-23-5|SOT-25|SOT-753", "SOT-23-6": r"SOT-23-6|SOT-26",
    "SOT-363": r"SOT-363|SC-70-6|SC-88", "SOIC-8": r"SOIC-8|SOP-8", "SOIC-16": r"SOIC-16|SOP-16", "D_SMA": r"SMA|DO-214AC",
    "D_SMB": r"SMB|DO-214AA", "D_SOD-323": r"SOD-323", "LED_0603": r"0603", "L_1206": r"1206", "L_Sunlord_SWPA4020": r"4020|4x4",
    "CP_Elec_10x10": r"10x10|10\*10", "R_Array_Convex_4x0603": r"0603x4|1206", "R_0603": r"0603", "R_0805": r"0805", "R_1206": r"1206", "R_2010": r"2010", "R_2512": r"2512", "Fuse_1206": r"1206", "D_SOD-123": r"SOD-123", "Fuse_1812": r"1812",
}


def codigos_manuais():
    """Códigos do dicionário LCSC de gerar_fabricacao.py (escolhidos à mão), lidos do texto: sem importar o KiCad."""
    import ast
    fonte = open(os.path.join(AQUI, "gerar_fabricacao.py"), encoding="utf-8").read()
    for no in ast.parse(fonte).body:
        if isinstance(no, ast.Assign) and getattr(no.targets[0], "id", "") == "LCSC":
            return set(ast.literal_eval(no.value).values())
    return set()


MANUAIS = codigos_manuais()


def pedir(caminho, **q):
    url = f"{API}/{caminho}?" + urllib.parse.urlencode(q)
    for tentativa in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "kicad-bom-lookup"}), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 400:                               # busca recusada (texto curto demais): sem resultado
                return {"components": []}
            time.sleep(1 + tentativa)                       # 500 quando sobrecarregada: espera e tenta de novo
        except OSError:
            time.sleep(1 + tentativa)
    raise RuntimeError(f"jlcsearch não respondeu: {url}")


def valor_si(txt):
    """'4.7k' → 4700, '100nF' → 1e-7, '0Ω' → 0, '1M' → 1e6, '23.7 1% 0.5W' → 23.7."""
    m = re.match(r"\s*([\d.]+)\s*([pnuµmkM]?)", txt)
    mult = {"": 1, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6}[m.group(2)]
    return float(m.group(1)) * mult


def ordem(p):
    """Melhor primeiro: basic, preferred, com estoque, mais barata."""
    return (not p.get("is_basic"), not p.get("is_preferred"), -(p.get("stock") or 0) if not p.get("is_basic") else 0,
            p.get("price1", p.get("price")) or 9)


def registro(p, como):
    return {"lcsc": f"C{p['lcsc']}", "fabricante": p.get("mfr", ""), "descricao": p.get("description", "")[:120],
            "pacote": p.get("package", ""), "basic": bool(p.get("is_basic")), "preferred": bool(p.get("is_preferred")),
            "preco_usd": p.get("price1", p.get("price")), "estoque": p.get("stock"), "como": como,
            "data": time.strftime("%Y-%m-%d")}


def resistor(linha):
    val = linha["Comment"]
    pacote = re.search(r"_(\d{4})_", linha["Footprint"]).group(1)
    r = 0.0 if val.startswith("0Ω") else valor_si(val)
    q = {"package": pacote, "resistance": r if r else 0}
    for filtro in ({"is_basic": "true"}, {}):
        cands = pedir("resistors/list.json", **q, **filtro)["resistors"]
        cands = [c for c in cands if abs((c["resistance"] or 0) - r) <= r * 1e-3 and not c.get("is_potentiometer")
                 and (r == 0 or (c.get("tolerance_fraction") or 1) <= 0.01)
                 and ("0.5W" not in val or (c.get("power_watts") or 0) >= 500)]
        if cands:
            return registro(sorted(cands, key=ordem)[0], "resistor por valor e tamanho")


def tensao_de(c):
    """Tensão nominal do capacitor: o campo da base, ou o "50V" da descrição quando o campo vem vazio."""
    m = re.search(r"(\d+(?:\.\d+)?)V\b", c.get("description") or "")
    return c.get("voltage_rating") or (float(m.group(1)) if m else 0)


def capacitor(linha):
    val, spec = linha["Comment"], linha["Especificação"]
    pacote = re.search(r"_(\d{4})_", linha["Footprint"]).group(1)
    tensao = float(re.search(r"([\d,]+) V", spec).group(1).replace(",", "."))
    dieletrico = re.search(r"X7R|X5R|C0G|NP0", spec)
    for filtro in ({"is_basic": "true"}, {}):
        cands = pedir("capacitors/list.json", package=pacote, capacitance=f"{valor_si(val):g}", **filtro)["capacitors"]
        cands = [c for c in cands if tensao_de(c) >= tensao
                 and (not dieletrico or (c.get("temperature_coefficient") or "") in (dieletrico.group(), "X7R"))]
        if cands:
            return registro(sorted(cands, key=ordem)[0], f"capacitor ≥ {tensao:g} V por valor e tamanho")


def busca(linha, texto=None):
    texto = texto or BUSCA.get(linha["Comment"]) or linha["MPN"] or linha["Comment"]
    pac = next((v for k, v in PACOTE.items() if linha["Footprint"].startswith(k)), None)
    cands = pedir("api/search", q=texto, limit=40)["components"]
    base = re.sub(r"[^A-Z0-9]", "", texto.upper())[:6]
    if not texto.startswith("C") or not texto[1:].isdigit():
        cands = [c for c in cands if (not pac or re.search(pac, c.get("package") or ""))
                 and (" " in texto or base in re.sub(r"[^A-Z0-9]", "", (c.get("mfr") or "").upper()))]
    if cands:
        return registro(sorted(cands, key=ordem)[0], f"busca '{texto}'")


def procurar(linha, codigo_fixo):
    if codigo_fixo:
        r = busca(linha, codigo_fixo)
        if r:
            r["como"] = "código escolhido à mão"
        return r
    fp = linha["Footprint"]
    if fp.startswith("R_") and not fp.startswith("R_Array") and not linha["Comment"].startswith("NTC"):
        return resistor(linha)
    if fp.startswith("C_"):
        return capacitor(linha)
    return busca(linha)


def main():
    tudo = "--tudo" in sys.argv
    pecas = json.load(open(ARQ, encoding="utf-8")) if os.path.exists(ARQ) else {}
    listas = sorted(glob.glob(os.path.join(AQUI, "fabricacao", "*", "bom-jlcpcb.csv"))
                    + glob.glob(os.path.join(AQUI, "frente", "fabricacao", "*", "bom-jlcpcb.csv")))
    if not listas:
        sys.exit("Rode gerar.py antes: não há listas de montagem.")
    vistas, faltam = set(), []
    for arq in listas:
        for linha in csv.DictReader(open(arq, encoding="utf-8")):
            chave = f'{linha["Footprint"]}|{linha["Comment"]}'
            if not linha["Montagem"].startswith("SMT") or chave in vistas:
                continue
            vistas.add(chave)
            atual = pecas.get(chave, {})
            if atual.get("fixo") or (atual and not tudo):
                continue
            codigo = linha["LCSC Part #"] if linha["LCSC Part #"] in MANUAIS else ""   # só os de gerar_fabricacao.LCSC são fixos
            r = procurar(linha, FIXOS.get(chave) or codigo)
            if r:
                pecas[chave] = r
                print(f'{chave:60} {r["lcsc"]:>10} {"basic" if r["basic"] else "preferred" if r["preferred"] else "EXTENDED":9} '
                      f'US$ {r["preco_usd"] or 0:.4f}  {r["fabricante"]}')
            else:
                faltam.append(chave)
    json.dump(dict(sorted(pecas.items())), open(ARQ, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(vistas)} linhas SMT; {len(faltam)} sem resultado (escolher à mão e marcar \"fixo\": true):")
    for f in faltam:
        print("  -", f)


if __name__ == "__main__":
    main()
