"""Gera a placa (agrale.kicad_pcb) a partir da tabela PCB de gerar_kicad.py: footprints, ligações e uma
disposição inicial por blocos (fusíveis na borda, chaves automotivas, alimentação, ESP32, mostrador, conectores).

As trilhas ainda não são roteadas: a placa mostra tamanho, disposição e as ligações a fazer (ratsnest).
Footprints: biblioteca oficial do KiCad (tag 9.0.9, baixada para Agrale.pretty, inclusive o módulo ESP32-S3-WROOM-1 com a
área proibida da antena) + do projeto: módulo buck (provisório, conferir com a peça real).
"""
import math
import os
import re
import subprocess
import urllib.request

import pcbnew

import gerar_kicad as g

AQUI = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(AQUI, "Agrale.pretty")
TAG = "9.0.9"
OFICIAIS = {  # nome -> pasta na biblioteca oficial
    "PinHeader_2x12_P2.54mm_Vertical": "Connector_PinHeader_2.54mm",
    "R_Array_Convex_4x0402": "Resistor_SMD", "SOT-363_SC-70-6": "Package_TO_SOT_SMD",
    "R_0805_2012Metric": "Resistor_SMD", "R_2010_5025Metric": "Resistor_SMD", "C_0805_2012Metric": "Capacitor_SMD",
    "R_0603_1608Metric": "Resistor_SMD", "C_0603_1608Metric": "Capacitor_SMD", "LED_0603_1608Metric": "LED_SMD",
    "CP_Elec_10x10": "Capacitor_SMD", "ESP32-S3-WROOM-1": "RF_Module", "SOT-23-6": "Package_TO_SOT_SMD", "L_Sunlord_SWPA4020S": "Inductor_SMD", "Fuse_1812_4532Metric": "Fuse", "USB_C_Receptacle_XKB_U262-16XN-4BVC11": "Connector_USB",
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12": "Connector_USB", "SOT-223-3_TabPin2": "Package_TO_SOT_SMD",
    **{f"Molex_Mini-Fit_Jr_5569-{n:02d}A2_2x{n // 2:02d}_P4.20mm_Horizontal": "Connector_Molex" for n in (2, 4, 6, 8, 10, 12)},
    **{f"Molex_Micro-Fit_3.0_43045-{n:02d}00_2x{n // 2:02d}_P3.00mm_Horizontal": "Connector_Molex" for n in (2, 4, 6, 8, 10, 12)},
    "PinHeader_1x06_P2.54mm_Vertical": "Connector_PinHeader_2.54mm", "D_SMA": "Diode_SMD", "D_SMB": "Diode_SMD", "D_SOD-323": "Diode_SMD",
    "SOT-23": "Package_TO_SOT_SMD", "SOIC-8_3.9x4.9mm_P1.27mm": "Package_SO", "SOIC-16_3.9x9.9mm_P1.27mm": "Package_SO", "SOT-23-5": "Package_TO_SOT_SMD", "Infineon_PG-TSDSO-14-22": "Package_SO",
    "Fuseholder_Blade_Mini_Keystone_3568": "Fuse", "Potentiometer_Bourns_3296W_Vertical": "Potentiometer_THT",
    "SW_PUSH_6mm": "Button_Switch_THT", "MountingHole_3.2mm_M3": "MountingHole", "C_1206_3216Metric": "Capacitor_SMD", "L_1206_3216Metric": "Inductor_SMD", "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal": "TerminalBlock_Phoenix",
}


def _pad(num, x, y, tam=2.6, furo=1.6):
    return (f'\t(pad "{num}" thru_hole circle (at {x:.3f} {y:.3f}) (size {tam} {tam}) (drill {furo}) '
            f'(layers "*.Cu" "*.Mask") (uuid "{g.U("pad", num, x, y)}"))\n')


def _provisorio(nome, descr, w, h, pads):
    linhas = [f'(footprint "{nome}"\n\t(version 20241229)\n\t(generator "agrale")\n\t(layer "F.Cu")\n\t(descr "{descr}")\n',
              f'\t(property "Reference" "REF**" (at 0 {-h / 2 - 1.5:.2f} 0) (layer "F.SilkS") (uuid "{g.U("ref", nome)}") '
              f'(effects (font (size 1 1) (thickness 0.15))))\n',
              f'\t(property "Value" "{nome}" (at 0 {h / 2 + 1.5:.2f} 0) (layer "F.Fab") (uuid "{g.U("val", nome)}") '
              f'(effects (font (size 1 1) (thickness 0.15))))\n',
              '\t(attr through_hole)\n']
    for camada, larg in (("F.SilkS", 0.12), ("F.CrtYd", 0.05), ("F.Fab", 0.1)):
        linhas.append(f'\t(fp_rect (start {-w / 2:.2f} {-h / 2:.2f}) (end {w / 2:.2f} {h / 2:.2f}) '
                      f'(stroke (width {larg}) (type solid)) (fill none) (layer "{camada}") (uuid "{g.U("r", nome, camada)}"))\n')
    linhas.append(f'\t(fp_text user "PROVISÓRIO" (at 0 0 0) (layer "F.Fab") (uuid "{g.U("t", nome)}") '
                  f'(effects (font (size 1.5 1.5) (thickness 0.2))))\n')
    linhas += [_pad(*p) for p in pads]
    return "".join(linhas) + ")\n"


# módulo ESP32-S3-WROOM-1 na borda da placa: o footprint oficial traz a área livre de 48 × 21 mm pedida quando a antena
# fica no meio da placa. Aqui a antena encosta na borda, então basta a área livre embaixo da própria antena.
LADO_MAX = 96.0       # placa até ~100 × 100 mm (a borda e os furos somam uns 4 mm): faixa mais barata de fabricação
ESP_MOD = "ESP32-S3-WROOM-1_Borda"
ESP_CORPO = (-9.0, -12.75, 9.0, 12.75)          # corpo do módulo (18 × 25,5 mm); antena de y = -12,75 a -6,56


