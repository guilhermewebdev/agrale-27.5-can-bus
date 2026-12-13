"""Arquivos para montagem na JLCPCB a partir da tabela PCB e da placa:
  fabricacao/bom-jlcpcb.csv  — Comment, Designator, Footprint, LCSC Part #, Montagem, Especificação
  fabricacao/cpl-jlcpcb.csv  — Designator, Mid X, Mid Y, Layer, Rotation (só peças SMD montadas pela JLCPCB)

Confirme a correspondência entre o código LCSC, a especificação elétrica e o footprint antes de pedir a montagem.
Peças de furo passante e módulos ficam como "manual" (soldar depois, ou montagem THT opcional da JLCPCB).
"""
import csv
import json
import re
import os
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from collections import defaultdict

import gerar_kicad as g
import gerar_pcb as gp

AQUI = os.path.dirname(os.path.abspath(__file__))
LCSC = {"BTS7008-2EPA": "C534830", "BTS7040-2EPA": "C534839", "SS56": "C18199169", "2N7002BKS": "C68181", "BTS7008-1EPP": "C534828", "BTS7004-1EPP": "C534825", "BTG7007A-1EPW": "C22401264", "Fuse_1812_4532Metric": "C151168", "Fuse_1206_3216Metric": "C22461384", "Fuseholder_Blade_Mini_Keystone_3568": "C5249699",
        # módulo e gravação USB (códigos a conferir no site da LCSC antes do pedido)
        "ESP32-S3-WROOM-1": "C2980297", "AP2112K-3.3": "C51118", "MCP120-xxxxTT": "C461581", "USBLC6-2SC6": "C7519", "USB_C_Receptacle_XKB_U262-16XN-4BVC11": "C319148",
        "ESP32-WROOM-32E": "C701341", "AMS1117-3.3": "C6186", "CH340C": "C84681",
        "USB_C_Receptacle_HRO_TYPE-C-31-M-12": "C165948", "MMBT3904": "C20526",
        # conectores de furo passante (bom-manual.csv), conferidos na lista da JLCPCB em 2026-12-07: Micro-Fit e Mega-Fit
        # Molex originais; o Mini-Fit 5569-12A2 da Molex não está lá, o DLL-5569-12AW (ângulo reto, 4,2 mm) é o compatível
        "MicroFit_16v": "C277731", "MegaFit_2v": "C586017", "MiniFit_12v": "C22365659",
        "PinSocket_2x12_P2.54mm_Vertical": "C692425"}
MPN = {"BTS7008-2EPA": "BTS7008-2EPA", "BTS7040-2EPA": "BTS7040-2EPA", "YC164": "YC164-FR-0710KL", "TLC555xD": "TLC555IDR", "2N7002BKS": "2N7002BKS,115", "BTS7008-1EPP": "BTS7008-1EPP", "BTS7004-1EPP": "BTS7004-1EPP", "BTG7007A-1EPW": "BTG7007A-1EPW",
       "LMR16006YQ5": "LMR16006YQ5DDCRQ1", "ESP32-S3-WROOM-1": "ESP32-S3-WROOM-1U-N8", "AP2112K-3.3": "AP2112K-3.3", "MCP120-xxxxTT": "MCP120T-315I/TT",
       "USBLC6-2SC6": "USBLC6-2SC6", "TJA1051T-3": "TJA1051T/3", "Polyfuse": "1812L050/30PR",
       "NUP2105L": "NUP2105LT1G", "LMV331": "LMV331IDBVR", "MCP6001-OT": "MCP6001T-I/OT",
       "USB_C_Receptacle_USB2.0_16P": "U262-161N-4BVC11"}

# códigos LCSC encontrados por buscar_lcsc.py (preferindo peças "basic"); os de LCSC acima têm prioridade
PECAS = json.load(open(os.path.join(AQUI, "pecas_lcsc.json"), encoding="utf-8")) if os.path.exists(os.path.join(AQUI, "pecas_lcsc.json")) else {}

