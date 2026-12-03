"""Gera as duas placas de cada caixa (andar de baixo e andar de cima, ex.: agrale-baixo.kicad_pcb e agrale-cima.kicad_pcb)
a partir da tabela da caixa (gerar_kicad.py / gerar_frente.py): footprints, ligações e disposição por blocos, com os
conectores na borda, a interligação entre os andares e os furos de fixação nos mesmos lugares nas duas placas.

As trilhas são feitas depois, por rotear_pcb.py.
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
    "R_Array_Convex_4x0603": "Resistor_SMD", "SOT-363_SC-70-6": "Package_TO_SOT_SMD",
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
    if c.get("andar"):
        return footprint_interligacao(c)
    if ref in FIOS:
        return FIOS[ref]
    if lib == "Agrale:Buck_5V":
        return "Modulo_Buck_PROVISORIO"
    if lib == "Device:D_Schottky" and val.startswith("SS"):
        return "D_SMA"
    if lib.startswith(("Agrale:BTS", "Agrale:BTG")):
        return "Infineon_PG-TSDSO-14-22_SaidaUnida"
    tabela = {"Agrale:YC164": "R_Array_Convex_4x0603", "Agrale:2N7002BKS": "SOT-363_SC-70-6",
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



# ------------------------------------------------------------------ dois andares
# Cada caixa tem duas placas do mesmo tamanho, empilhadas:
#   andar de baixo: conectores do chicote na borda, chaves de potência, proteção e fonte, com as peças NA FACE DE BAIXO
#                   (a placa de cima nunca atrapalha os plugues; as peças altas ficam viradas para o fundo da caixa)
#   andar de cima:  ESP32 (antena na borda), USB-C vertical, rede CAN, entradas e painel, com as peças na face de cima
# Entre os dois: só a interligação (barra de pinos 2,54 mm na face de cima do andar de baixo e soquete fêmea na face
# de baixo do andar de cima) e quatro espaçadores M3 de 11 mm nos furos de fixação, que são os mesmos nas duas placas.
LADO_MAX = 100.0        # lado máximo de cada placa (mm), com a margem da borda
ANDAR_DE_CIMA = {"ESP32", "CAN", "ENTRADAS", "COMANDOS", "MOSTRADOR", "PAINEL"}
ESPACO_ANDARES = 11.0   # barra de pinos (plástico 2,5 mm) + soquete fêmea (8,5 mm)
FOLGA_PLUGUE = 0.0      # os plugues entram pela borda do andar de baixo: nada do andar de cima passa da borda


def refs_de_cima(blocos_fn, tabela):
    """Peças do andar de cima: os blocos de ANDAR_DE_CIMA e os conectores do chicote cujos circuitos ficam mais em cima."""
    cima = {r if isinstance(r, str) else r[0] for _, col in blocos_fn() for linha in col for t, _, rs in linha
            if t in ANDAR_DE_CIMA for r in rs}
    conectores = [r for _, col in blocos_fn() for linha in col for t, _, rs in linha if t in ("CHICOTE", "CHICOTE D") for r in rs]
    por_rede = {}
    for c in tabela:
        if c["ref"].startswith("#") or c.get("andar") or c["ref"] in conectores:
            continue
        for rede in set(c["pinos"].values()):
            if rede and rede != "GND":
                por_rede.setdefault(rede, []).append(c["ref"] in cima)
    por_ref = {c["ref"]: c for c in tabela}
    # redes de carga (saídas e alimentação das chaves de potência): o conector que leva alguma fica embaixo, para a
    # corrente não passar pela interligação (ACC/ACC_F só alimentam chaves de comando: podem subir)
    pesadas = {r for c in tabela if c["lib"].startswith(("Agrale:BTS", "Agrale:BTG"))
               for p, r in c["pinos"].items() if p.isdigit() and int(p) >= 8 and r and not r.startswith("ACC")}
    for j in conectores:
        if pesadas & set(por_ref[j]["pinos"].values()):
            continue
        votos = sum(1 if v else -1 for rede in set(por_ref[j]["pinos"].values()) if rede in por_rede for v in por_rede[rede])
        if votos > 0:
            cima.add(j)
    return cima


def interligar(tabela, blocos_fn, refs=("J90", "J91")):
    """Acrescenta à tabela a interligação entre os andares: as redes que têm peças nos dois andares. Terra nas duas
    pontas e no meio, alimentações em dois pinos; as demais pela ordem dos blocos do andar de baixo."""
    if any(c["ref"] == refs[0] for c in tabela):
        return
    cima = refs_de_cima(blocos_fn, tabela)
    ordem = {}
    for _, col in blocos_fn():
        for linha in col:
            for _, _, rs in linha:
                for r in rs:
                    ordem.setdefault(r if isinstance(r, str) else r[0], len(ordem))
    redes, pos = [set(), set()], {}
    for c in tabela:
        if c["ref"].startswith("#"):
            continue
        for r in c["pinos"].values():
            if r:
                redes[c["ref"] in cima].add(r)
                if c["ref"] not in cima:
                    pos[r] = min(pos.get(r, 1e9), ordem.get(c["ref"], 1e9))
    cruzam = redes[0] & redes[1]
    alim = sorted(r for r in cruzam if r.startswith("+"))
    sinais = sorted((r for r in cruzam if r != "GND" and r not in alim), key=lambda r: (pos.get(r, 1e9), r))
    n = len(sinais) + 2 * len(alim) + 6
    n += n % 2
    colunas = n // 2
    pinos = {}
    # coluna k (1..colunas) tem os pinos 2k-1 e 2k; terra nas duas pontas e no meio, alimentações perto do meio
    meio = (colunas + 1) // 2
    for k in (1, meio, colunas):
        pinos[2 * k - 1] = pinos[2 * k] = "GND"
    livres = [k for k in range(1, colunas + 1) if 2 * k not in pinos]
    livres.sort(key=lambda k: abs(k - meio))
    for r in alim:
        k = livres.pop(0)
        pinos[2 * k - 1] = pinos[2 * k] = r
    resto = [p for p in range(1, n + 1) if p not in pinos]
    for p, r in zip(resto, sinais):
        pinos[p] = r
    for p in resto[len(sinais):]:
        pinos[p] = "GND"
    simbolo = f"Connector_Generic:Conn_02x{colunas:02d}_Odd_Even"
    mapa = {str(p): r for p, r in sorted(pinos.items())}
    tabela.append(dict(ref=refs[0], lib=simbolo, valor=f"Barra de pinos 2×{colunas} 2,54 mm (interligação, andar de baixo)",
                       x=0, y=0, pinos=dict(mapa), fp="", placa=True, andar="baixo"))
    tabela.append(dict(ref=refs[1], lib=simbolo, valor=f"Soquete fêmea 2×{colunas} 2,54 mm 8,5 mm (interligação, andar de cima)",
                       x=0, y=0, pinos=dict(mapa), fp="", placa=True, andar="cima"))
    OFICIAIS[f"PinHeader_2x{colunas:02d}_P2.54mm_Vertical"] = "Connector_PinHeader_2.54mm"
    OFICIAIS[f"PinSocket_2x{colunas:02d}_P2.54mm_Vertical"] = "Connector_PinSocket_2.54mm"


def footprint_interligacao(c):
    colunas = int(c["lib"].split("_02x")[1][:2])
    return f"{'PinHeader' if c['andar'] == 'baixo' else 'PinSocket'}_2x{colunas:02d}_P2.54mm_Vertical"


class Placa:
    """Uma caixa do projeto: tabela de componentes, esquema (para os nomes das redes), blocos e arquivos de saída.
    A caixa tem dois andares (andares()), cada um com a sua placa."""

    def __init__(self, nome, pasta, tabela, raiz, folha, blocos, gnd, titulo, principal, potencia, folha_nome, sch=None,
                 radio=False, folha_arq=None):
        self.nome, self.pasta, self.tabela, self.raiz, self.folha = nome, pasta, tabela, raiz, folha
        self.blocos, self.gnd, self.titulo = blocos, gnd, titulo
        self.principal, self.potencia = principal, potencia        # redes de trilha larga (1,5 mm e 1,0 mm)
        self.prefixo = f"/{folha_nome}/"                           # redes locais da folha da placa
        self.sch = sch or os.path.join(pasta, nome + ".kicad_sch")   # esquema do projeto (nomes das redes)
        self.folha_arq = folha_arq                                 # arquivo da folha desta caixa no projeto
        self.radio = radio      # Bluetooth ligado nesta caixa: área livre embaixo da antena da ESP32

    def andares(self):
        return Andar(self, "baixo"), Andar(self, "cima")


class Andar:
    """Uma das duas placas de uma caixa (mesmas redes e regras da caixa, só as peças daquele andar)."""

    def __init__(self, caixa, qual):
        self.caixa, self.qual = caixa, qual
        cima = refs_de_cima(caixa.blocos, caixa.tabela)
        self.refs = {c["ref"] for c in caixa.tabela if not c["ref"].startswith("#")
                     and (c.get("andar") == qual if c.get("andar") else (c["ref"] in cima) == (qual == "cima"))}
        self.tabela = [c for c in caixa.tabela if c["ref"] in self.refs]
        self.nome = f"{caixa.nome}-{qual}"
        self.titulo = f"{caixa.titulo}, andar de {qual}"
        self.pasta, self.sch, self.prefixo = caixa.pasta, caixa.sch, caixa.prefixo
        self.principal, self.potencia = caixa.principal, caixa.potencia
        self.pcb = os.path.join(caixa.pasta, self.nome + ".kicad_pcb")
        self.saida = os.path.join(caixa.pasta, "fabricacao", qual)


TRASEIRA = Placa("agrale", AQUI, g.PCB, g.U("raiz"), g.U("folha-pcb"), blocos, ("J3", "2"), "Caixa traseira",
                 principal=["BAT+", "IGN", "FRENTE_12V"],
                 potencia=["ACC", "SETA_TE", "SETA_TD", "LUZ_FREIO", "COOLER", "+12F", "BUZINA"],
                 folha_nome="Caixa traseira (PCB)", folha_arq="caixa-traseira.kicad_sch")
interligar(g.PCB, blocos)


def _flip(item, eixo_x):
    item.Flip(pcbnew.VECTOR2I(pcbnew.FromMM(eixo_x), 0), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)


def gerar(P=TRASEIRA, folga=1.2):
    """Disposição das duas placas da caixa (sem trilhas): grava <caixa>-baixo.kicad_pcb e <caixa>-cima.kicad_pcb."""
    preparar_biblioteca()
    for c in P.tabela:
        if c["ref"].startswith("#"):
            c["fp"] = ""
        else:
            c["fp"] = "Agrale:" + (footprint_interligacao(c) if c.get("andar") else footprint_de(c))
    f_pcb = P.folha
    # nomes dos circuitos exatamente como o KiCad os nomeia no esquema (para "Atualizar PCB" sem conflitos)
    import tempfile
    tmp = os.path.join(tempfile.mkdtemp(), "n.net")
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", tmp, P.sch], check=True, capture_output=True)
    nome_kicad = {}
    for m in re.finditer(r'\(net \(code "?\d+"?\) \(name "([^"]*)"\)(.*?)(?=\(net |\Z)', open(tmp).read(), re.S):
        for ref, pin in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"', m.group(2)):
            nome_kicad[(ref, pin)] = m.group(1)
    baixo, cima = P.andares()
    por_ref = {c["ref"]: c for c in P.tabela if not c["ref"].startswith("#")}

    def montar(A):
        board = pcbnew.BOARD()
        board.SetCopperLayerCount(CAMADAS)
        nets, fps = {}, {}
        for c in A.tabela:
            ref = c["ref"]
            nome = c["fp"].split(":")[1]
            fp = pcbnew.FootprintLoad(LIB, nome)
            assert fp is not None, c["fp"]
            fp.SetReference(ref)
            fp.SetValue(c["valor"])
            fp.SetFPID(pcbnew.LIB_ID("Agrale", nome))
            fp.SetPath(pcbnew.KIID_PATH(f"/{f_pcb}/{g.U('sym', f_pcb, ref)}"))
            for pad in fp.Pads():
                rede = c["pinos"].get(pad.GetNumber())
                if rede or (ref, pad.GetNumber()) in nome_kicad:
                    n = nome_kicad.get((ref, pad.GetNumber()), rede)
                    if n not in nets:
                        nets[n] = pcbnew.NETINFO_ITEM(board, n)
                        board.Add(nets[n])
                    pad.SetNet(nets[n])
            board.Add(fp)
            fps[ref] = fp
        return board, fps
    Bb, fb = montar(baixo)
    Bc, fc = montar(cima)
    fps = {**fb, **fc}
    J90 = next(r for r in fb if por_ref[r].get("andar"))
    J91 = next(r for r in fc if por_ref[r].get("andar"))
    GAP = folga          # espaço entre peças (o roteamento pode pedir um pouco mais)
    TITULO = 3.2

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
                sobras.append(r)
                continue
            itens.append((ref, ang, x + cx, y + cy))
            x += w + GAP
            usada = max(usada, x - GAP)
            alt = max(alt, h)
        return itens, usada, (y + alt if itens else 0.0), sobras

    def bloco(titulo, rs):
        """Escolhe a largura que dá a menor área (proporção até 3:1)."""
        minw = max(medir(*(r if isinstance(r, tuple) else (r, 0)))[0] for r in rs)
        melhor = None
        for k in range(60):
            itens, w, h, _ = prateleiras(rs, minw + 1.5 * k)
            W, H = w + 2, h + TITULO + 1
            pena = 0 if max(W / H, H / W) <= 3 else 1e6
            if melhor is None or W * H + pena < melhor[0] - 1e-6:
                melhor = (W * H + pena, W, H, itens)
        _, W, H, itens = melhor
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
        """Módulo ESP32 com a antena encostada na borda de cima da placa; demais peças à direita e embaixo."""
        esp = next(r for r in rs if por_ref[r]["lib"].startswith("RF_Module:ESP32"))
        outros = [r for r in rs if r != esp]
        wm, hm, cxm, cym = medir(esp)
        topo_m = -2.0                                     # borda de cima do corpo do módulo = borda da placa
        cy_m = topo_m - pcbnew.ToMM(fps[esp].GetBoundingBox(False).GetTop() - fps[esp].GetPosition().y) - 0.225
        itens = [(esp, 0, 1 + cxm, cy_m)]
        fim_m = cy_m - cym + hm                           # fundo do módulo no bloco
        xr, yr = 1 + wm + GAP, 0.0
        melhor = None
        for k in range(40):
            wr = 12.0 + 2.0 * k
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

    def skyline(bls, W, ceu=None):
        """Encaixa os blocos (ordem dada) na largura W, sempre no ponto mais alto livre (estilo Tetris).
        ceu: perfil inicial [(x, largura, y livre)] (áreas já ocupadas junto da borda de cima)."""
        ceu, pos = sorted(ceu or [(0.0, W, 0.0)]), []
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
            if b.get("modulo") and y > 1e-6:
                return None                    # a antena tem de ficar na borda de cima
            pos.append((b, x, y))
            topo, novo_ceu = y + b["h"] + 1.5, []
            for x_, w_, sy in ceu:
                a, c = x_, x_ + w_
                if c <= x + 1e-6 or a >= x + b["w"] - 1e-6:
                    novo_ceu.append((x_, w_, sy))
                    continue
                if a < x:
                    novo_ceu.append((a, x - a, sy))
                if c > x + b["w"]:
                    novo_ceu.append((x + b["w"], c - x - b["w"], sy))
            novo_ceu.append((x, b["w"], topo))
            ceu = sorted(novo_ceu)
        return pos, max([y + b["h"] for b, x, y in pos] + [0.0])

    def refs_do(titulo):
        for _, coluna in P.blocos():
            for linha in coluna:
                for t, _, rs in linha:
                    if t == titulo:
                        return rs
    import itertools
    conectores = list(refs_do("CHICOTE")) + list(refs_do("CHICOTE D") or [])
    # cada conector fica no andar do seu circuito: os de baixo pendem da face de baixo, os de cima saem da face de cima,
    # então a mesma borda recebe conectores dos dois andares sem um atrapalhar o outro (~14 mm entre eles)
    con = {"baixo": sorted((r for r in conectores if r in fb), key=lambda r: -medir(r, 90)[1]),
           "cima": sorted((r for r in conectores if r in fc), key=lambda r: -medir(r, 90)[1])}
    blocos_and = {"baixo": [], "cima": []}
    for _, coluna in P.blocos():
        for linha in coluna:
            for t, _, rs in linha:
                if t in ("CHICOTE", "CHICOTE D"):
                    continue
                tem_modulo = any(por_ref[r if not isinstance(r, tuple) else r[0]]["lib"].startswith("RF_Module:ESP32") for r in rs)
                b = bloco_modulo(t, rs) if tem_modulo else bloco(t, rs)
                blocos_and["cima" if t in ANDAR_DE_CIMA else "baixo"].append(b)
    blocos_and["baixo"].sort(key=lambda b: -b["h"])
    blocos_and["cima"].sort(key=lambda b: (not b.get("modulo"), -b["h"]))     # o módulo primeiro: fica na borda de cima
    # interligação deitada (pinos ao longo da largura) na borda de cima, logo depois do módulo no andar de cima; no andar
    # de baixo (montado visto por baixo e depois espelhado) a mesma área fica livre
    wi, hi, cxi, cyi = medir(J90, 90)
    wo, ho = wi + 2, hi + 2 + GAP                      # área ocupada pela interligação

    def distribuicoes(rs):
        """Divisões dos conectores entre as bordas esquerda, direita e de baixo (até 3 embaixo)."""
        vistas = set()
        for k in range(min(3, len(rs)) + 1):
            for baixo_rs in itertools.combinations(rs, k):
                for dois_lados in (False, True):
                    esq, dir_, alt = [], [], [0.0, 0.0]
                    for r in rs:
                        if r in baixo_rs:
                            continue
                        lado = int(dois_lados and alt[1] < alt[0])
                        (esq, dir_)[lado].append(r)
                        alt[lado] += medir(r, 90)[1] + GAP
                    chave = (tuple(esq), tuple(dir_), baixo_rs)
                    if chave in vistas:
                        continue
                    vistas.add(chave)
                    yield (bloco_conectores("CHICOTE", esq, "E"), bloco_conectores("CHICOTE", dir_, "D"),
                           bloco_conectores("CHICOTE", list(baixo_rs), "B"))
    opcoes = {f: list(distribuicoes(con[f])) for f in con}

    def andar(f, Wt, hx=None):
        """Menor altura do andar f na largura Wt: [(altura, disposição)] ordenado. No andar de cima a interligação vai
        logo depois do bloco do módulo (hx sai daí); no de baixo, hx (posição vista por cima) já vem dada."""
        res = []
        for e, d, bb in opcoes[f]:
            x_int = e["w"] + 2 if e else 0.0
            W = Wt - x_int - (d["w"] + 2 if d else 0.0)
            if W <= 0 or (bb and bb["w"] > Wt):
                continue
            if f == "cima":
                h0 = blocos_and["cima"][0]["w"] + 1.5
                hx_f = x_int + h0
            else:
                hx_f = hx
                h0 = Wt - hx - wo - x_int                  # visto por baixo
            if h0 < 0 or h0 + wo > W:
                continue
            ceu = [(0.0, h0, 0.0), (h0, wo, ho), (h0 + wo, W - h0 - wo, 0.0)]
            r = skyline(blocos_and[f], W, [c for c in ceu if c[1] > 1e-6])
            if not r:
                continue
            pos, H = r
            Hc = max(H, ho, e["h"] if e else 0.0, d["h"] if d else 0.0)
            L = Hc + (GAP + bb["h"] if bb else 0.0)
            res.append((L, dict(e=e, d=d, b=bb, pos=pos, x_int=x_int, W=W, Hc=Hc, hx=hx_f)))
        res.sort(key=lambda x: x[0])
        return res
    melhor = None
    for k in range(60):
        Wt = 30 + 1.5 * k
        vistos = set()
        for Lc, dc in andar("cima", Wt):
            if dc["hx"] in vistos or len(vistos) >= 6:
                continue
            vistos.add(dc["hx"])
            rb = andar("baixo", Wt, dc["hx"])
            if not rb:
                continue
            Lb, db = rb[0]
            Ltot = max(Lb, Lc)
            pena = 1e6 if max(Wt / Ltot, Ltot / Wt) > 1.6 else 0
            pena += 1e7 if max(Wt, Ltot) + 4 > LADO_MAX else 0       # a caixa na moto não comporta mais que isso
            custo = Wt * Ltot + pena
            if melhor is None or custo < melhor[0]:
                melhor = (custo, Wt, Ltot, db, dc)
    assert melhor, "nenhuma disposição dos dois andares coube"
    _, Wt, Ltot, disp_b, disp_c = melhor
    print(f"  ({P.titulo}: {Wt:.0f} mm de largura; altura usada embaixo "
          f"{disp_b['Hc'] + (GAP + disp_b['b']['h'] if disp_b['b'] else 0):.0f}, em cima "
          f"{disp_c['Hc'] + (GAP + disp_c['b']['h'] if disp_c['b'] else 0):.0f} mm; conectores embaixo {con['baixo']}, em cima {con['cima']})")
    # ---------------- aplica: andar de baixo é montado visto por baixo e depois espelhado para a face de baixo
    contorno = {"baixo": [], "cima": []}
    colocados = set()
    for f, dsp in (("baixo", disp_b), ("cima", disp_c)):
        lista = [(b, dsp["x_int"] + x, y) for b, x, y in dsp["pos"]]
        if dsp["e"]:
            lista.append((dsp["e"], 0.0, 0.0))
        if dsp["d"]:
            lista.append((dsp["d"], Wt - dsp["d"]["w"], 0.0))
        if dsp["b"]:
            lista.append((dsp["b"], (Wt - dsp["b"]["w"]) / 2, Ltot - dsp["b"]["h"]))
        for b, bx, by in lista:
            for ref, ang, ix, iy in b["itens"]:
                fps[ref].SetOrientationDegrees(ang)
                fps[ref].SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(bx + ix), pcbnew.FromMM(by + iy)))
                colocados.add(ref)
            contorno[f].append((b["titulo"], bx, by, b["w"], b["h"]))
    contorno_b, contorno_c = contorno["baixo"], contorno["cima"]
    colocados |= {J90, J91}
    faltam = set(fps) - colocados
    assert not faltam, f"componentes sem bloco na placa: {sorted(faltam)}"

    def molduras(board, contorno):
        itens = []
        for titulo, bx, by, bw, bh in contorno:
            r = pcbnew.PCB_SHAPE(board)
            r.SetShape(pcbnew.SHAPE_T_RECT)
            r.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(bx), pcbnew.FromMM(by)))
            r.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(bx + bw), pcbnew.FromMM(by + bh)))
            r.SetLayer(pcbnew.F_SilkS)
            r.SetWidth(pcbnew.FromMM(0.15))
            t = pcbnew.PCB_TEXT(board)
            t.SetText(titulo)
            t.SetLayer(pcbnew.F_SilkS)
            t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.0), pcbnew.FromMM(1.0)))
            t.SetTextThickness(pcbnew.FromMM(0.15))
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
            t.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(bx + 1), pcbnew.FromMM(by + 1.6)))
            for it in (r, t):
                board.Add(it)
                itens.append(it)
        return itens
    eixo = Wt / 2
    for it in molduras(Bb, contorno_b):
        _flip(it, eixo)
    molduras(Bc, contorno_c)
    for ref, fp in fb.items():
        if ref == J90:       # a barra de pinos fica na face de cima, na área reservada (vista por cima)
            fp.SetOrientationDegrees(90)
            fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(disp_c["hx"] + 1 + cxi), pcbnew.FromMM(1 + cyi)))
        else:
            _flip(fp, eixo)
    # soquete do andar de cima: face de baixo, cada pino exatamente sobre o pino da barra
    alvo = {p.GetNumber(): p.GetPosition() for p in fps[J90].Pads()}
    sq = fps[J91]
    sq.Flip(sq.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    melhor_sq = None
    for ang in (0, 90, 180, 270):
        sq.SetOrientationDegrees(ang)
        sq.SetPosition(pcbnew.VECTOR2I(0, 0))
        p1 = next(p for p in sq.Pads() if p.GetNumber() == "1").GetPosition()
        sq.SetPosition(alvo["1"] - p1)
        erro = sum((p.GetPosition() - alvo[p.GetNumber()]).EuclideanNorm() for p in sq.Pads())
        if melhor_sq is None or erro < melhor_sq[0]:
            melhor_sq = (erro, ang)
    sq.SetOrientationDegrees(melhor_sq[1])
    sq.SetPosition(pcbnew.VECTOR2I(0, 0))
    p1 = next(p for p in sq.Pads() if p.GetNumber() == "1").GetPosition()
    sq.SetPosition(alvo["1"] - p1)
    assert all((p.GetPosition() - alvo[p.GetNumber()]).EuclideanNorm() < 1000 for p in sq.Pads()), \
        "soquete da interligação não alinhou com a barra de pinos"
    # ---------------- contorno (igual nos dois andares) e furos de fixação (os mesmos nos dois: espaçadores)
    x0, x1, y0, y1 = -2.0, Wt + 2.0, -2.0, Ltot + 2.0
    caixas = []
    for fp in fps.values():
        bb = fp.GetBoundingBox(False)
        caixas.append((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())))
    R = 4.0   # raio livre em volta do furo (espaçador sextavado M3)

    def livre(cx, cy):
        return all(cx + R < a_ or cx - R > c_ or cy + R < b_ or cy - R > d_ for a_, b_, c_, d_ in caixas)
    furos = []

    def colocar(cx, cy, dx, dy):
        for k in range(0, 40):
            px, py = cx + dx * k, cy + dy * k
            if x0 + R <= px <= x1 - R and y0 + R <= py <= y1 - R and livre(px, py) and \
                    all(abs(px - fx) + abs(py - fy) > 12 for fx, fy in furos):
                return px, py
        return None
    m = R + 0.3
    pedidos = [((x0 + m, y0 + m), (1, 0), (0, 1)), ((x1 - m, y0 + m), (-1, 0), (0, 1)),
               ((x0 + m, y1 - m), (1, 0), (0, -1)), ((x1 - m, y1 - m), (-1, 0), (0, -1))]
    cresceu = False
    for (cx, cy), d1, d2 in pedidos:
        p = colocar(cx, cy, *d1) or colocar(cx, cy, *d2)
        if p is None:             # sem lugar na borda: o espaço livre mais próximo dentro da placa
            livres = [(abs(px - cx) + abs(py - cy), px, py)
                      for px in [x0 + R + 1.0 * k for k in range(int(x1 - x0 - 2 * R))]
                      for py in [y0 + R + 1.0 * k for k in range(int(y1 - y0 - 2 * R))]
                      if livre(px, py) and all(abs(px - fx) + abs(py - fy) > 25 for fx, fy in furos)]
            if livres:
                _, px, py = min(livres)
                p = (px, py)
        if p is None:             # sem lugar: a placa cresce embaixo (a borda de cima é da antena e da interligação)
            if not cresceu:
                y1 += 2 * R
                cresceu = True
            p = colocar(cx, y1 - m, 1, 0) or colocar(cx, y1 - m, -1, 0) or (cx, y1 - m)
        if all(abs(p[0] - fx) + abs(p[1] - fy) >= 12 for fx, fy in furos):
            furos.append(p)
    for board in (Bb, Bc):
        for i, (fx, fy) in enumerate(furos, 1):
            fp = pcbnew.FootprintLoad(LIB, "MountingHole_3.2mm_M3")
            fp.SetReference(f"H{i}")
            fp.SetValue("Fixação M3 (espaçador)")
            fp.SetFPID(pcbnew.LIB_ID("Agrale", "MountingHole_3.2mm_M3"))
            fp.SetBoardOnly(True)
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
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
    # andar de baixo: sem cobre embaixo da antena da ESP32 (o andar de cima fica a 11 mm, com a antena na borda)
    if P.radio:
        esp = next(r for r in fc if por_ref[r]["lib"].startswith("RF_Module:ESP32"))
        pe = fps[esp].GetPosition()
        ax0, ax1 = pcbnew.ToMM(pe.x) + ESP_CORPO[0], pcbnew.ToMM(pe.x) + ESP_CORPO[2]
        ay1 = pcbnew.ToMM(pe.y) - 6.56
        z = pcbnew.ZONE(Bb)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowCopperPour(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        z.SetLayerSet(pcbnew.LSET.AllCuMask(CAMADAS))
        ol = z.Outline()
        ol.NewOutline()
        for px, py in ((ax0, y0), (ax1, y0), (ax1, ay1), (ax0, ay1)):
            ol.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
        Bb.Add(z)
    for board, A in ((Bb, baixo), (Bc, cima)):
        plano_gnd(board, board.FindNet("GND"))
        board.Save(A.pcb)
        preencher(A.pcb)
    import json as _json
    os.makedirs(os.path.join(P.pasta, "renders"), exist_ok=True)     # lido pelas páginas de visualização
    _json.dump({"placa": P.titulo, "largura_mm": round(x1 - x0, 1), "altura_mm": round(y1 - y0, 1),
                "componentes": len(fps), "andares": {"baixo": len(fb), "cima": len(fc)},
                "espaco_entre_andares_mm": ESPACO_ANDARES, "interligacao": por_ref[J90]["lib"].split("_02x")[1][:2]},
               open(os.path.join(P.pasta, "renders", "medidas.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"Placa ({P.titulo}): dois andares de {x1 - x0:.0f} × {y1 - y0:.0f} mm (sem trilhas); "
          f"{len(fb)} peças embaixo, {len(fc)} em cima; interligação 2×{int(por_ref[J90]['lib'].split('_02x')[1][:2])}; "
          f"{len(furos)} furos de fixação")


if __name__ == "__main__":
    gerar()