def _modulo_na_borda():
    arv = g.ler(open(os.path.join(LIB, "ESP32-S3-WROOM-1.kicad_mod"), encoding="utf-8").read())[0]
    x0, y0, x1, y1 = ESP_CORPO

    def coords(no):
        out = []
        if isinstance(no, list):
            if no and no[0] in ("start", "end", "xy", "center", "mid") and len(no) >= 3:
                out.append((float(no[1]), float(no[2])))
            for x in no:
                out += coords(x)
        return out
    novo = []
    for x in arv:
        if isinstance(x, list) and x and x[0] in ("fp_line", "fp_rect", "fp_poly", "fp_arc", "fp_circle"):
            if any(not (x0 - 0.6 <= px <= x1 + 0.6 and y0 - 0.6 <= py <= y1 + 1.0) for px, py in coords(x)):
                continue                      # contorno da área livre grande: sai
        if isinstance(x, list) and x and x[0] == "zone":
            for k, y in enumerate(x):         # área livre só embaixo da antena (até a borda da placa)
                if isinstance(y, list) and y and y[0] == "polygon":
                    x[k] = ["polygon", ["pts", ["xy", "-9.25", "-12.95"], ["xy", "9.25", "-12.95"],
                                              ["xy", "9.25", "-6.3"], ["xy", "-9.25", "-6.3"]]]
        novo.append(x)
    novo[1] = '"' + ESP_MOD + '"'
    novo.append(["fp_rect", ["start", "-9.45", "-12.95"], ["end", "9.45", "13.75"], ["stroke", ["width", "0.05"], ["type", "solid"]],
                 ["fill", "none"], ["layer", '"F.CrtYd"'], ["uuid", '"' + g.U("cy", ESP_MOD) + '"']])
    txt = g.escrever(novo).replace("(drill 0.2)", "(drill 0.3)")     # vias térmicas no mínimo do fabricante
    return txt + "\n"


def _fiacao(nome, descr, n, passo, furo, pad, ancora, dx):
    """Fios soldados direto na placa: para cada fio, um furo metalizado (pad) e, mais perto da borda (x negativo),
    um furo de ancoragem sem cobre por onde o fio passa antes de ser soldado (alívio de esforço)."""
    h = passo * (n - 1)
    linhas = [f'(footprint "{nome}"\n\t(version 20241229)\n\t(generator "agrale")\n\t(layer "F.Cu")\n\t(descr "{descr}")\n',
              f'\t(property "Reference" "REF**" (at 0 -{passo:.2f} 0) (layer "F.SilkS") (uuid "{g.U("ref", nome)}") '
              f'(effects (font (size 1 1) (thickness 0.15))))\n',
              f'\t(property "Value" "{nome}" (at 0 {h + passo:.2f} 0) (layer "F.Fab") (uuid "{g.U("val", nome)}") '
              f'(effects (font (size 1 1) (thickness 0.15))))\n', '\t(attr through_hole)\n']
    x0, x1 = -dx - ancora / 2 - 0.5, pad / 2 + 0.5
    for camada, larg in (("F.CrtYd", 0.05), ("F.Fab", 0.1)):
        linhas.append(f'\t(fp_rect (start {x0:.2f} {-passo / 2:.2f}) (end {x1:.2f} {h + passo / 2:.2f}) '
                      f'(stroke (width {larg}) (type solid)) (fill none) (layer "{camada}") (uuid "{g.U("r", nome, camada)}"))\n')
    for i in range(n):
        y = passo * i
        linhas.append(f'\t(pad "{i + 1}" thru_hole circle (at 0 {y:.2f}) (size {pad} {pad}) (drill {furo}) '
                      f'(layers "*.Cu" "*.Mask") (uuid "{g.U("pad", nome, i)}"))\n')
        linhas.append(f'\t(pad "" np_thru_hole circle (at {-dx:.2f} {y:.2f}) (size {ancora} {ancora}) (drill {ancora}) '
                      f'(layers "*.Cu" "*.Mask") (uuid "{g.U("anc", nome, i)}"))\n')
        linhas.append(f'\t(fp_line (start {-dx + ancora / 2 + 0.3:.2f} {y:.2f}) (end {-pad / 2 - 0.3:.2f} {y:.2f}) '
                      f'(stroke (width 0.12) (type solid)) (layer "F.SilkS") (uuid "{g.U("l", nome, i)}"))\n')
    return "".join(linhas) + ")\n"


_BIBLIOTECA_PRONTA = False