FIACAO = {v for v in gp.FIOS.values() if v.startswith(("Fios_", "Borne_"))} | {"PinHeader_1x06_P2.54mm_Vertical"}   # não são peças: só pontos de solda / gravação
MANUAL = {"Potentiometer_Bourns_3296W_Vertical", "SW_PUSH_6mm", "Fuseholder_Blade_Mini_Keystone_3568",
          "Modulo_Buck_PROVISORIO", *(f"MiniFit_{n}v" for n in range(2, 15)), *(f"MicroFit_{n}v" for n in range(2, 17)), "MegaFit_2v"}


def manual(fp):
    """Peças soldadas à mão (furo passante): fora do pedido de montagem SMT."""
    return fp in MANUAL or fp.startswith(("PinHeader_2x", "PinSocket_2x", "PinHeader_1x"))


def especificacao(c, fp):
    if fp == "Fuse_1206_3216Metric" and c["valor"].startswith("0.1A"):
        return "Fusível rearmável PTC 1206 0,1 A hold / 0,25 A trip / 60 V (Littelfuse 1206L010/60NR)"
    if fp == "Fuse_1206_3216Metric":
        return "Fusível rearmável PTC 1206 0,35 A hold / 0,75 A trip / 48 V (Littelfuse 1206L035/48NR)"
    lib, val = c["lib"].split(":")[1], c["valor"]
    if fp.startswith("MicroFit_"):
        n = int(fp.split("_")[1][:-1]); m = n + n % 2
        return (f"Conector Molex Micro-Fit 3.0 {m} vias, ângulo reto, com trava e pino de fixação (43045-{m:02d}00)"
                + (f"; usa {n} vias" if n != m else "") + f"; plugue 43025-{m:02d}00 + terminais 43030 da bitola e isolação especificadas no rabicho")
    if fp == "MegaFit_2v":
        return ("Conector Molex Mega-Fit 2 vias, ângulo reto, com trava (76825-0002); plugue 171692-0102 + terminais 172063 "
                "(12–14 AWG) no cabo da bateria")
    if fp.startswith("MiniFit_"):
        n = int(fp.split("_")[1][:-1]); m = n + n % 2
        return (f"Conector Molex Mini-Fit Jr. {m} vias, ângulo reto, com trava e pinos de fixação (5569-{m:02d}A2)"
                + (f"; usa {n} vias" if n != m else "") + f"; plugue 39-01-2{m:02d}0 + terminais HCS (16–24 AWG)")
    tam = fp.split("_")[1] if fp.startswith(("R_", "C_", "L_")) else ""
    if lib == "R" and tam == "2512":
        return f"Resistor 2512 {val} Ω 1 % 2 W (CRH2512F18R0E04Z); leva o pulso do fio do mostrador no 12 V até o F3 abrir"
    if lib == "R":
        if "0.5W" in val:
            return f"Resistor {tam} {val.split()[0].replace('.', ',')} Ω 1 % 0,5 W (ou maior)"
        return f"Resistor {tam} {val} 1 %; conferir potência pelo circuito e pelo tamanho"
    if lib == "C":
        v = {"100nF": "100 nF 50 V X7R", "10nF": "10 nF 50 V X7R", "4.7nF": "4,7 nF 50 V X7R", "1nF": "1 nF 50 V X7R", "10µF": "10 µF 16 V X5R", "1µF": "1 µF 25 V X5R", "10µF 50V": "10 µF 50 V X7R", "1µF 50V": "1 µF 50 V X7R", "47µF 10V": "47 µF 10 V X5R", "22µF 25V": "22 µF 25 V X5R (temporizador da ventoinha)", "470nF": "470 nF 25 V X7R (tempo do pisca; ±10 %)"}[val]
        return f"Capacitor cerâmico {tam} {v}"
    if val == "TLV333":
        return "Amp. op. de deriva zero TLV333IDBVR (TI, offset ~2 µV, −40 a 125 °C), SOT-23-5"
    return {
        "YC164": "Rede YAGEO 4 × 10 kΩ isolados, 1 %, 1206 (4 × 0603, passo 0,8 mm: dá para soldar à mão)",
        "2N7002BKS": "MOSFET duplo Nexperia 2N7002BKS,115, SOT-363",
        "C_Polarized": "Eletrolítico SMD 220 µF 50 V 105 °C, 10 × 10,2 mm, grau automotivo AEC-Q200 (ex.: Panasonic série FK EEE-FK1H221P; preferir a versão resistente a vibração se houver)",
        "D": "Diodo 1N4007 (M7), SMA", "D_Schottky": ("Schottky SS56 (5 A, 60 V), SMA" if val == "SS56" else "Schottky SS14 (1 A, 40 V), SMA") if val.startswith("SS") else "Schottky BAT54WS, SOD-323", "FerriteBead": "Ferrite 1206 600 Ω @ 100 MHz, ≥ 2 A", "LED": "LED verde 0603",
        "2N7002": "MOSFET N 2N7002, SOT-23", "AO3400A": "MOSFET N AO3400A, SOT-23", "DMP3099L": "MOSFET P DMP3099L-7, SOT-23",
        "LMV331": "Comparador LMV331IDBVR, SOT-23-5", "NE555D": "Temporizador NA555DR (TI, −40 a 105 °C), SOIC-8", "TLC555xD": "Temporizador CMOS TLC555IDR (−40 a 85 °C; versão automotiva TLC555QDRQ1), SOIC-8", "Conn_01x04": "Barra de pinos 1 × 4, 2,54 mm, vertical (gravação: cabo adaptador USB-A → 5 V, D−, D+, GND)", "Thermistor_NTC": "Termistor NTC 10 kΩ B3950 1 %, 0603", "D_Zener": "Zener MMSZ5254B (27 V, 500 mW), SOD-123" if "5254" in val else "Zener BZT52C12 (12 V, 500 mW), SOD-323", "MCP6001-OT": "Amp. op. MCP6001T-I/OT, SOT-23-5",
        "BTS7004-1EPP": "Chave automotiva Infineon BTS7004-1EPP, PG-TSDSO-14",
        "BTG7007A-1EPW": "Fusível eletrônico Infineon PROFET Wire Guard BTG7007A-1EPW (XUMA2 de preferência; conferir estoque), PG-TSDSO-14",
        "Polyfuse": "Fusível rearmável PTC 1812 0,5 A hold / 1 A trip / 30 V (Littelfuse 1812L050/30PR)", "BTS7008-1EPP": "Chave automotiva Infineon BTS7008-1EPP, PG-TSDSO-14",
        "Fuse": "Porta-fusível mini (ATM) Keystone 3568 + fusível " + val.replace(" ATM", ""),
        "R_Potentiometer_Trim": f"Trimpot {val.split()[0]}Ω multivoltas SMD, Bourns 3224W (selado, 11 voltas), montado pela JLCPCB; travar o parafuso com trava-rosca fraca ou esmalte depois do ajuste",
        "BTS7008-2EPA": "Chave automotiva Infineon PROFET+2 de dois canais BTS7008-2EPA, PG-TSDSO-14",
        "BTS7040-2EPA": "Chave automotiva Infineon PROFET+2 de dois canais BTS7040-2EPA (19 mΩ), PG-TSDSO-14",
        "LM393": "Comparador duplo LM2903DR2G (onsemi, coletor aberto, −40 a 105 °C), SOIC-8", "L78L05_SOT89": "Regulador linear 78L05 (5 V, 100 mA), SOT-89",
        "AO3401A": "MOSFET P AO3401A, SOT-23", "SW_Push": "Botão táctil 6 × 6 mm THT",
        "TJA1051T-3": "Transceptor CAN TJA1051T/3 (NXP), SOIC-8", "74HC595": "Registrador 74HC595D, SOIC-16",
        "NUP2105L": "Protetor de barramento CAN NUP2105LT1G, SOT-23",
        "Buck_5V": "Módulo buck 5 V, entrada ≥ 40 V (provisório; trocar pelo MP2459 na placa)",
        "ESP32-S3-WROOM-1": "Módulo Espressif ESP32-S3-WROOM-1U-N8 (8 MB, sem PSRAM, antena externa por conector U.FL), soldado na placa",
        "AP2112K-3.3": "Regulador linear de baixa queda AP2112K-3.3 (600 mA), SOT-23-5",
        "MCP120-xxxxTT": "Supervisor de tensão Microchip MCP120T-315I/TT (reset em 3,08 V, dreno aberto), SOT-23",
        "LMR16006YQ5": "Regulador chaveado TI LMR16006YQ5DDCRQ1 (4–40 V, 0,6 A, 5 V fixo), SOT-23-6",
        "L": "Indutor 10 µH ≥ 1 A, 4 × 4 mm (Sunlord SWPA4020S100MT ou equivalente)", "USBLC6-2SC6": "Protetor contra ESD do USB USBLC6-2SC6, SOT-23-6",
        "AMS1117-3.3": "Regulador linear AMS1117-3.3, SOT-223", "CH340C": "Conversor USB-serial WCH CH340C, SOIC-16",
        "USB_C_Receptacle_USB2.0_16P": "Conector USB-C 16 pinos, XKB U262-161N-4BVC11; confirmar orientação na caixa", "MMBT3904": "Transistor NPN MMBT3904, SOT-23",
    }.get(lib, val) if lib != "D_TVS" else f"TVS {val}, SMB (DO-214AA)"


