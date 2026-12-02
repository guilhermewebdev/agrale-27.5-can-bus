"""Gera a placa (agrale.kicad_pcb) a partir da tabela PCB de gerar_kicad.py: footprints, ligações e uma
disposição inicial por blocos (fusíveis na borda, chaves automotivas, alimentação, ESP32, mostrador, conectores).

As trilhas ainda não são roteadas: a placa mostra tamanho, disposição e as ligações a fazer (ratsnest).
Footprints: biblioteca oficial do KiCad (tag 9.0.9, baixada para Agrale.pretty) + do projeto: placa ESP32-PICO-KIT V4.1
(medidas da Espressif) e módulo buck (provisório, conferir com a peça real).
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
    "R_0805_2012Metric": "Resistor_SMD", "R_2010_5025Metric": "Resistor_SMD", "C_0805_2012Metric": "Capacitor_SMD",
    "CP_Elec_10x10": "Capacitor_SMD", "D_SMA": "Diode_SMD", "D_SMB": "Diode_SMD", "D_SOD-323": "Diode_SMD",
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


# placa ESP32-PICO-KIT V4.1 (Espressif), vista de cima com o USB à esquerda: 52 × 20,3 mm, duas fileiras de 20 posições
# (passo 2,54 mm, 17,78 mm entre fileiras); as posições 1–3 de cada fileira (flash, ao lado da antena) não têm pino.
# J2 embaixo (pino 20 = 3V3 junto do USB), J3 em cima (pino 20 = 5V junto do USB). Fonte: guia do usuário da Espressif.
ESP_KIT = "ESP32-PICO-KIT_V4.1"
ESP_KIT_J2 = {4: "GPIO21", 5: "GPIO22", 6: "GPIO19", 7: "GPIO23", 8: "GPIO18", 9: "GPIO5", 10: "GPIO10", 11: "GPIO9", 12: "RXD0",
              13: "TXD0", 14: "GPIO35", 15: "GPIO34", 16: "GPIO38", 17: "GPIO37", 18: "EN", 19: "GND", 20: "3V3"}
ESP_KIT_J3 = {4: "GPIO36", 5: "GPIO39", 6: "GPIO25", 7: "GPIO26", 8: "GPIO32", 9: "GPIO33", 10: "GPIO27", 11: "GPIO14", 12: "GPIO12",
              13: "GPIO13", 14: "GPIO15", 15: "GPIO2", 16: "GPIO4", 17: "GPIO0", 18: "3V3", 19: "GND", 20: "5V"}
ESP_KIT_FILA = 17.78 / 2
ESP_KIT_ANTENA = 9.0      # mm livres de cobre e de peças a partir da ponta da antena (lado oposto ao USB)


def area_antena(board):
    """Área proibida (trilhas, vias, plano de cobre e peças) embaixo da antena de cada placa ESP32-PICO-KIT:
    cobre logo abaixo da antena desafina e abafa o Bluetooth."""
    for fp in board.GetFootprints():
        if str(fp.GetFPID().GetLibItemName()) != ESP_KIT:     # (UTF8 do pcbnew não tem != confiável)
            continue
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowCopperPour(True)
        z.SetDoNotAllowPads(True); z.SetDoNotAllowFootprints(False)
        z.SetZoneName(f"Antena {fp.GetReference()}")
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
        ol = z.Outline(); ol.NewOutline()
        x1, y1 = 26.0 + 0.5, 20.3 / 2 + 0.5
        for lx, ly in ((x1 - ESP_KIT_ANTENA - 0.5, -y1), (x1, -y1), (x1, y1), (x1 - ESP_KIT_ANTENA - 0.5, y1)):
            t = math.radians(fp.GetOrientationDegrees())      # KiCad: ângulo positivo = anti-horário com y para baixo
            rx, ry = lx * math.cos(t) + ly * math.sin(t), -lx * math.sin(t) + ly * math.cos(t)
            ol.Append(fp.GetPosition().x + pcbnew.FromMM(rx), fp.GetPosition().y + pcbnew.FromMM(ry))
        board.Add(z)


def _esp_kit():
    """Footprint da placa sobre barras de pinos fêmea (1 × 17 de cada lado). Os pads levam o número do pino do símbolo
    (ESP_ESQ + ESP_DIR); pinos da placa sem uso no projeto ficam sem número (só o furo da barra)."""
    nome, w, h = ESP_KIT, 52.0, 20.3
    num = {n: str(i + 1) for i, n in enumerate(g.ESP_ESQ + g.ESP_DIR)}
    usados = set()
    pads = []
    for fila, y in ((ESP_KIT_J2, ESP_KIT_FILA), (ESP_KIT_J3, -ESP_KIT_FILA)):
        for k, n in fila.items():
            x = -w / 2 + 1.27 + (20 - k) * 2.54
            pads.append((num.get(n, ""), x, y, 1.7, 1.0))
            usados.add(n)
    faltam = set(num) - usados
    assert not faltam, f"pinos do símbolo que não existem na ESP32-PICO-KIT: {faltam}"
    linhas = [f'(footprint "{nome}"\n\t(version 20241229)\n\t(generator "agrale")\n\t(layer "F.Cu")\n'
              f'\t(descr "Espressif ESP32-PICO-KIT V4.1 (52 x 20,3 mm) em barras de pinos fêmea 1x17 (2,54 mm), fileiras a 17,78 mm; USB à esquerda")\n',
              f'\t(property "Reference" "REF**" (at 0 {-h / 2 - 1.5:.2f} 0) (layer "F.SilkS") (uuid "{g.U("ref", nome)}") '
              f'(effects (font (size 1 1) (thickness 0.15))))\n',
              f'\t(property "Value" "{nome}" (at 0 {h / 2 + 1.5:.2f} 0) (layer "F.Fab") (uuid "{g.U("val", nome)}") '
              f'(effects (font (size 1 1) (thickness 0.15))))\n', '\t(attr through_hole)\n']
    for camada, larg in (("F.SilkS", 0.12), ("F.Fab", 0.1)):
        linhas.append(f'\t(fp_rect (start {-w / 2:.2f} {-h / 2:.2f}) (end {w / 2:.2f} {h / 2:.2f}) '
                      f'(stroke (width {larg}) (type solid)) (fill none) (layer "{camada}") (uuid "{g.U("r", nome, camada)}"))\n')
    # placa montada em barras fêmea: só as fileiras ocupam a placa de baixo (peças SMD baixas cabem entre elas)
    for yy in (-ESP_KIT_FILA, ESP_KIT_FILA):
        linhas.append(f'\t(fp_rect (start {-w / 2:.2f} {yy - 1.6:.2f}) (end {w / 2:.2f} {yy + 1.6:.2f}) (stroke (width 0.05) (type solid)) '
                      f'(fill none) (layer "F.CrtYd") (uuid "{g.U("cy", nome, yy)}"))\n')
    linhas.append(f'\t(fp_text user "USB" (at {-w / 2 + 3:.2f} 0 90) (layer "F.SilkS") (uuid "{g.U("usb", nome)}") '
                  f'(effects (font (size 1.2 1.2) (thickness 0.18))))\n')
    linhas.append(f'\t(fp_text user "ANTENA" (at {w / 2 - 3:.2f} 0 90) (layer "F.SilkS") (uuid "{g.U("ant", nome)}") '
                  f'(effects (font (size 1.2 1.2) (thickness 0.18))))\n')
    linhas += [_pad(*p) for p in pads]
    return "".join(linhas) + ")\n"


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


def preparar_biblioteca():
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
    with open(os.path.join(LIB, ESP_KIT + ".kicad_mod"), "w", encoding="utf-8") as f:
        f.write(_esp_kit())
    # variante das chaves PROFET: pads 8–14 (saída; o 11 é n.c.) alargados até se tocarem -> barra única de saída
    orig = open(os.path.join(LIB, "Infineon_PG-TSDSO-14-22.kicad_mod"), encoding="utf-8").read()
    var = orig.replace('(footprint "Infineon_PG-TSDSO-14-22"', '(footprint "Infineon_PG-TSDSO-14-22_SaidaUnida"', 1)
    for n in ("8", "9", "10", "11", "12", "13", "14"):
        var = re.sub(r'(\(pad "%s" smd rect\s*\(at [^)]*\)\s*)\(size 1\.31 0\.45\)' % n, r'\1(size 1.31 0.66)', var)
    assert var.count("(size 1.31 0.66)") == 7, "variante do TSDSO: pads de saída não encontrados"
    with open(os.path.join(LIB, "Infineon_PG-TSDSO-14-22_SaidaUnida.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(var)
    with open(os.path.join(AQUI, "fp-lib-table"), "w", encoding="utf-8") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "Agrale")(type "KiCad")(uri "${KIPRJMOD}/Agrale.pretty")(options "")(descr "Footprints do projeto"))\n)\n')


# rabichos do chicote soldados na placa (furo de ancoragem), por conector
FIOS = {"J1": 12, "J2": 6, "J3": "Fios_Soldados_2x2.5mm2", "J4": 12, "J5": 3, "J6": 5,
        "J7": 3, "J8": 2, "J9": 3, "J10": 6, "J11": 4, "J12": 5, "J13": 2, "J14": 2}
FIOS = {k: v if isinstance(v, str) else f"Fios_Soldados_{v}x1.5mm2" for k, v in FIOS.items()}


def footprint_de(c):
    ref, lib, val = c["ref"], c["lib"], c["valor"]
    if ref.startswith("#"):
        return ""
    if ref in FIOS:
        return FIOS[ref]
    if lib == "Agrale:Buck_5V":
        return "Modulo_Buck_PROVISORIO"
    if lib == "Agrale:ESP32-PICO-D4_Placa":
        return ESP_KIT
    if lib.startswith("Agrale:BTS"):
        return "Infineon_PG-TSDSO-14-22_SaidaUnida"
    tabela = {"Device:C": "C_0805_2012Metric", "Device:C_Polarized": "CP_Elec_10x10", "Device:D": "D_SMA",
              "Device:D_Schottky": "D_SOD-323", "Device:D_Zener": "D_SOD-323", "Device:D_TVS": "D_SMB", "Device:Fuse": "Fuseholder_Blade_Mini_Keystone_3568",
              "Device:R_Potentiometer_Trim": "Potentiometer_Bourns_3296W_Vertical", "Switch:SW_Push": "SW_PUSH_6mm",
              "Comparator:LMV331": "SOT-23-5", "Timer:NE555D": "SOIC-8_3.9x4.9mm_P1.27mm", "Amplifier_Operational:MCP6001-OT": "SOT-23-5",
              "Interface_CAN_LIN:TJA1051T-3": "SOIC-8_3.9x4.9mm_P1.27mm", "74xx:74HC595": "SOIC-16_3.9x9.9mm_P1.27mm",
              "Power_Protection:NUP2105L": "SOT-23"}
    if lib == "Device:Thermistor_NTC":
        return "R_0805_2012Metric"
    if lib == "Device:FerriteBead":
        return "L_1206_3216Metric"
    if lib == "Device:C" and "µF" in val and val.split("µF")[0].strip() not in ("1",):
        return "C_1206_3216Metric"
    if lib == "Device:R":
        return "R_2010_5025Metric" if "0.5W" in val else "R_0805_2012Metric"
    if lib.startswith("Transistor_FET:"):
        return "SOT-23"
    return tabela[lib]


# blocos da placa em duas colunas; cada coluna tem linhas de blocos (título, largura mm, refs). As alturas saem do conteúdo.
def blocos():
    """Colunas da esquerda para a direita, cada uma com linhas de blocos (título, largura mm, refs).
    Uma ref pode vir como (ref, ângulo). Os fios do chicote são soldados na borda esquerda, com furo de ancoragem."""
    chave = lambda u, extra: [u] + extra
    bornes = [
        [("CHICOTE", 16, ["J3", "J2", "J6", "J1"])],
    ]
    potencia = [
        [("FUSÍVEIS", 62, ["F2", "F3", "F6", "F7", "D9"])],
        [("PRINCIPAL", 30, chave("U3", ["R100", "C80", "R105", "R106", "R110", "R130", "R131", "C92"])),
         ("SETAS", 30, ["U4", "U7", "R101", "C81", "R107", "R111", "R104", "C84", "R115", "R116", "R117", "R118", "D8"])],
        [("FREIO", 30, chave("U5", ["R102", "C82", "R109", "R112"])),
         ("VENTOINHA", 30, chave("U6", ["R103", "C83", "R113", "R114", "U8", "R120", "R121", "R122", "R123", "D10", "C85"]))],
        [("BUZINA", 30, chave("U14", ["R190", "C190", "R191", "R192", "R193"]))],
    ]
    logica = [
        [("ESP32", 60, ["U2", "C21", "SW1", "R1", "R2", "C3", "R20", "R21", "R22",
                                   "C20", "R70", "R73", "R71", "R72", "C71", "U9", "R124", "R125", "R126", "C86"])],
        [("MOSTRADOR", 60, [f"Q{20 + k}" for k in range(8)] + [f"R{30 + k}" for k in range(8)] + ["U12", "U13", "C93", "C94"])],
        [("CAN", 30, ["U11", "C150", "C151", "R150", "R151", "C152", "D11", "R180", "R181"]),
         ("ENTRADAS", 30, ["R140", "R141", "R142", "R143", "Q50", "R144", "R145", "R146", "R147", "Q51",
                           "R200", "R201", "D12", "C200", "Q56", "R202"])],
        [("FONTE 5 V", 60, ["U1", "D1", "D3", "C1", "C2", "FB1", "C88", "C87"])],
    ]
    return [(4, bornes), (22, potencia), (88, logica)]


def plano_gnd(board, net):
    """Plano de GND no lado de baixo, ocupando a placa toda (pads de furo passante ligados direto, sem raios térmicos)."""
    bb = board.GetBoardEdgesBoundingBox()
    m = pcbnew.FromMM(0.5)
    z = pcbnew.ZONE(board)
    z.SetLayer(pcbnew.B_Cu)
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
                 potencia=["ACC", "SETA_TE", "SETA_TD", "LUZ_FREIO", "FAN_F", "COOLER", "BUCK_IN", "+12F", "BUZINA"],
                 folha_nome="Caixa traseira (PCB)")


def gerar(P=TRASEIRA):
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
    board.SetCopperLayerCount(2)
    ds = board.GetDesignSettings()
    nets = {}
    def net_de(ref, pin, rede):
        nome = nome_kicad.get((ref, pin), rede)
        if nome not in nets:
            nets[nome] = pcbnew.NETINFO_ITEM(board, nome)
            board.Add(nets[nome])
        return nets[nome]
    por_ref = {c["ref"]: c for c in P.tabela if not c["ref"].startswith("#")}
    esps = {r for r, c in por_ref.items() if c["lib"] == "Agrale:ESP32-PICO-D4_Placa"}   # placa ESP32 em barras de pinos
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
    GAP = 1.2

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

    TITULO = 3.2

    def bloco(titulo, rs):
        """Escolhe a largura que dá a menor área (proporção até 3:1)."""
        minw = max(medir(*(r if isinstance(r, tuple) else (r, 0)))[0] for r in rs)
        melhor = None
        for k in range(60):
            itens, w, h, _ = prateleiras(rs, minw + 1.5 * k)
            W, H = w + 2, h + TITULO + 1
            pena = 0 if max(W / H, H / W) <= 3 else 1e6     # proporção > 3:1 só se não houver outra
            if melhor is None or W * H + pena < melhor[0] - 1e-6:
                melhor = (W * H + pena, W, H, itens)
        _, W, H, itens = melhor
        W = max(W, len(titulo) * 0.9 + 2)          # cabe o título
        return dict(titulo=titulo, w=W, h=H, itens=[(r, a, x + 1, y + TITULO) for r, a, x, y in itens])

    def bloco_esp(titulo, rs):
        """Placa ESP32 sobre barras de pinos fêmea: componentes SMD baixos ficam embaixo dela, entre as fileiras."""
        esp = next(r for r in rs if r in esps)
        w2, h2, cx2, cy2 = medir(esp)
        baixos = [r for r in rs if r != esp and footprint_de(por_ref[r]).startswith(("R_", "C_", "SOT-23", "D_SOD"))]
        outros = [r for r in rs if r != esp and r not in baixos]
        dentro, _, _, sobra = prateleiras(baixos, w2 - 4 - (ESP_KIT_ANTENA if P.radio else 0), hmax=h2 - 2 * 3.4)   # nada embaixo da antena
        fora, wf, hf, _ = prateleiras(outros + sobra, w2)
        itens = [(esp, 0, 1 + cx2, TITULO + cy2)]
        itens += [(r, a, 1 + 2 + x, TITULO + 3.4 + y) for r, a, x, y in dentro]
        itens += [(r, a, 1 + x, TITULO + h2 + GAP + y) for r, a, x, y in fora]
        return dict(titulo=titulo, w=w2 + 2, h=TITULO + h2 + GAP + hf + 1, itens=itens)

    def skyline(bls, W, G=1.5):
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
            topo, novo_ceu = y + b["h"] + G, []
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
    chicote = bloco("CHICOTE", refs_do("CHICOTE"))
    fusiveis = [bloco("FUSÍVEIS", refs_do("FUSÍVEIS"))] if refs_do("FUSÍVEIS") else []
    resto = []
    for _, coluna in P.blocos():
        for linha in coluna:
            for t, _, rs in linha:
                if t in ("CHICOTE", "FUSÍVEIS"):
                    continue
                resto.append(bloco_esp(t, rs) if esps & {r if not isinstance(r, tuple) else r[0] for r in rs} else bloco(t, rs))
    resto.sort(key=lambda b: -b["h"])
    melhor = None
    for W in [max(b["w"] for b in fusiveis + resto) + 2 * k for k in range(80)]:
        r = skyline(fusiveis + resto, W)
        if not r:
            continue
        pos, H = r
        Wt, Ht = chicote["w"] + 2 + W, max(H, chicote["h"])
        pena = 0 if max(Wt / Ht, Ht / Wt) <= 2 else 1e6
        if melhor is None or Wt * Ht + pena < melhor[0]:
            melhor = (Wt * Ht + pena, pos, H)
    _, pos, H = melhor
    colocados, contorno = set(), []
    for b, bx, by in [(chicote, 0.0, 0.0)] + [(b, chicote["w"] + 2 + x, y) for b, x, y in pos]:
        for ref, ang, ix, iy in b["itens"]:
            fps[ref].SetOrientationDegrees(ang)
            fps[ref].SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(bx + ix), pcbnew.FromMM(by + iy)))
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
        t.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(bx + 1), pcbnew.FromMM(by + 1.6)))
        board.Add(t)
    # contorno da placa e furos de fixação (M3, sem cobre: a placa fica isolada da caixa)
    xs = [b[1] for b in contorno] + [b[1] + b[3] for b in contorno]
    ys = [b[2] for b in contorno] + [b[2] + b[4] for b in contorno]
    x0, y0, x1, y1 = min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2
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
        if p is None:             # sem lugar: o furo vai para uma faixa nova na borda (cada lado cresce uma vez só)
            lado = "cima" if cy < (y0 + y1) / 2 else "baixo"
            if not cresceu[lado]:
                if lado == "cima":
                    y0 -= 2 * R
                else:
                    y1 += 2 * R
                cresceu[lado] = True
            p = (cx, y0 + m if lado == "cima" else y1 - m)
        furos.append(p)
    # furos extras junto das peças pesadas (placa ESP32 e módulo buck sobre pinos, porta-fusíveis): a placa fica presa
    # perto de onde a massa está e vibra menos ali. Só onde houver lugar livre; a placa não cresce por causa deles.
    def caixa_de(fps_):
        bbs = [fp.GetBoundingBox(False) for fp in fps_]
        return (min(pcbnew.ToMM(b.GetLeft()) for b in bbs), min(pcbnew.ToMM(b.GetTop()) for b in bbs),
                max(pcbnew.ToMM(b.GetRight()) for b in bbs), max(pcbnew.ToMM(b.GetBottom()) for b in bbs))
    nomes = {r: str(fp.GetFPID().GetLibItemName()) for r, fp in fps.items()}
    grupos = [[fps[r]] for r in fps if nomes[r] in (ESP_KIT, "Modulo_Buck_PROVISORIO")]
    # (os porta-fusíveis ficam na borda, junto dos furos de canto: não ganham furo extra)
    extras = 0
    for grupo in grupos:
        a, b, c, d = caixa_de(grupo)
        cx, cy, k = (a + c) / 2, (b + d) / 2, R + 0.4
        cands = [(a - k, cy), (cx, b - k), (cx, d + k), (a - k, b - k), (a - k, d + k), (a + (c - a) / 4, b - k), (a + (c - a) / 4, d + k)]
        if not (P.radio and str(grupo[0].GetFPID().GetLibItemName()) == ESP_KIT):
            cands += [(c + k, cy), (c + k, b - k), (c + k, d + k)]       # lado da antena só na placa sem rádio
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
    if P.radio:
        area_antena(board)
    caminho = P.pcb
    board.Save(caminho)
    preencher(caminho)
    print(f"Placa ({P.titulo}): {len(fps)} componentes, {x1 - x0:.0f} × {y1 - y0:.0f} mm (sem trilhas; footprint provisório: fonte 5 V); {len(furos)} furos de fixação ({P.furos_extras} junto das peças pesadas)")


if __name__ == "__main__":
    gerar()