def preparar_biblioteca():
    global _BIBLIOTECA_PRONTA
    if _BIBLIOTECA_PRONTA:      # já preparada nesta execução (as placas rodam em paralelo e não podem regravar)
        return
    os.makedirs(LIB, exist_ok=True)
    for nome, pasta in OFICIAIS.items():
        destino = os.path.join(LIB, nome + ".kicad_mod")
        if not os.path.exists(destino):
            url = f"https://gitlab.com/kicad/libraries/kicad-footprints/-/raw/{TAG}/{pasta}.pretty/{urllib.request.quote(nome)}.kicad_mod"
            urllib.request.urlretrieve(url, destino)
    prov = {
        "Modulo_Buck_PROVISORIO": ("Módulo buck 5 V (ex.: LM2596HV) — PROVISÓRIO: medir o módulo real (1 IN+, 2 IN-, 3 OUT+, 4 OUT-)",
                                   44, 21, [("1", -20, -8), ("2", -20, 8), ("3", 20, -8), ("4", 20, 8)]),
    }
    fiacao = {
        "Fios_Soldados_12x1.5mm2": ("12 fios de 1,5 mm² soldados, com furo de ancoragem (rabicho até o Deutsch DT04-12PA da caixa)",
                                    12, 5.08, 1.8, 3.0, 3.2, 4.0),
        **{f"Fios_Soldados_{n}x1.5mm2": (f"{n} fios de até 1,5 mm² soldados, com furo de ancoragem (rabicho até o conector da parede da caixa)",
                                         n, 5.08, 1.8, 3.0, 3.2, 4.0) for n in (2, 3, 4, 5, 6, 8)},
        "Fios_Soldados_2x2.5mm2": ("2 fios de 2,5 mm² soldados, com furo de ancoragem (rabicho até o Deutsch DTP04-2P da caixa)",
                                   2, 7.62, 2.4, 4.0, 3.8, 4.6),
    }
    for nome, args in fiacao.items():
        with open(os.path.join(LIB, nome + ".kicad_mod"), "w", encoding="utf-8") as f:
            f.write(_fiacao(nome, *args))
    for nome, (descr, w, h, pads) in prov.items():
        with open(os.path.join(LIB, nome + ".kicad_mod"), "w", encoding="utf-8") as f:
            f.write(_provisorio(nome, descr, w, h, pads))
    # variante das chaves PROFET: pads 8–14 (saída; o 11 é n.c.) alargados até se tocarem -> barra única de saída
    orig = open(os.path.join(LIB, "Infineon_PG-TSDSO-14-22.kicad_mod"), encoding="utf-8").read()
    var = orig.replace('(footprint "Infineon_PG-TSDSO-14-22"', '(footprint "Infineon_PG-TSDSO-14-22_SaidaUnida"', 1)
    for n in ("8", "9", "10", "11", "12", "13", "14"):
        var = re.sub(r'(\(pad "%s" smd rect\s*\(at [^)]*\)\s*)\(size 1\.31 0\.45\)' % n, r'\1(size 1.31 0.66)', var)
    assert var.count("(size 1.31 0.66)") == 7, "variante do TSDSO: pads de saída não encontrados"
    # Prolonga a ponta externa dos pads em 0,24 mm; mantém o lado interno e a distância entre sinais.
    def alongar_pad(m):
        x = float(m[2])
        return f"{m[1]}{x + math.copysign(0.12, x):g}{m[3]}1.55{m[4]}"

    var, n_pads = re.subn(r'(\(pad "(?:[1-9]|1[0-4])" smd rect\s*\(at )(-?[\d.]+)( [^)]*\)\s*\(size )1\.31( [^)]*\))',
                          alongar_pad, var)
    assert n_pads == 14, "variante do TSDSO: pads dos terminais não encontrados"
    with open(os.path.join(LIB, "Infineon_PG-TSDSO-14-22_SaidaUnida.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(var)
    with open(os.path.join(AQUI, "fp-lib-table"), "w", encoding="utf-8") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "Agrale")(type "KiCad")(uri "${KIPRJMOD}/Agrale.pretty")(options "")(descr "Footprints do projeto"))\n)\n')
    with open(os.path.join(LIB, ESP_MOD + ".kicad_mod"), "w", encoding="utf-8") as f:
        f.write(_modulo_na_borda())
    for ref, n in FIOS_N.items():
        nome = FIOS[ref]
        with open(os.path.join(LIB, nome + ".kicad_mod"), "w", encoding="utf-8") as f:
            f.write(_microfit(n) if nome.startswith("MicroFit") else _minifit(n))
    _BIBLIOTECA_PRONTA = True


# conectores do chicote na placa: Molex Mini-Fit Jr. de ângulo reto com trava (o chicote entra na caixa por prensa-cabo
# e encaixa na placa); só o cabo da bateria (J3, 25 A, 2,5 mm²) continua soldado com furo de ancoragem
FIOS = {"J1": 12, "J2": 6, "J3": "Fios_Soldados_2x2.5mm2", "J4": 12, "J5": 3, "J6": 5,
        "J7": 3, "J8": 2, "J9": 3, "J10": 6, "J11": 4, "J12": 5, "J13": 2, "J14": 2}
FIOS_N = {k: v for k, v in FIOS.items() if not isinstance(v, str)}
# Ramais com bitolas compatíveis: Micro-Fit 3.0 (passo 3 mm, profundidade de 13,7 mm contra 22,2 do Mini-Fit).
# Mini-Fit Jr.: J1/J2/J5/J7 de potência e J4 (chicote do painel com fios de 1 mm²).
MICROFIT = { "J6", "J8", "J9", "J10", "J11", "J12", "J13", "J14"}
FIOS = {k: v if isinstance(v, str) else (f"MicroFit_{v}v" if k in MICROFIT else f"MiniFit_{v}v") for k, v in FIOS.items()}


def _microfit(n):
    """Micro-Fit 3.0 de n vias, ângulo reto com pino plástico de fixação (43045-xx00); vias que sobram sem número."""
    m = n + n % 2
    base = f"Molex_Micro-Fit_3.0_43045-{m:02d}00_2x{m // 2:02d}_P3.00mm_Horizontal"
    txt = open(os.path.join(LIB, base + ".kicad_mod"), encoding="utf-8").read()
    txt = txt.replace(f'(footprint "{base}"', f'(footprint "MicroFit_{n}v"', 1)
    for k in range(n + 1, m + 1):
        txt = txt.replace(f'(pad "{k}" ', '(pad "" ', 1)
    return txt


def _minifit(n):
    """Mini-Fit Jr. de n vias: carcaça oficial com o número par de vias logo acima; os pinos que sobram ficam sem número."""
    m = n + n % 2
    base = f"Molex_Mini-Fit_Jr_5569-{m:02d}A2_2x{m // 2:02d}_P4.20mm_Horizontal"
    txt = open(os.path.join(LIB, base + ".kicad_mod"), encoding="utf-8").read()
    txt = txt.replace(f'(footprint "{base}"', f'(footprint "MiniFit_{n}v"', 1)
    for k in range(n + 1, m + 1):
        txt = txt.replace(f'(pad "{k}" ', '(pad "" ', 1)
    return txt