# Correções de rotação e posição para a biblioteca da JLCPCB: o "zero grau" de alguns encapsulamentos no KiCad é diferente
# do da JLCPCB. Fonte: cpl_rotations_db.csv do JLCKicadTools (a mesma base usada pelo kicad-jlcpcb-tools), só as regras
# dos footprints deste projeto. A regra vale para o primeiro padrão que casar. QUEM DECIDE É A PRÉVIA DE MONTAGEM DA
# JLCPCB: conferir o pino 1 de cada peça polarizada lá e corrigir aqui (fica corrigido para sempre).
#   (padrão do footprint, graus a somar, deslocamento x, y em mm no sistema do footprint)
CORRECOES_JLC = [
    (r"^R_Array_Convex_", 90, 0.0, 0.0),
    (r"^SOT-23", -90, 0.0, 0.0),                     # também SOT-23-5 e SOT-23-6
    (r"^SOT-363", 180, 0.0, 0.0),
    (r"^SOIC-", 270, 0.0, 0.0),
    (r"^CP_Elec_10x10", 180, 0.0, 0.0),
    (r"^USB_C_Receptacle_XKB_U262-16XN-4BVC11", 0, 1.44, 0.0),
    (r"^ESP32-S3-WROOM-1U", 270, 0.0, 0.0),          # NÃO está na base: por analogia com "^ESP32-W" (270). Conferir.
]
# sem regra conhecida, conferir na prévia: Infineon_PG-TSDSO-14-22 (chaves BTS/BTG), diodos (D_SMA, D_SMB, SOD-323), LEDs