def footprint_de(c):
    ref, lib, val = c["ref"], c["lib"], c["valor"]
    if ref.startswith("#"):
        return ""
    if ref in FIOS:
        return FIOS[ref]
    if lib == "Agrale:Buck_5V":
        return "Modulo_Buck_PROVISORIO"
    if lib == "Device:D_Schottky" and val.startswith("SS"):
        return "D_SMA"
    if lib.startswith(("Agrale:BTS", "Agrale:BTG")):
        return "Infineon_PG-TSDSO-14-22_SaidaUnida"
    tabela = {"Agrale:YC124": "R_Array_Convex_4x0402", "Agrale:2N7002BKS": "SOT-363_SC-70-6",
              "Device:C": "C_0603_1608Metric", "Device:LED": "LED_0603_1608Metric", "Device:C_Polarized": "CP_Elec_10x10", "Device:D": "D_SMA",
              "Device:D_Schottky": "D_SOD-323", "Device:D_Zener": "D_SOD-323", "Device:D_TVS": "D_SMB", "Device:Fuse": "Fuseholder_Blade_Mini_Keystone_3568", "Device:Polyfuse": "Fuse_1812_4532Metric",
              "Device:R_Potentiometer_Trim": "Potentiometer_Bourns_3296W_Vertical", "Switch:SW_Push": "SW_PUSH_6mm",
              "Comparator:LMV331": "SOT-23-5", "Timer:NE555D": "SOIC-8_3.9x4.9mm_P1.27mm", "Amplifier_Operational:MCP6001-OT": "SOT-23-5",
              "Interface_CAN_LIN:TJA1051T-3": "SOIC-8_3.9x4.9mm_P1.27mm", "74xx:74HC595": "SOIC-16_3.9x9.9mm_P1.27mm",
              "Power_Protection:NUP2105L": "SOT-23", "RF_Module:ESP32-S3-WROOM-1": ESP_MOD, "Regulator_Linear:AP2112K-3.3": "SOT-23-5", "Regulator_Switching:LMR16006YQ5": "SOT-23-6", "Device:L": "L_Sunlord_SWPA4020S", "Power_Protection:USBLC6-2SC6": "SOT-23-6",
              "Regulator_Linear:AMS1117-3.3": "SOT-223-3_TabPin2", "Interface_USB:CH340C": "SOIC-16_3.9x9.9mm_P1.27mm",
              "Connector:USB_C_Receptacle_USB2.0_16P": "USB_C_Receptacle_XKB_U262-16XN-4BVC11", "Transistor_BJT:MMBT3904": "SOT-23"}
    if lib == "Device:Thermistor_NTC":
        return "R_0603_1608Metric"
    if lib == "Device:FerriteBead":
        return "L_1206_3216Metric"
    if lib == "Device:C" and "µF" in val and val.split("µF")[0].strip() not in ("1",):
        return "C_1206_3216Metric"
    if lib == "Device:R":
        return "R_2010_5025Metric" if "0.5W" in val else "R_0603_1608Metric"   # 0603: ~45 % menos área que 0805
    if lib.startswith("Transistor_FET:"):
        return "SOT-23"
    return tabela[lib]


# blocos da placa em duas colunas; cada coluna tem linhas de blocos (título, largura mm, refs). As alturas saem do conteúdo.
def blocos():
    """Colunas da esquerda para a direita, cada uma com linhas de blocos (título, largura mm, refs).
    Uma ref pode vir como (ref, ângulo). Os conectores do chicote (Mini-Fit Jr.) ficam na borda, com a boca para fora."""
    chave = lambda u, extra: [u] + extra
    bornes = [
        [("CHICOTE", 16, ["J1", "J2", "J6", "J3"])],
    ]
    potencia = [
        [("PROTEÇÃO", 40, ["U22", "R80", "R81", "R82", "C66", "R89", "U23", "R83", "R84", "R85", "C67", "R79", "R86", "R87", "F7", "D9"])],
        [("PRINCIPAL", 30, chave("U3", ["R100", "C80", "R105", "R106", "R110", "R130", "R131", "C92"])),
         ("SETAS", 30, ["U4", "U7", "R101", "C81", "R107", "R111", "R104", "C84", "R115", "R116", "R117", "R118", "D8"])],
        [("FREIO", 30, chave("U5", ["R102", "C82", "R109", "R112"])),
         ("VENTOINHA", 30, chave("U6", ["R103", "C83", "R88", "R113", "R114", "U8", "R120", "R121", "R122", "R123", "D10", "C85"]))],
        [("BUZINA", 30, chave("U14", ["R190", "C190", "R191", "R192", "R193"]))],
    ]
    logica = [
        [("ESP32", 60, ["U2", "C62", "R60", "C63", "U20", "C60", "C61", "J20", "R61", "R62", "D20", "U21", "R78", "D22", "R1", "R2", "C3", "R20", "R21", "R22",
                                   "C20", "R70", "R73", "R71", "R72", "C71", "U9", "R124", "R125", "R126", "C86"])],
        [("MOSTRADOR", 60, [f"Q{20 + k}" for k in range(8)] + [f"R{30 + k}" for k in range(8)] + ["U12", "U13", "C93", "C94"])],
        [("CAN", 30, ["U11", "C150", "C151", "R150", "R151", "C152", "D11", "R180", "R181"]),
         ("ENTRADAS", 30, g.ENTRADAS + ["R200", "R201", "D12", "C200", "Q56", "R202"])],
        [("FONTE 5 V", 60, ["U1", "R66", "C65", "L1", "D21", "D1", "D3", "C1", "C2", "FB1", "C88", "C87"])],
    ]
    return [(4, bornes), (22, potencia), (88, logica)]


# 4 camadas: as duas de dentro dão espaço às trilhas (com 2 camadas a caixa traseira compacta não fechava o roteamento)
# e levam o plano de terra; custo pequeno para placas de até 100 × 100 mm
CAMADAS = 4


def plano_gnd(board, net):
    """Plano de GND na camada de baixo e na primeira interna, ocupando a placa toda (pads de furo passante ligados
    direto, sem raios térmicos)."""
    bb = board.GetBoardEdgesBoundingBox()
    m = pcbnew.FromMM(0.5)
    for camada in ((pcbnew.B_Cu, pcbnew.In1_Cu) if board.GetCopperLayerCount() >= 4 else (pcbnew.B_Cu,)):
        z = pcbnew.ZONE(board)
        z.SetLayer(camada)
        z.SetNet(net)
        z.SetMinThickness(pcbnew.FromMM(0.25))
        z.SetLocalClearance(pcbnew.FromMM(0.4))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        ol = z.Outline()
        ol.NewOutline()
        for px, py in ((bb.GetLeft() + m, bb.GetTop() + m), (bb.GetRight() - m, bb.GetTop() + m),
                       (bb.GetRight() - m, bb.GetBottom() - m), (bb.GetLeft() + m, bb.GetBottom() - m)):
            ol.Append(px, py)
        board.Add(z)


def preencher(caminho):
    """Preenche o plano de GND. Precisa da placa recarregada do arquivo e da conectividade montada
    (com a placa recém-criada em memória o preenchimento trava)."""
    b = pcbnew.LoadBoard(caminho)
    b.BuildListOfNets(); b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(caminho)
    ordenar_footprints(caminho)


def ordenar_footprints(caminho):
    """O KiCad dá um identificador aleatório a cada footprint e grava nessa ordem: a mesma placa sai com as peças em
    ordem diferente a cada execução, e o Freerouting (sensível à ordem) traça diferente e o cache de rotas não serve.
    Regrava o arquivo com os footprints em ordem de referência: mesma fonte, mesmo arquivo, mesmas trilhas."""
    import re as _re
    linhas = open(caminho, encoding="utf-8").read().split("\n")
    saida, blocos, i = [], [], 0
    while i < len(linhas):
        if linhas[i].startswith("\t(footprint "):
            j = i + 1
            while linhas[j] != "\t)":
                j += 1
            bloco = linhas[i:j + 1]
            m = _re.search(r'\(property "Reference" "([^"]*)"', "\n".join(bloco))
            ref = m.group(1) if m else ""
            chave = (_re.sub(r"\d+", "", ref), int(_re.sub(r"\D", "", ref) or 0), ref)
            if not blocos:
                saida.append(None)                 # lugar dos footprints no arquivo
            blocos.append((chave, bloco))
            i = j + 1
            continue
        saida.append(linhas[i])
        i += 1
    if not blocos:
        return
    k = saida.index(None)
    saida[k:k + 1] = [l for _, b in sorted(blocos, key=lambda x: x[0]) for l in b]
    open(caminho, "w", encoding="utf-8").write("\n".join(saida))


class Placa:
    """Uma placa do projeto: tabela de componentes, esquema (para os nomes das redes), blocos e arquivo de saída."""

    def __init__(self, nome, pasta, tabela, raiz, folha, blocos, gnd, titulo, principal, potencia, folha_nome, sch=None, radio=False):
        self.nome, self.pasta, self.tabela, self.raiz, self.folha = nome, pasta, tabela, raiz, folha
        self.blocos, self.gnd, self.titulo = blocos, gnd, titulo
        self.principal, self.potencia = principal, potencia        # redes de trilha larga (1,5 mm e 1,0 mm)
        self.prefixo = f"/{folha_nome}/"                           # redes locais da folha da placa
        self.sch = sch or os.path.join(pasta, nome + ".kicad_sch")   # esquema do projeto (nomes das redes)
        self.pcb = os.path.join(pasta, nome + ".kicad_pcb")
        self.radio = radio      # Bluetooth ligado nesta placa: área livre embaixo da antena da ESP32


TRASEIRA = Placa("agrale", AQUI, g.PCB, g.U("raiz"), g.U("folha-pcb"), blocos, ("J3", "2"), "Caixa traseira",
                 principal=["BAT+", "IGN", "FRENTE_12V"],
                 potencia=["ACC", "SETA_TE", "SETA_TD", "LUZ_FREIO", "COOLER", "+12F", "BUZINA"],
                 folha_nome="Caixa traseira (PCB)")