def rotacao_baixo(r):
    """Peças da face de baixo: a rotação do KiCad espelhada no eixo Y, como no kicad-jlcpcb-tools. Há relato
    (kicad-jlcpcb-tools, issue #636) de que o certo seria (r - 180): o andar de baixo inteiro depende disto, então
    conferir na prévia da JLCPCB antes do primeiro pedido e trocar aqui se as peças aparecerem giradas."""
    return (180 - r) % 360


def cpl(pcb, arq, manuais=()):
    """Arquivo de posicionamento da JLCPCB: centro dos pads soldados, Y para cima, rotação corrigida (CORRECOES_JLC)."""
    import math
    import pcbnew
    board = pcbnew.LoadBoard(pcb)
    n = 0
    contas = {"pontos_smt": 0, "pontos_manuais": 0}
    bb = board.GetBoardEdgesBoundingBox()
    contas["largura_mm"], contas["altura_mm"] = round(pcbnew.ToMM(bb.GetWidth()), 1), round(pcbnew.ToMM(bb.GetHeight()), 1)
    with open(arq, "w", newline="", encoding="utf-8") as o:
        w = csv.writer(o)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
            ref = fp.GetReference()
            soldados = sum(1 for p in fp.Pads() if p.GetAttribute() in (pcbnew.PAD_ATTRIB_SMD, pcbnew.PAD_ATTRIB_PTH))
            if ref in manuais or fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE:
                contas["pontos_manuais"] += soldados
            if ref in manuais or fp.IsDNP() or fp.IsExcludedFromPosFiles() or fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE:
                continue
            pads = [p for p in fp.Pads() if p.GetAttribute() in (pcbnew.PAD_ATTRIB_SMD, pcbnew.PAD_ATTRIB_PTH)]
            if not pads:
                continue
            bb = pads[0].GetBoundingBox()
            for p in pads[1:]:
                bb.Merge(p.GetBoundingBox())
            cx, cy = pcbnew.ToMM(bb.GetCenter().x), pcbnew.ToMM(bb.GetCenter().y)
            baixo = fp.GetLayer() != pcbnew.F_Cu
            r = fp.GetOrientation().AsDegrees()
            r = rotacao_baixo(r) if baixo else r % 360
            nome = str(fp.GetFPID().GetLibItemName())
            regra = next((c for c in CORRECOES_JLC if re.search(c[0], nome)), None)
            if regra:
                _, graus, dx, dy = regra
                if dx or dy:                            # deslocamento no sistema do footprint, girado com ele
                    a = math.radians(r)
                    ox, oy = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
                    cx, cy = cx + (-ox if baixo else ox), cy + oy
                r = (r + graus) % 360
            w.writerow([ref, f"{cx:.3f}mm", f"{-cy:.3f}mm", "Bottom" if baixo else "Top", f"{r:g}"])
            n += 1
            contas["pontos_smt"] += soldados
            contas.setdefault("faces", set()).add("baixo" if baixo else "cima")
    contas["pecas_smt"] = n
    contas["faces"] = sorted(contas.get("faces", ()))
    contas["face"] = contas["faces"][0] if len(contas["faces"]) == 1 else "duas"
    contas["camadas"] = board.GetCopperLayerCount()
    import correntes
    contas["cobre_oz"] = correntes.oz_de("frente" in os.path.basename(pcb), "cima" in os.path.basename(pcb))
    return contas