def gerar(P=TRASEIRA, folga=1.2, variante_compacta=True):
    preparar_biblioteca()
    for c in P.tabela:
        c["fp"] = ("Agrale:" + footprint_de(c)) if not c["ref"].startswith("#") else ""
    raiz, f_pcb = P.raiz, P.folha
    # nomes dos circuitos exatamente como o KiCad os nomeia no esquema (para "Atualizar PCB" sem conflitos)
    import re, tempfile
    tmp = os.path.join(tempfile.mkdtemp(), "n.net")
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", tmp, P.sch],
                   check=True, capture_output=True)
    nome_kicad = {}
    for m in re.finditer(r'\(net \(code "?\d+"?\) \(name "([^"]*)"\)(.*?)(?=\(net |\Z)', open(tmp).read(), re.S):
        for ref, pin in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"', m.group(2)):
            nome_kicad[(ref, pin)] = m.group(1)
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(CAMADAS)
    ds = board.GetDesignSettings()
    nets = {}
    def net_de(ref, pin, rede):
        nome = nome_kicad.get((ref, pin), rede)
        if nome not in nets:
            nets[nome] = pcbnew.NETINFO_ITEM(board, nome)
            board.Add(nets[nome])
        return nets[nome]
    por_ref = {c["ref"]: c for c in P.tabela if not c["ref"].startswith("#")}
    fps = {}
    for ref, c in por_ref.items():
        fp = pcbnew.FootprintLoad(LIB, c["fp"].split(":")[1])
        assert fp is not None, c["fp"]
        fp.SetReference(ref)
        fp.SetValue(c["valor"])
        fp.SetFPID(pcbnew.LIB_ID("Agrale", c["fp"].split(":")[1]))
        fp.SetPath(pcbnew.KIID_PATH(f"/{f_pcb}/{g.U('sym', f_pcb, ref)}"))
        for pad in fp.Pads():
            rede = c["pinos"].get(pad.GetNumber())
            if rede or (ref, pad.GetNumber()) in nome_kicad:
                pad.SetNet(net_de(ref, pad.GetNumber(), rede))
        board.Add(fp)
        fps[ref] = fp
    # ---------------- disposição compacta
    GAP = folga          # espaço entre peças (o roteamento pode pedir um pouco mais)

    def medir(ref, ang=0):
        fp = fps[ref]
        fp.SetOrientationDegrees(ang)
        bb = fp.GetBoundingBox(False)
        return (pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight()),
                pcbnew.ToMM(fp.GetPosition().x - bb.GetLeft()), pcbnew.ToMM(fp.GetPosition().y - bb.GetTop()))

    def prateleiras(rs, bw, hmax=None):
        """Empilha em prateleiras de largura bw. Devolve (itens, largura usada, altura, sobras)."""
        itens, sobras, x, y, alt, usada = [], [], 0.0, 0.0, 0.0, 0.0
        for r in rs:
            ref, ang = r if isinstance(r, tuple) else (r, 0)
            w, h, cx, cy = medir(ref, ang)
            if x > 0 and x + w > bw:
                x, y, alt = 0.0, y + alt + GAP, 0.0
            if hmax is not None and y + h > hmax:
                sobras.append(r); continue
            itens.append((ref, ang, x + cx, y + cy))
            x += w + GAP; usada = max(usada, x - GAP); alt = max(alt, h)
        return itens, usada, (y + alt if itens else 0.0), sobras

    compacto = variante_compacta and P.nome == "frente"
    TITULO = 2.2 if compacto else 3.2
    verso = set()

    def bloco(titulo, rs):
        """Ajusta a largura do bloco e distribui resistores de comando nas duas faces."""
        traseiros = []
        if compacto and titulo in ("COMANDOS", "PAINEL"):
            resistores = [r for r in rs if isinstance(r, str) and footprint_de(por_ref[r]) == "R_0603_1608Metric"]
            traseiros = resistores[::2]
        frente = [r for r in rs if r not in traseiros]
        minw = max(medir(*(r if isinstance(r, tuple) else (r, 0)))[0] for r in rs)
        melhor = None
        passo = 1.0 if compacto else 1.5
        for k in range(round(90 / passo)):
            limite = minw + passo * k
            topo, w, h, _ = prateleiras(frente, limite)
            base, wb, hb, _ = prateleiras(traseiros, limite)
            W, H = max(w, wb) + 2, max(h, hb) + TITULO + 1
            pena = 0 if max(W / H, H / W) <= 3 else 1e6
            if melhor is None or W * H + pena < melhor[0] - 1e-6:
                melhor = (W * H + pena, W, H, topo + base)
        _, W, H, itens = melhor
        verso.update(traseiros)
        W = max(W, len(titulo) * 0.9 + 2)
        return dict(titulo=titulo, w=W, h=H, itens=[(r, a, x + 1, y + TITULO) for r, a, x, y in itens])

    def bloco_conectores(titulo, rs, lado):
        """Alinha as bocas dos conectores ao perímetro, com espaço para puxar os plugues."""
        if not rs:
            return None
        horizontal = lado == "B"
        med = []
        for r in rs:
            conector = footprint_de(por_ref[r]).startswith(("MiniFit", "MicroFit"))
            ang = {"E": 90, "D": 270, "B": 180}[lado] if conector else 0
            w, h, cx, cy = medir(r, ang)
            med.append((r, ang, w, h, cx, cy))
        larg, alt = max(m[2] for m in med), max(m[3] for m in med)
        itens, cursor = [], 0.0
        for r, ang, w, h, cx, cy in med:
            if horizontal:
                itens.append((r, ang, 1 + cursor + cx, TITULO + alt - h + cy))
                cursor += w + GAP
            else:
                x = larg - w if lado == "D" else 0.0
                itens.append((r, ang, 1 + x + cx, TITULO + cursor + cy))
                cursor += h + GAP
        W = cursor - GAP if horizontal else larg
        H = alt if horizontal else cursor - GAP
        return dict(titulo=titulo, w=W + 2, h=H + TITULO + 1, itens=itens)

    def bloco_modulo(titulo, rs):
        """Módulo ESP32 com a antena encostada na borda de cima da placa e o USB-C ao lado, com a boca para fora
        (os dois a 2 mm acima do bloco = na borda da placa, que tem 2 mm de margem). Demais peças à direita e embaixo."""
        esp = next(r for r in rs if por_ref[r]["lib"].startswith("RF_Module:ESP32"))
        usb = None                                        # USB-C vertical: entra com as demais peças
        outros = [r for r in rs if r not in (esp, usb)]
        wm, hm, cxm, cym = medir(esp)
        topo_m = -2.0                                     # borda de cima do corpo do módulo = borda da placa
        cy_m = topo_m - pcbnew.ToMM(fps[esp].GetBoundingBox(False).GetTop() - fps[esp].GetPosition().y) - 0.225
        itens = [(esp, 0, 1 + cxm, cy_m)]
        fim_m = cy_m - cym + hm                           # fundo do módulo no bloco
        xr, yr = 1 + wm + GAP, 0.0
        if usb:
            wu, hu, cxu, cyu = medir(usb, 180)
            itens.append((usb, 180, xr + cxu, -2.0 + cyu))   # boca do USB-C na borda de cima
            yr = -2.0 + hu + GAP
        melhor = None
        for k in range(40):
            wr = max(12.0, (medir(usb, 180)[0] if usb else 0)) + 2.0 * k
            dentro, _, hd, sobra = prateleiras(outros, wr, hmax=max(0.0, fim_m - yr))
            fora, wf, hf, _ = prateleiras(sobra, xr - 1 + wr)
            W = xr + wr + 1
            H = max(fim_m, yr + hd) + (GAP + hf if sobra else 0) + 1
            if melhor is None or W * H < melhor[0]:
                melhor = (W * H, W, H, dentro, fora, max(fim_m, yr + hd))
        _, W, H, dentro, fora, ybase = melhor
        itens += [(r, a, xr + x, yr + y) for r, a, x, y in dentro]
        itens += [(r, a, 1 + x, ybase + GAP + y) for r, a, x, y in fora]
        return dict(titulo=titulo, w=W, h=H, itens=itens, modulo=True)

    def skyline(bls, W):
        """Encaixa os blocos (ordem dada) na largura W, sempre no ponto mais alto livre (estilo Tetris)."""
        ceu, pos = [(0.0, W, 0.0)], []
        for b in bls:
            melhor = None
            for sx, _, _ in ceu:
                if sx + b["w"] > W + 1e-6:
                    continue
                y = max(sy for x_, w_, sy in ceu if x_ < sx + b["w"] - 1e-6 and x_ + w_ > sx + 1e-6)
                if melhor is None or y < melhor[1] - 1e-6:
                    melhor = (sx, y)
            if melhor is None:
                return None
            x, y = melhor
            pos.append((b, x, y))
            topo, novo_ceu = y + b["h"] + (1.0 if compacto else 1.5), []
            for x_, w_, sy in ceu:
                a, c = x_, x_ + w_
                if c <= x + 1e-6 or a >= x + b["w"] - 1e-6:
                    novo_ceu.append((x_, w_, sy)); continue
                if a < x:
                    novo_ceu.append((a, x - a, sy))
                if c > x + b["w"]:
                    novo_ceu.append((x + b["w"], c - x - b["w"], sy))
            novo_ceu.append((x, b["w"], topo))
            ceu = sorted(novo_ceu)
        return pos, max(y + b["h"] for b, x, y in pos)

    def refs_do(titulo):
        for _, coluna in P.blocos():
            for linha in coluna:
                for t, _, rs in linha:
                    if t == titulo:
                        return rs
    esq_inicial = list(refs_do("CHICOTE"))
    dir_inicial = list(refs_do("CHICOTE D") or [])
    todos = sorted(esq_inicial + dir_inicial, key=lambda r: -medir(r, 90)[1]) if dir_inicial else esq_inicial
    # Os ramais curtos podem sair pela borda inferior sem atravessar a caixa.
    inferiores = [()]
    if dir_inicial:
        inferiores += [("J13", "J14"), ("J8", "J13", "J14"), ("J7", "J8", "J13", "J14")]
        if compacto:
            inferiores += [("J7", "J4"), ("J7", "J4", "J8"), ("J4", "J8", "J13", "J14"),
                           ("J5", "J7", "J13", "J14"), ("J5", "J7", "J8", "J13", "J14"),
                           ("J12", "J13", "J14"), ("J12", "J7", "J8", "J13", "J14"), ("J9", "J10", "J11")]
    fusiveis = [bloco("FUSÍVEIS", refs_do("FUSÍVEIS"))] if refs_do("FUSÍVEIS") else []
    resto = []
    for _, coluna in P.blocos():
        for linha in coluna:
            for t, _, rs in linha:
                if t in ("CHICOTE", "CHICOTE D", "FUSÍVEIS"):
                    continue
                tem_modulo = any(por_ref[r if not isinstance(r, tuple) else r[0]]["lib"].startswith("RF_Module:ESP32") for r in rs)
                resto.append(bloco_modulo(t, rs) if tem_modulo else bloco(t, rs))
    resto.sort(key=lambda b: (not b.get("modulo"), -b["h"]))     # o bloco do módulo vai primeiro: fica na borda de cima
    melhor = None
    ordem = [b for b in resto if b.get("modulo")] + fusiveis + [b for b in resto if not b.get("modulo")]
    for refs_baixo in inferiores:
        esq, dir_, alturas = [], [], [0.0, 0.0]
        for r in todos:
            if r in refs_baixo:
                continue
            lado = int(bool(dir_inicial) and alturas[1] < alturas[0])
            (esq, dir_)[lado].append(r)
            alturas[lado] += medir(r, 90)[1] + GAP
        chicote = bloco_conectores("CHICOTE", esq, "E")
        chicote_d = bloco_conectores("CHICOTE", dir_, "D")
        baixo = bloco_conectores("CHICOTE", refs_baixo, "B")
        largura_min = max(b["w"] for b in ordem)
        passo = 1 if compacto else 2
        for k in range(160 // passo):
            W = largura_min + passo * k
            r = skyline(ordem, W)
            if not r:
                continue
            pos, H = r
            Wt = chicote["w"] + 2 + W + (2 + chicote_d["w"] if chicote_d else 0)
            Ht = max(H, chicote["h"], chicote_d["h"] if chicote_d else 0)
            if baixo and baixo["w"] > Wt:
                continue
            L = Ht + (GAP + baixo["h"] if baixo else 0)
            excesso = max(0, max(Wt, L) - LADO_MAX)
            pena = 1e6 if max(Wt / L, L / Wt) > 2 else 0
            pena += (1e5 + 1000 * excesso) if excesso else 0
            custo = Wt * L + pena
            if melhor is None or custo < melhor[0]:
                melhor = (custo, chicote, chicote_d, baixo, pos, Ht, W, Wt)
    _, chicote, chicote_d, baixo, pos, Ht, Wr, Wt = melhor
    colocados, contorno = set(), []
    lista = [(chicote, 0.0, 0.0)] + [(b, chicote["w"] + 2 + x, y) for b, x, y in pos]
    if chicote_d:
        lista.append((chicote_d, chicote["w"] + 2 + Wr + 2, 0.0))
    if baixo:
        lista.append((baixo, (Wt - baixo["w"]) / 2, Ht + GAP))
    for b, bx, by in lista:
        for ref, ang, ix, iy in b["itens"]:
            fp = fps[ref]
            if ref in verso:
                fp.Flip(fp.GetPosition(), False)
            fp.SetOrientationDegrees(ang)
            fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(bx + ix), pcbnew.FromMM(by + iy)))
            if compacto and footprint_de(por_ref[ref]) in {"R_0603_1608Metric", "C_0603_1608Metric"}:
                # Com os passivos juntos, mantenha as referências no desenho de montagem.
                fp.Reference().SetLayer(pcbnew.B_Fab if ref in verso else pcbnew.F_Fab)
            colocados.add(ref)
        contorno.append((b["titulo"], bx, by, b["w"], b["h"]))
    faltam = set(fps) - colocados
    assert not faltam, f"componentes sem bloco na placa: {sorted(faltam)}"
    # molduras e títulos dos blocos (serigrafia)
    for titulo, bx, by, bw, bh in contorno:
        r = pcbnew.PCB_SHAPE(board)
        r.SetShape(pcbnew.SHAPE_T_RECT)
        r.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(bx), pcbnew.FromMM(by)))
        r.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(bx + bw), pcbnew.FromMM(by + bh)))
        r.SetLayer(pcbnew.F_SilkS)
        r.SetWidth(pcbnew.FromMM(0.15))
        board.Add(r)
        t = pcbnew.PCB_TEXT(board)
        t.SetText(titulo)
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.0), pcbnew.FromMM(1.0)))
        t.SetTextThickness(pcbnew.FromMM(0.15))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        t.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(bx + 1), pcbnew.FromMM(by + TITULO / 2)))
        board.Add(t)
    # contorno da placa e furos de fixação (M3, sem cobre: a placa fica isolada da caixa)
    xs = [b[1] for b in contorno] + [b[1] + b[3] for b in contorno]
    ys = [b[2] for b in contorno] + [b[2] + b[4] for b in contorno]
    margem_lateral = 1.5 if compacto else 2.0
    margem_inferior = 1.3 if compacto else 2.0
    x0, x1 = min(xs) - margem_lateral, max(xs) + margem_lateral
    y0, y1 = min(ys) - 2, max(ys) + margem_inferior
    caixas = []
    for fp in fps.values():
        bb = fp.GetBoundingBox(False)
        caixas.append((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())))
    R = 4.0   # raio livre em volta do furo (cabeça do parafuso / espaçador)

    def livre(cx, cy):
        return all(cx + R < a or cx - R > c or cy + R < b or cy - R > d for a, b, c, d in caixas)
    furos = []

    def colocar(cx, cy, dx, dy):
        """Procura lugar livre deslizando ao longo da borda (dx, dy); devolve o centro ou None."""
        for k in range(0, 40):
            px, py = cx + dx * k, cy + dy * k
            if x0 + R <= px <= x1 - R and y0 + R <= py <= y1 - R and livre(px, py) and \
                    all(abs(px - fx) + abs(py - fy) > 12 for fx, fy in furos):
                return px, py
        return None
    m = R + 0.3
    pedidos = [((x0 + m, y0 + m), (1, 0), (0, 1)), ((x1 - m, y0 + m), (-1, 0), (0, 1)),
               ((x0 + m, y1 - m), (1, 0), (0, -1)), ((x1 - m, y1 - m), (-1, 0), (0, -1))]
    if x1 - x0 > 100:
        meio = (x0 + x1) / 2
        pedidos += [((meio, y0 + m), (1, 0), (-1, 0)), ((meio, y1 - m), (1, 0), (-1, 0))]
    cresceu = {"cima": False, "baixo": False}
    for (cx, cy), d1, d2 in pedidos:
        p = colocar(cx, cy, *d1) or colocar(cx, cy, *d2)
        if p is None:             # sem lugar na borda: procura o espaço livre mais próximo dentro da placa
            livres = [(abs(px - cx) + abs(py - cy), px, py)
                      for px in [x0 + R + 1.0 * k for k in range(int(x1 - x0 - 2 * R))]
                      for py in [y0 + R + 1.0 * k for k in range(int(y1 - y0 - 2 * R))]
                      if livre(px, py) and all(abs(px - fx) + abs(py - fy) > 25 for fx, fy in furos)]
            if livres:
                _, px, py = min(livres)
                p = (px, py)
        if p is None:             # sem lugar nenhum: o furo vai para uma faixa nova na borda (cada lado cresce uma vez só)
            lado = "cima" if cy < (y0 + y1) / 2 else "baixo"
            if lado == "cima" and any(b.get("modulo") for b in resto):
                lado = "baixo"    # a borda de cima é da antena e do USB-C: a placa não cresce para cima
                q = colocar(cx, y1 - m, 1, 0) or colocar(cx, y1 - m, -1, 0)
                if q:             # cabe na borda de baixo sem crescer
                    furos.append(q)
                    continue
            if not cresceu[lado]:
                if lado == "cima":
                    y0 -= 2 * R
                else:
                    y1 += 2 * R
                cresceu[lado] = True
            p = (cx, y0 + m if lado == "cima" else y1 - m)
            if any(abs(p[0] - fx) + abs(p[1] - fy) < 12 for fx, fy in furos):
                continue          # já há um furo ali (veio de outro pedido): não repete
        furos.append(p)
    # furos extras junto das peças pesadas (placa ESP32 e módulo buck sobre pinos, porta-fusíveis): a placa fica presa
    # perto de onde a massa está e vibra menos ali. Só onde houver lugar livre; a placa não cresce por causa deles.
    def caixa_de(fps_):
        bbs = [fp.GetBoundingBox(False) for fp in fps_]
        return (min(pcbnew.ToMM(b.GetLeft()) for b in bbs), min(pcbnew.ToMM(b.GetTop()) for b in bbs),
                max(pcbnew.ToMM(b.GetRight()) for b in bbs), max(pcbnew.ToMM(b.GetBottom()) for b in bbs))
    nomes = {r: str(fp.GetFPID().GetLibItemName()) for r, fp in fps.items()}
    grupos = [[fps[r]] for r in fps if nomes[r] == "Modulo_Buck_PROVISORIO"]   # o módulo ESP32 é SMD baixo e leve
    # (os porta-fusíveis ficam na borda, junto dos furos de canto: não ganham furo extra)
    extras = 0
    for grupo in grupos:
        a, b, c, d = caixa_de(grupo)
        cx, cy, k = (a + c) / 2, (b + d) / 2, R + 0.4
        cands = [(a - k, cy), (cx, b - k), (cx, d + k), (a - k, b - k), (a - k, d + k), (a + (c - a) / 4, b - k), (a + (c - a) / 4, d + k)]
        cands += [(c + k, cy), (c + k, b - k), (c + k, d + k)]
        for px, py in cands:
            if x0 + R <= px <= x1 - R and y0 + R <= py <= y1 - R and livre(px, py) and \
                    all(abs(px - fx) + abs(py - fy) > 10 for fx, fy in furos):
                furos.append((px, py)); extras += 1
                break
    P.furos_extras = extras
    for i, (fx, fy) in enumerate(furos, 1):
        fp = pcbnew.FootprintLoad(LIB, "MountingHole_3.2mm_M3")
        fp.SetReference(f"H{i}"); fp.SetValue("Fixação M3")
        fp.SetFPID(pcbnew.LIB_ID("Agrale", "MountingHole_3.2mm_M3"))
        fp.SetBoardOnly(True); fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True)
        fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(fx), pcbnew.FromMM(fy)))
        fp.Reference().SetVisible(False)
        board.Add(fp)
    r = pcbnew.PCB_SHAPE(board)
    r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x0), pcbnew.FromMM(y0)))
    r.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
    r.SetLayer(pcbnew.Edge_Cuts)
    r.SetWidth(pcbnew.FromMM(0.1))
    board.Add(r)
    plano_gnd(board, net_de(*P.gnd, "GND"))
    caminho = P.pcb
    board.Save(caminho)
    preencher(caminho)
    import json as _json
    os.makedirs(os.path.join(P.pasta, "renders"), exist_ok=True)     # lido pelas páginas de visualização
    _json.dump({"placa": P.titulo, "largura_mm": round(x1 - x0, 1), "altura_mm": round(y1 - y0, 1), "componentes": len(fps)},
               open(os.path.join(P.pasta, "renders", "medidas.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"Placa ({P.titulo}): {len(fps)} componentes, {x1 - x0:.0f} × {y1 - y0:.0f} mm (sem trilhas); {len(furos)} furos de fixação ({P.furos_extras} junto das peças pesadas)")


if __name__ == "__main__":
    gerar()