def gerar(P=None):
    P = P or gp.TRASEIRA
    SAIDA = getattr(P, "saida", os.path.join(P.pasta, "fabricacao"))
    os.makedirs(SAIDA, exist_ok=True)
    grupos = defaultdict(list)
    for c in P.tabela:
        if c["ref"].startswith("#"):
            continue
        fp = gp.footprint_de(c)
        if fp in FIACAO:
            continue
        grupos[(c["valor"], fp, c["lib"])].append(c)
    linhas = []
    for (val, fp, lib), cs in sorted(grupos.items(), key=lambda kv: (manual(kv[0][1]), kv[0][1], kv[0][0])):
        c = cs[0]
        refs = ",".join(sorted((x["ref"] for x in cs), key=lambda r: (r.rstrip("0123456789"), int(r[len(r.rstrip("0123456789")):] or 0))))
        simbolo = lib.split(":")[1]
        mpn = (("1206L010/60NR" if c["valor"].startswith("0.1A") else "1206L035/48NR") if fp == "Fuse_1206_3216Metric"
               else "TLV333IDBVR" if val == "TLV333" else MPN.get(simbolo, ""))
        if fp.startswith(("MicroFit_", "MiniFit_")):
            n = int(fp.split("_")[1][:-1])
            vias = n + n % 2
            mpn = f"43045-{vias:02d}00" if fp.startswith("MicroFit_") else f"5569-{vias:02d}A2"
        elif fp == "MegaFit_2v":
            mpn = "76825-0002"
        linhas.append({"Comment": val, "Designator": refs, "Footprint": fp, "LCSC Part #": (PECAS.get(f"{fp}|{val}", {}).get("lcsc", "") if val.startswith("0.1A") else "") or LCSC.get(fp) or LCSC.get(simbolo) or PECAS.get(f"{fp}|{val}", {}).get("lcsc", ""),
                       "MPN": mpn,
                       "Montagem": "manual" if manual(fp) else "SMT (JLCPCB)", "Especificação": especificacao(c, fp)})
    # a lista da JLCPCB só leva o que ela monta: com os conectores soldados à mão na lista (sem posição no CPL) o site
    # avisa "J90, J1, J2, J15 designators don't exist in the CPL file" (2026-12-06). Os manuais vão para bom-manual.csv
    for nome, parte in (("bom-jlcpcb.csv", [x for x in linhas if x["Montagem"].startswith("SMT")]),
                        ("bom-manual.csv", [x for x in linhas if not x["Montagem"].startswith("SMT")])):
        with open(os.path.join(SAIDA, nome), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(linhas[0]))
            w.writeheader(); w.writerows(parte)
    # posicionamento (pick and place) direto da placa, com as correções da biblioteca da JLCPCB (cpl())
    manuais = {c["ref"] for c in P.tabela if manual(gp.footprint_de(c)) or gp.footprint_de(c) in FIACAO}
    contas = cpl(P.pcb, os.path.join(SAIDA, "cpl-jlcpcb.csv"), manuais)
    n = contas["pecas_smt"]
    json.dump(contas, open(os.path.join(SAIDA, "contas.json"), "w"), indent=1)   # pontos de solda e medidas: orcamento.py
    exportar_placa(P.pcb, SAIDA)
    # opções do pedido: cada placa é um pedido separado e as especificações diferem (camadas, cobre, face montada)
    pedido = [f"# Pedido JLCPCB: {P.titulo}", "",
              f"- Arquivos: gerbers-e-furacao.zip, bom-jlcpcb.csv, cpl-jlcpcb.csv (nesta pasta); bom-manual.csv = peças soldadas à mão (não sobe)",
              f"- Camadas: {contas['camadas']}" + (" (empilhamento padrão da JLCPCB; a 1ª interna é o plano de GND)" if contas["camadas"] == 4 else ""),
              f"- Medidas: {contas.get('largura_mm', 0):.1f} × {contas.get('altura_mm', 0):.1f} mm; espessura 1,6 mm; FR-4",
              f"- Cobre externo: {contas['cobre_oz']:g} oz" + (" (as trilhas de potência foram dimensionadas para isso: não reduzir)" if contas["cobre_oz"] > 1 else "")
              + ("; internas 0,5 oz" if contas["camadas"] == 4 else ""),
              "- Acabamento: HASL com chumbo (padrão); máscara verde",
              f"- Montagem: econômica, face {'de baixo (Bottom)' if contas['face'] == 'baixo' else 'de cima (Top)'} só; "
              f"{contas['pecas_smt']} peças SMT, 2 placas montadas de 5"]
    open(os.path.join(SAIDA, "pedido.md"), "w", encoding="utf-8").write("\n".join(pedido) + "\n")
    smt = sum(len(x["Designator"].split(",")) for x in linhas if x["Montagem"].startswith("SMT"))
    print(f"Fabricação ({P.titulo}): {len(linhas)} itens na lista ({smt} peças SMT pela JLCPCB, {len(manuais)} manuais); posicionamento de {n} peças")


def exportar_placa(pcb, saida):
    internas = "In1.Cu,In2.Cu," if '"In1.Cu"' in open(pcb, encoding="utf-8").read() else ""
    camadas = f"F.Cu,{internas}B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,B.Paste,Edge.Cuts"
    with tempfile.TemporaryDirectory(dir=saida) as temp:
        pasta = Path(temp)
        for parametros in (["gerbers", "--layers", camadas, "--no-protel-ext"], ["drill", "--format", "excellon", "--excellon-separate-th"]):
            subprocess.run(["kicad-cli", "pcb", "export", *parametros, "-o", temp + os.sep, pcb], check=True)
        zip_temporario = pasta / "gerbers-e-furacao.zip"
        arquivos = sorted(pasta.iterdir())
        if not any(f.suffix == ".drl" for f in arquivos) or not any(f.suffix == ".gbr" for f in arquivos):
            raise RuntimeError("KiCad não gerou os Gerbers e a furação esperados")
        with ZipFile(zip_temporario, "w", compression=ZIP_DEFLATED) as pacote:
            for arquivo in arquivos:
                pacote.write(arquivo, arquivo.name)
        zip_temporario.replace(Path(saida) / zip_temporario.name)


if __name__ == "__main__":
    gerar()
