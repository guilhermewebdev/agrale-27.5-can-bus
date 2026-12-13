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
_FPS = {}


def carregar_fp(nome):
    """Cópia de um footprint da biblioteca Agrale. Cada pcbnew.FootprintLoad deixa ~6 MB presos (a biblioteca é lida
    de novo a cada chamada); como as tentativas de roteamento montam as placas várias vezes, isso chegava a 15 GB.
    Carrega uma vez por nome (por processo) e devolve cópias. Se o arquivo mudar, recarrega."""
    arq = os.path.join(LIB, nome + ".kicad_mod")
    data = os.path.getmtime(arq) if os.path.exists(arq) else None
    if nome not in _FPS or _FPS[nome][0] != data:
        _FPS[nome] = (data, pcbnew.FootprintLoad(LIB, nome))
    base = _FPS[nome][1]
    return pcbnew.FOOTPRINT(base) if base is not None else None
TAG = "9.0.9"
OFICIAIS = {  # nome -> pasta na biblioteca oficial
    "R_Array_Convex_4x0603": "Resistor_SMD", "SOT-363_SC-70-6": "Package_TO_SOT_SMD",
    "R_0805_2012Metric": "Resistor_SMD", "R_2010_5025Metric": "Resistor_SMD", "R_2512_6332Metric": "Resistor_SMD", "C_0805_2012Metric": "Capacitor_SMD",
    "R_0603_1608Metric": "Resistor_SMD", "C_0603_1608Metric": "Capacitor_SMD", "LED_0603_1608Metric": "LED_SMD",
    "CP_Elec_10x10": "Capacitor_SMD", "ESP32-S3-WROOM-1": "RF_Module", "SOT-23-6": "Package_TO_SOT_SMD", "L_Sunlord_SWPA4020S": "Inductor_SMD", "Fuse_1812_4532Metric": "Fuse", "Fuse_1206_3216Metric": "Fuse", "USB_C_Receptacle_XKB_U262-16XN-4BVC11": "Connector_USB",
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12": "Connector_USB", "SOT-223-3_TabPin2": "Package_TO_SOT_SMD",
    **{f"Molex_Mini-Fit_Jr_5569-{n:02d}A2_2x{n // 2:02d}_P4.20mm_Horizontal": "Connector_Molex" for n in (2, 4, 6, 8, 10, 12, 14)},
    **{f"Molex_Micro-Fit_3.0_43045-{n:02d}00_2x{n // 2:02d}_P3.00mm_Horizontal": "Connector_Molex" for n in (2, 4, 6, 8, 10, 12, 14, 16)},
    "Molex_Mega-Fit_76825-0002_2x01_P5.70mm_Horizontal": "Connector_Molex",
    "PinHeader_1x06_P2.54mm_Vertical": "Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical": "Connector_PinHeader_2.54mm", "D_SMA": "Diode_SMD", "D_SMB": "Diode_SMD", "D_SOD-323": "Diode_SMD",
    "SOT-23": "Package_TO_SOT_SMD", "SOIC-8_3.9x4.9mm_P1.27mm": "Package_SO", "SOIC-16_3.9x9.9mm_P1.27mm": "Package_SO", "SOT-23-5": "Package_TO_SOT_SMD", "Infineon_PG-TSDSO-14-22": "Package_SO",
    "Fuseholder_Blade_Mini_Keystone_3568": "Fuse", "Potentiometer_Bourns_3296W_Vertical": "Potentiometer_THT", "Potentiometer_Bourns_3224W_Vertical": "Potentiometer_SMD",
    "SW_PUSH_6mm": "Button_Switch_THT", "MountingHole_3.2mm_M3": "MountingHole", "C_1206_3216Metric": "Capacitor_SMD", "R_1206_3216Metric": "Resistor_SMD", "R_0805_2012Metric": "Resistor_SMD", "SOT-89-3": "Package_TO_SOT_SMD", "D_SOD-123": "Diode_SMD", "L_1206_3216Metric": "Inductor_SMD", "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal": "TerminalBlock_Phoenix",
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


# módulo ESP32-S3-WROOM-1U (antena externa, conector U.FL): a caixa é de alumínio, que bloqueia a antena da placa.
# Mesma pinagem e mesmos pads do WROOM-1 (o footprint oficial), mas o corpo é 6,3 mm mais curto (18 × 19,2 mm, sem a
# antena) e não precisa de área livre. Fica na borda de cima, para o cabinho U.FL chegar curto à parede da caixa.
ESP_MOD = "ESP32-S3-WROOM-1U"
ESP_CORPO = (-9.0, -6.45, 9.0, 12.75)           # corpo do módulo (18 × 19,2 mm); conector U.FL perto da borda de cima
ANTENA_EXTERNA = True


def _modulo_1u():
    """WROOM-1U a partir do footprint oficial do WROOM-1: mesmos pads, sem a antena, sem a área livre e com o
    contorno do corpo curto."""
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

    def camada(no):
        return next((y[1].strip('"') for y in no if isinstance(y, list) and y and y[0] == "layer"), "")
    novo = []
    for x in arv:
        if isinstance(x, list) and x and x[0] == "zone":
            continue                                  # área livre da antena: não existe no 1U
        if isinstance(x, list) and x and x[0] in ("fp_line", "fp_rect", "fp_poly", "fp_arc", "fp_circle"):
            if camada(x) == "F.CrtYd" or any(py < y0 - 0.3 or not (x0 - 0.6 <= px <= x1 + 0.6) for px, py in coords(x)):
                continue                              # contornos da antena e da área livre; pátio refeito abaixo
        if isinstance(x, list) and x and x[0] == "fp_text" and len(x) > 2 and x[2].strip('"') in ("KEEP-OUT ZONE", "Antenna"):
            continue
        novo.append(x)
    novo[1] = '"' + ESP_MOD + '"'
    for nome, cam, (a, b, c, d) in (("fab", "F.Fab", (x0, y0, x1, y1)), ("cy", "F.CrtYd", (x0 - 0.45, y0 - 0.5, x1 + 0.45, y1 + 1.0))):
        novo.append(["fp_rect", ["start", f"{a:g}", f"{b:g}"], ["end", f"{c:g}", f"{d:g}"],
                     ["stroke", ["width", "0.05" if cam == "F.CrtYd" else "0.1"], ["type", "solid"]],
                     ["fill", "none"], ["layer", f'"{cam}"'], ["uuid", '"' + g.U(nome, ESP_MOD) + '"']])
    txt = g.escrever(novo).replace("(drill 0.2)", "(drill 0.3)")     # vias térmicas no mínimo do fabricante
    return txt + "\n"


# fixação por ilhós de silicone M3 (amortecedor de controladora de drone): a ilhós entra num furo de 4,2 mm e o parafuso
# M3 passa por dentro dela, sem encostar na placa. Raio livre em volta: o corpo da ilhós tem ~6 mm de diâmetro.
FURO_FIXACAO = "Furo_Ilhos_M3_4.2mm"


# poste do quadro impresso (2026-12-10): encosta na face das peças do andar de baixo, sem furo na placa (a outra face
# continua livre para trilhas). Só pátio e desenho: o DRC afasta as peças; trilha com máscara pode passar por baixo.
PILAR_FP = "Apoio_Pilar_5mm"


def _apoio_pilar():
    return (f'(footprint "{PILAR_FP}"\n\t(version 20240108)\n\t(generator "gerar_pcb")\n\t(layer "F.Cu")\n'
            '\t(descr "Poste do quadro impresso com ponta de silicone encostado na placa (sem furo)")\n'
            '\t(attr board_only exclude_from_pos_files exclude_from_bom)\n'
            '\t(fp_text reference "P**" (at 0 -3.5 0) (layer "F.SilkS") hide (effects (font (size 0.8 0.8) (thickness 0.12))))\n'
            '\t(fp_text value "Poste do quadro" (at 0 3.5 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))\n'
            '\t(fp_circle (center 0 0) (end 2 0) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))\n'
            '\t(fp_circle (center 0 0) (end 2 0) (stroke (width 0.12) (type dash)) (fill none) (layer "F.SilkS"))\n'
            '\t(fp_circle (center 0 0) (end 2.5 0) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))\n)\n')


def _furo_ilhos():
    txt = open(os.path.join(LIB, "MountingHole_3.2mm_M3.kicad_mod"), encoding="utf-8").read()
    txt = txt.replace('(footprint "MountingHole_3.2mm_M3"', f'(footprint "{FURO_FIXACAO}"', 1)
    txt = txt.replace("(size 3.2 3.2)", "(size 4.2 4.2)").replace("(drill 3.2)", "(drill 4.2)")
    # contornos (raio 3,2 e pátio 3,45 mm) continuam os do M3: o corpo da ilhós tem ~6 mm de diâmetro
    return txt


def _fiacao(nome, descr, n, passo, furo, pad, ancora, dx):
    """Fios soldados direto na placa: para cada fio, um furo metalizado (pad) e, se ancora > 0, mais perto da borda
    (x negativo), um furo de ancoragem sem cobre por onde o fio passa antes de ser soldado (alívio de esforço)."""
    h = passo * (n - 1)
    linhas = [f'(footprint "{nome}"\n\t(version 20241229)\n\t(generator "agrale")\n\t(layer "F.Cu")\n\t(descr "{descr}")\n',
              f'\t(property "Reference" "REF**" (at 0 -{passo:.2f} 0) (layer "F.SilkS") (uuid "{g.U("ref", nome)}") '
              f'(effects (font (size 1 1) (thickness 0.15))))\n',
              f'\t(property "Value" "{nome}" (at 0 {h + passo:.2f} 0) (layer "F.Fab") (uuid "{g.U("val", nome)}") '
              f'(effects (font (size 1 1) (thickness 0.15))))\n', '\t(attr through_hole)\n']
    x0, x1 = (-dx - ancora / 2 - 0.5) if ancora else -pad / 2 - 0.5, pad / 2 + 0.5
    for camada, larg in (("F.CrtYd", 0.05), ("F.Fab", 0.1)):
        linhas.append(f'\t(fp_rect (start {x0:.2f} {-passo / 2:.2f}) (end {x1:.2f} {h + passo / 2:.2f}) '
                      f'(stroke (width {larg}) (type solid)) (fill none) (layer "{camada}") (uuid "{g.U("r", nome, camada)}"))\n')
    for i in range(n):
        y = passo * i
        linhas.append(f'\t(pad "{i + 1}" thru_hole circle (at 0 {y:.2f}) (size {pad} {pad}) (drill {furo}) '
                      f'(layers "*.Cu" "*.Mask") (uuid "{g.U("pad", nome, i)}"))\n')
        if not ancora:
            continue
        linhas.append(f'\t(pad "" np_thru_hole circle (at {-dx:.2f} {y:.2f}) (size {ancora} {ancora}) (drill {ancora}) '
                      f'(layers "*.Cu" "*.Mask") (uuid "{g.U("anc", nome, i)}"))\n')
        linhas.append(f'\t(fp_line (start {-dx + ancora / 2 + 0.3:.2f} {y:.2f}) (end {-pad / 2 - 0.3:.2f} {y:.2f}) '
                      f'(stroke (width 0.12) (type solid)) (layer "F.SilkS") (uuid "{g.U("l", nome, i)}"))\n')
    return "".join(linhas) + ")\n"


def _borne_m4(nome="Borne_M4_2x", passo=13.0, pad=9.0, furo=4.3):
    """Cabo da bateria: dois furos metalizados M4, cada um com o terminal olhal crimpado preso por parafuso, arruela de
    pressão e porca autotravante. Aguenta a vibração melhor que fio soldado (o fio grosso soldado cansa e quebra onde
    a solda termina). Anel de vias em volta de cada furo ligando as faces (corrente de até 25 A)."""
    import math as _m
    h = passo
    r_ct = pad / 2 + 1.0                                   # arruela/porca e terminal girando: área livre nas duas faces
    linhas = [f'(footprint "{nome}"\n\t(version 20241229)\n\t(generator "agrale")\n\t(layer "F.Cu")\n'
              f'\t(descr "Bornes M4 parafusados para o cabo da bateria (terminal olhal, arruela de pressão, porca autotravante)")\n',
              f'\t(property "Reference" "REF**" (at 0 {-r_ct - 1:.2f} 0) (layer "F.SilkS") (uuid "{g.U("ref", nome)}") '
              f'(effects (font (size 1 1) (thickness 0.15))))\n',
              f'\t(property "Value" "{nome}" (at 0 {h + r_ct + 1:.2f} 0) (layer "F.Fab") (uuid "{g.U("val", nome)}") '
              f'(effects (font (size 1 1) (thickness 0.15))))\n', '\t(attr through_hole)\n']
    for camada, larg in (("F.CrtYd", 0.05), ("B.CrtYd", 0.05), ("F.Fab", 0.1)):
        linhas.append(f'\t(fp_rect (start {-r_ct:.2f} {-r_ct:.2f}) (end {r_ct:.2f} {h + r_ct:.2f}) '
                      f'(stroke (width {larg}) (type solid)) (fill none) (layer "{camada}") (uuid "{g.U("r", nome, camada)}"))\n')
    for i, rotulo in enumerate(("+", "−")):
        y = passo * i
        linhas.append(f'\t(pad "{i + 1}" thru_hole circle (at 0 {y:.2f}) (size {pad} {pad}) (drill {furo}) '
                      f'(layers "*.Cu" "*.Mask") (uuid "{g.U("pad", nome, i)}"))\n')
        for k in range(8):                                 # anel de vias (mesmo número de pad: mesma rede)
            a = 2 * _m.pi * k / 8
            rx, ry = 3.4 * _m.cos(a), y + 3.4 * _m.sin(a)
            linhas.append(f'\t(pad "{i + 1}" thru_hole circle (at {rx:.2f} {ry:.2f}) (size 1.6 1.6) (drill 0.6) '
                          f'(layers "*.Cu") (uuid "{g.U("via", nome, i, k)}"))\n')
        linhas.append(f'\t(fp_text user "{rotulo}" (at {-r_ct - 1.2:.2f} {y:.2f} 0) (layer "F.SilkS") (uuid "{g.U("t", nome, i)}") '
                      f'(effects (font (size 1.5 1.5) (thickness 0.25))))\n')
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
        # cabo da bateria: só os furos de solda; a ancoragem fica no prensa-cabo da caixa
        "Fios_Soldados_2x2.5mm2": ("2 fios de 2,5 mm² soldados (entram pela face de baixo; ancoragem no prensa-cabo da caixa)",
                                   2, 7.62, 2.4, 4.0, 0, 0),
    }
    with open(os.path.join(LIB, "Borne_M4_2x.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(_borne_m4())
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
    # vias térmicas no pad exposto (VS), como no "2s2p com vias" da folha de dados: 2 × 3 vias de 0,3 mm ligando o pad
    # da face das peças à outra face e ao cobre da BAT+/IGN em volta. Tiram calor da junção (o U3 chegava a ~120 °C de
    # 125) e põem o cobre da outra face em paralelo com a faixa do J3 (BAT+ a +21 °C com 12,2 A numa trilha de 3 mm).
    # Só cobre, sem máscara aberta: na outra face ficam cobertas (sem solda escorrendo para fora)
    vias_ep = "".join(f'\t(pad "15" thru_hole circle\n\t\t(at {x:g} {y:g})\n\t\t(size 0.6 0.6)\n\t\t(drill 0.3)\n'
                      f'\t\t(layers "*.Cu")\n\t\t(remove_unused_layers no)\n\t)\n'
                      for x in (-0.85, 0, 0.85) for y in (-1.0, 1.0))
    var = var.replace("\t(embedded_fonts no)", vias_ep + "\t(embedded_fonts no)", 1)
    assert var.count('(pad "15" thru_hole') == 6, "variante do TSDSO: vias térmicas não entraram"
    with open(os.path.join(LIB, "Infineon_PG-TSDSO-14-22_SaidaUnida.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(var)
    # variante de dois canais (BTS7008-2EPA): OUT0 = pads 12–14 e OUT1 = pads 8–10, cada trio alargado até se tocar
    # (barra por canal). O pad 11 (n.c., não ligado por dentro) sai: alargado, encostaria nas duas barras; o terminal
    # fica sobre a placa sem solda. Mesmas vias térmicas no pad exposto
    var2 = orig.replace('(footprint "Infineon_PG-TSDSO-14-22"', '(footprint "Infineon_PG-TSDSO-14-22_DuasSaidas"', 1)
    for n in ("8", "9", "10", "12", "13", "14"):
        var2 = re.sub(r'(\(pad "%s" smd rect\s*\(at [^)]*\)\s*)\(size 1\.31 0\.45\)' % n, r'\1(size 1.31 0.66)', var2)
    var2, n11 = re.subn(r'\t\(pad "11" smd rect.*?\n\t\)\n', "", var2, count=1, flags=re.S)
    assert n11 == 1 and var2.count("(size 1.31 0.66)") == 6, "variante de dois canais do TSDSO"
    var2, n_pads = re.subn(r'(\(pad "(?:[1-9]|1[0-4])" smd rect\s*\(at )(-?[\d.]+)( [^)]*\)\s*\(size )1\.31( [^)]*\))',
                           alongar_pad, var2)
    assert n_pads == 13, "variante de dois canais do TSDSO: pads dos terminais"
    var2 = var2.replace("\t(embedded_fonts no)", vias_ep + "\t(embedded_fonts no)", 1)
    with open(os.path.join(LIB, "Infineon_PG-TSDSO-14-22_DuasSaidas.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(var2)
    with open(os.path.join(AQUI, "fp-lib-table"), "w", encoding="utf-8") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "Agrale")(type "KiCad")(uri "${KIPRJMOD}/Agrale.pretty")(options "")(descr "Footprints do projeto"))\n)\n')
    with open(os.path.join(LIB, ESP_MOD + ".kicad_mod"), "w", encoding="utf-8") as f:
        f.write(_modulo_1u())
    with open(os.path.join(LIB, FURO_FIXACAO + ".kicad_mod"), "w", encoding="utf-8") as f:
        f.write(_furo_ilhos())
    with open(os.path.join(LIB, PILAR_FP + ".kicad_mod"), "w", encoding="utf-8") as f:
        f.write(_apoio_pilar())
    for ref, n in FIOS_N.items():
        nome = FIOS[ref]
        with open(os.path.join(LIB, nome + ".kicad_mod"), "w", encoding="utf-8") as f:
            f.write(_microfit(n, CARCACA_MIN.get(ref, 0)) if nome.startswith("MicroFit") else _minifit(n))
    # Mega-Fit de ângulo reto da bateria: footprint oficial com outro nome (tratado como conector de borda)
    base = "Molex_Mega-Fit_76825-0002_2x01_P5.70mm_Horizontal"
    txt = open(os.path.join(LIB, base + ".kicad_mod"), encoding="utf-8").read()
    with open(os.path.join(LIB, "MegaFit_2v.kicad_mod"), "w", encoding="utf-8") as f:
        f.write(txt.replace(f'(footprint "{base}"', '(footprint "MegaFit_2v"', 1))
    _com_modelo_caixa("MegaFit_2v", ALTURA_MODELO["MegaFit"])
    # a biblioteca 3D oficial não tem modelo destes (os footprints apontam para arquivos que não existem): modelo
    # simplificado, uma caixa no pátio (courtyard) do footprint com a altura da peça, para as imagens e as alturas
    for nome in sorted(set(FIOS[r] for r in FIOS_N)) + [ESP_MOD]:
        _com_modelo_caixa(nome, ALTURA_MODELO["MicroFit" if nome.startswith("MicroFit") else
                                              "MiniFit" if nome.startswith("MiniFit") else
                                              "ESP" if nome == ESP_MOD else "USB"])
    _BIBLIOTECA_PRONTA = True


# alturas (mm, acima da placa) dos modelos simplificados: Micro-Fit 3.0 de ângulo reto ~9,9 (10,1 com o plugue),
# Mini-Fit Jr. de ângulo reto: conferir no desenho do fabricante
ALTURA_MODELO = {"MicroFit": 9.9, "MiniFit": 13.0, "MegaFit": 14.0, "USB": 10.0, "ESP": 3.2}   # Mega-Fit: conferir no desenho
MODELOS_3D = os.path.join(AQUI, ".rota", "3d", "Agrale.3dshapes")


def _com_modelo_caixa(nome, altura):
    """Troca o modelo 3D inexistente do footprint por uma caixa VRML no contorno do pátio (F.CrtYd)."""
    arq = os.path.join(LIB, nome + ".kicad_mod")
    txt = open(arq, encoding="utf-8").read()
    pts = []
    for m in re.finditer(r'\(fp_(?:line|rect)\s*\(start ([-\d.]+) ([-\d.]+)\)\s*\(end ([-\d.]+) ([-\d.]+)\)((?:(?!\(fp_).)*?)\(layer "F.CrtYd"\)', txt, re.S):
        pts += [(float(m.group(1)), float(m.group(2))), (float(m.group(3)), float(m.group(4)))]
    for m in re.finditer(r'\(fp_poly\s*\(pts((?:(?!\(fp_).)*?)\)\s*\)(?:(?!\(fp_).)*?\(layer "F.CrtYd"\)', txt, re.S):
        pts += [(float(a), float(b)) for a, b in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', m.group(1))]
    if not pts:
        return
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    os.makedirs(MODELOS_3D, exist_ok=True)
    u = 1 / 2.54                                   # VRML do KiCad: 1 unidade = 0,1 pol; eixo y para cima
    v = [(x * u, -y * u, z * u) for z in (0, altura) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    with open(os.path.join(MODELOS_3D, nome + ".wrl"), "w", encoding="utf-8") as f:
        f.write("#VRML V2.0 utf8\nShape {\n appearance Appearance { material Material { diffuseColor 0.92 0.92 0.88 } }\n"
                " geometry IndexedFaceSet {\n  solid FALSE\n  coord Coordinate { point [ "
                + ", ".join(f"{a:.4f} {b:.4f} {c:.4f}" for a, b, c in v) + " ] }\n  coordIndex [ "
                + ", ".join(" ".join(map(str, fc)) + " -1" for fc in faces) + " ]\n }\n}\n")
    novo = f'${{KICAD9_3DMODEL_DIR}}/Agrale.3dshapes/{nome}.wrl'
    txt = re.sub(r'\(model "[^"]*"', f'(model "{novo}"', txt)
    txt = re.sub(r'(\(model "[^"]*"\s*\(offset\s*\(xyz)[^)]*\)', r'\1 0 0 0)', txt)
    txt = re.sub(r'(\(model "[^"]*"(?:(?!\(model).)*?\(rotate\s*\(xyz)[^)]*\)', r'\1 0 0 0)', txt, flags=re.S)
    txt = re.sub(r'(\(model "[^"]*"(?:(?!\(model).)*?\(scale\s*\(xyz)[^)]*\)', r'\1 1 1 1)', txt, flags=re.S)
    open(arq, "w", encoding="utf-8").write(txt)


# conectores do chicote na placa: Molex Mini-Fit Jr. de ângulo reto com trava (o chicote entra na caixa por prensa-cabo
# e encaixa na placa); só o cabo da bateria (J3, 25 A, 2,5 mm²) continua soldado (ancorado no prensa-cabo da caixa)
FIOS = {"J1": 12, "J2": 16, "J3": "MegaFit_2v"}
# placa simples (2026-12-06): conector de potência (J1, Mini-Fit Jr.), de sinal (J2, Micro-Fit 3.0, fios até 0,5 mm²)
# e da bateria (J3, Mega-Fit de 2 vias, até ~23 A por pino); famílias diferentes: um plugue não entra no lugar do outro
FIOS_N = {k: v for k, v in FIOS.items() if not isinstance(v, str)}
# Ramais com bitolas compatíveis: Micro-Fit 3.0 (passo 3 mm, profundidade de 13,7 mm contra 22,2 do Mini-Fit).
# Mini-Fit Jr.: J1/J2/J5/J7 de potência e J4 (chicote do painel com fios de 1 mm²).
# Micro-Fit só nos rabichos internos da rede CAN (fio fino do M12 de painel); o que vai para componentes da moto
# (punhos, setas, posição) usa Mini-Fit Jr.: fio até 1,3 mm² (16 AWG), terminal mais robusto, igual à fiação da moto
# Punhos (J9, J11): só sinais de poucos mA -> Micro-Fit, outra família: o plugue do farol (Mini-Fit 2 × 2, J7) não
# encaixa neles, e o J11 usa carcaça 2 × 3 para não trocar com o J9 (2 × 2). Ver PROTECOES.md, cenário 1.
MICROFIT = {"J2"}
CARCACA_MIN = {}
FIOS = {k: v if isinstance(v, str) else (f"MicroFit_{v}v" if k in MICROFIT else f"MiniFit_{v}v") for k, v in FIOS.items()}


def _microfit(n, m_min=0):
    """Micro-Fit 3.0 de n vias, ângulo reto com pino plástico de fixação (43045-xx00); vias que sobram sem número.
    m_min: carcaça com pelo menos m_min vias (para não encaixar no plugue de outro conector do mesmo tamanho)."""
    m = max(n + n % 2, m_min)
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
    if val in ("B5819W", "1N4148W"):
        return "D_SOD-123"          # B5819W (basic) e 1N4148W (basic) da JLCPCB só em SOD-123
    if lib == "Device:D_Zener" and "5254" in val:
        return "D_SOD-123"          # MMSZ5254B (preferred na JLCPCB, sem taxa) só existe em SOD-123
    if lib in ("Agrale:BTS7008-2EPA", "Agrale:BTS7040-2EPA"):
        return "Infineon_PG-TSDSO-14-22_DuasSaidas"
    if lib == "Agrale:LM393":
        return "SOIC-8_3.9x4.9mm_P1.27mm"
    if lib == "Regulator_Linear:L78L05_SOT89":
        return "SOT-89-3"
    if lib.startswith(("Agrale:BTS", "Agrale:BTG")):
        return "Infineon_PG-TSDSO-14-22_SaidaUnida"
    tabela = {"Agrale:YC164": "R_Array_Convex_4x0603", "Agrale:2N7002BKS": "SOT-363_SC-70-6",
              "Device:C": "C_0603_1608Metric", "Device:LED": "LED_0603_1608Metric", "Device:C_Polarized": "CP_Elec_10x10", "Device:D": "D_SMA",
              "Device:D_Schottky": "D_SOD-323", "Device:D_Zener": "D_SOD-323", "Device:D_TVS": "D_SMB", "Device:Fuse": "Fuseholder_Blade_Mini_Keystone_3568", "Device:Polyfuse": "Fuse_1206_3216Metric" if "1206" in val else "Fuse_1812_4532Metric",
              "Device:R_Potentiometer_Trim": "Potentiometer_Bourns_3224W_Vertical", "Switch:SW_Push": "SW_PUSH_6mm",
              "Comparator:LMV331": "SOT-23-5", "Timer:NE555D": "SOIC-8_3.9x4.9mm_P1.27mm", "Timer:TLC555xD": "SOIC-8_3.9x4.9mm_P1.27mm", "Amplifier_Operational:MCP6001-OT": "SOT-23-5",
              "Interface_CAN_LIN:TJA1051T-3": "SOIC-8_3.9x4.9mm_P1.27mm", "74xx:74HC595": "SOIC-16_3.9x9.9mm_P1.27mm",
              "Power_Protection:NUP2105L": "SOT-23", "RF_Module:ESP32-S3-WROOM-1": ESP_MOD, "Regulator_Linear:AP2112K-3.3": "SOT-23-5", "Power_Supervisor:MCP120-xxxxTT": "SOT-23", "Regulator_Switching:LMR16006YQ5": "SOT-23-6", "Device:L": "L_Sunlord_SWPA4020S", "Power_Protection:USBLC6-2SC6": "SOT-23-6",
              "Regulator_Linear:AMS1117-3.3": "SOT-223-3_TabPin2", "Interface_USB:CH340C": "SOIC-16_3.9x9.9mm_P1.27mm",
              "Connector_Generic:Conn_01x04": "PinHeader_1x04_P2.54mm_Vertical", "Transistor_BJT:MMBT3904": "SOT-23",
              "Reference_Voltage:TL431DBZ": "SOT-23"}
    if lib == "Device:Thermistor_NTC":
        return "R_0603_1608Metric"
    if lib == "Device:FerriteBead":
        return "L_1206_3216Metric"
    if lib == "Device:C" and "µF" in val and (val.split("µF")[0].strip() not in ("1",) or "50V" in val):
        return "C_1206_3216Metric"
    if lib == "Device:R":
        if c.get("pacote") in ("1206", "0805", "2010", "2512"):
            return {"1206": "R_1206_3216Metric", "0805": "R_0805_2012Metric", "2010": "R_2010_5025Metric",
                    "2512": "R_2512_6332Metric"}[c["pacote"]]
        return "R_2010_5025Metric" if "0.5W" in val else "R_0603_1608Metric"   # 0603: ~45 % menos área que 0805
    if lib.startswith("Transistor_FET:"):
        return "SOT-23"
    return tabela[lib]


# blocos da placa em duas colunas; cada coluna tem linhas de blocos (título, largura mm, refs). As alturas saem do conteúdo.
def blocos():
    """Colunas da esquerda para a direita, cada uma com linhas de blocos (título, largura mm, refs).
    Uma ref pode vir como (ref, ângulo). Os conectores do chicote (Mini-Fit Jr.) ficam na borda, com a boca para fora.
    Placa simples: uma placa só, peças numa face; a corrente alta (J3 -> chaves) no bloco das chaves."""
    chave = lambda u, extra: [u] + extra
    bornes = [[("CHICOTE", 16, ["J1", "J2", "J3"])]]
    potencia = [
        [("BATERIA", 50, ["D1", "F1", "U4", "R4", "C4", "R8", "U1", "R1", "C1", "R5", "R10", "R11", "R26", "R27", "Q1", "R18", "R19"])],
        [("CHAVES", 50, ["U2", "R2", "C2", "R6", "R12", "R13", "R14", "R15", "Q3", "Q4",
                         "U3", "R3", "C3", "R7", "R16", "R17", "D9"])],
    ]
    logica = [
        [("SETAS", 30, ["U6", "R30", "R31", "C7", "C8", "C9", "D5", "D6", "D7", "R32", "R33", "D8", "Q2", "R34",
                        "R20", "R21", "R22", "R23", "R24", "R25"]),
         ("FONTE", 25, ["D2", "D3", "D14", "R28", "C5", "D4", "U5", "C6"])],
        [("TEMPERATURA", 30, ["U7", "C11", "RV1", "R40", "R41", "F5", "R43", "C10", "U14", "R106", "R107", "C23", "R44", "R45",
                              "R46", "R47", "R48", "R49", "R50", "R52", "R97", "C22", "R104", "Q24",
                              "D13", "Q22", "R105", "R98", "R99", "Q23", "D15", "R102", "R103", "C21", "C26", "R113"]),
         ("ALERTA", 30, ["U8", "U9", "C12", "C13", "R53", "R54", "C14", "R55", "U15", "R56", "R57", "R58", "Q5", "R59", "Q6", "F2",
                           "R90", "D18", "R91", "D10", "D11", "D12", "C20", "R92", "R93", "R94", "R95", "R96", "Q20", "Q21"])],
        [("COMBUSTIVEL", 60, ["U10", "U11", "U12", "U13", "C15", "C16", "C17", "C18", "C19", "R60", "F6", "R62", "C27", "D17", "R63"]
          + [f"R{64 + k}" for k in range(7)] + ["R71"] + [f"R{72 + j}" for j in range(8)] + [f"R{80 + j}" for j in range(8)] + ["R100", "R101"]
          + [f"Q{10 + j}" for j in range(8)] + ["F3", "R108", "R109", "C24", "R110", "R111", "U16", "C25", "R112", "Q7", "R88", "R89", "Q8", "F4"])],
    ]
    return [(4, bornes), (22, potencia), (78, logica)]


# 4 camadas: as duas de dentro dão espaço às trilhas (com 2 camadas a caixa traseira compacta não fechava o roteamento)
# e levam o plano de terra; custo pequeno para placas de até 100 × 100 mm
CAMADAS = 4
# com as peças repartidas em dois andares, cada placa tenta primeiro 2 camadas (mais barata e mais fabricantes fazem);
# só a que não fechar o roteamento fica com 4
CAMADAS_TENTATIVAS = (2, 4)
# simulações de arranjo (branches sim/*, ver SIMULACOES.md): estes três valores definem a combinação
ANDARES = 2             # 2: dois andares, peças numa face de cada placa; 1: placa única com peças nas duas faces
CAMADAS_FORCADAS = None  # None: tenta 2 camadas e só usa 4 se não fechar; 2 ou 4: só essa
FOLGAS = None           # espaçamentos entre peças tentados pelo roteamento (None: os padrão de rotear_pcb)
if CAMADAS_FORCADAS:
    CAMADAS_TENTATIVAS = (CAMADAS_FORCADAS,)


def plano_gnd(board, net):
    """Plano de GND ocupando a placa toda (pads de furo passante ligados direto, sem raios térmicos): na camada de baixo
    e na primeira interna (4 camadas) ou nas duas faces (2 camadas)."""
    bb = board.GetBoardEdgesBoundingBox()
    m = pcbnew.FromMM(0.5)
    for camada in ((pcbnew.B_Cu, pcbnew.In1_Cu) if board.GetCopperLayerCount() >= 4 else (pcbnew.B_Cu, pcbnew.F_Cu)):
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


def plano_rede(board, net, camada, prioridade=5):
    """Plano de uma rede de potência numa camada interna, ocupando a placa toda (ex.: BAT+ na In2 do andar de baixo:
    os pinos passantes do J3 e as vias térmicas das chaves descem nele, e a corrente da bateria se espalha pela placa
    em vez de se espremer numa trilha)."""
    bb = board.GetBoardEdgesBoundingBox()
    m = pcbnew.FromMM(0.5)
    z = pcbnew.ZONE(board)
    z.SetLayer(camada)
    z.SetNet(net)
    z.SetAssignedPriority(prioridade)
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetLocalClearance(pcbnew.FromMM(0.4))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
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
#   andar de cima:  ESP32 (WROOM-1U, conector da antena na borda), conector de gravação de 4 pinos, rede CAN, entradas e painel, com as peças na face de cima
# Entre os dois: só a interligação (barra de pinos 2,54 mm na face de cima do andar de baixo e soquete fêmea na face
# de baixo do andar de cima) e quatro espaçadores M3 de 11 mm nos furos de fixação, que são os mesmos nas duas placas.
LADO_MAX = 100.0        # lado máximo de cada placa (mm), com a margem da borda
ANDAR_DE_CIMA = {"ESP32", "CAN", "ENTRADAS", "COMANDOS", "MOSTRADOR", "PAINEL", "PISCA",
                 "SETAS", "FONTE", "TEMPERATURA", "ALERTA", "COMBUSTIVEL"}   # placa simples: a lógica sobe
CONECTORES_EM_CIMA = False   # True: conector só de sinal sobe para o andar do seu circuito (testado; ficou um para cada lado)
# interligação de perfil baixo: barra de pinos torneada (pinos redondos, plástico ~2,5 mm) no andar de baixo e barra
# torneada fêmea (~3 mm) no de cima: ~6 mm entre as placas (conferir a soma das peças compradas e usar espaçador
# dessa medida). Entre as placas só ficam as pontas dos pinos de furo passante (≤ ~2 mm de cada lado)
ESPACO_ANDARES = 6.0
# alturas para a montagem (mm, a partir da face da placa): peças mais altas de cada face externa. Medidas nos modelos 3D
# do KiCad, menos os conectores (sem modelo): Mini-Fit Jr. de ângulo reto ~13 mm (conferir no desenho Molex da peça),
# Micro-Fit 3.0 de ângulo reto ~10,3 mm com o plugue, barra de 4 pinos 2,54 mm ~8,5 mm
ALTURA_PECAS = {"baixo": 13.0, "cima": 4.0}   # cima: trimpot 3224W SMD (~3,6 mm; antes o 3296W, 10 mm)
FOLGA_CAIXA = 2.0       # entre as peças mais altas e o fundo/tampa da caixa
ESPESSURA = 1.6
FOLGA_PLUGUE = 0.0      # os plugues entram pela borda do andar de baixo: nada do andar de cima passa da borda


def refs_de_cima(blocos_fn, tabela):
    """Peças do andar de cima: os blocos de ANDAR_DE_CIMA. Os conectores do chicote ficam todos no andar de baixo, numa
    placa só (as placas podem ficar bem próximas e nenhum plugue fica do outro lado)."""
    cima = {r if isinstance(r, str) else r[0] for _, col in blocos_fn() for linha in col for t, _, rs in linha
            if t in ANDAR_DE_CIMA for r in rs} | set(getattr(tabela, "sobem", ()))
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
    for j in conectores if CONECTORES_EM_CIMA else ():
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
    tabela.append(dict(ref=refs[0], lib=simbolo, valor=f"Barra de pinos torneada 2×{colunas} 2,54 mm (interligação, andar de baixo)",
                       x=0, y=0, pinos=dict(mapa), fp="", placa=True, andar="baixo"))
    tabela.append(dict(ref=refs[1], lib=simbolo, valor=f"Barra torneada fêmea 2×{colunas} 2,54 mm (interligação, andar de cima)",
                       x=0, y=0, pinos=dict(mapa), fp="", placa=True, andar="cima"))
    OFICIAIS[f"PinHeader_2x{colunas:02d}_P2.54mm_Vertical"] = "Connector_PinHeader_2.54mm"
    OFICIAIS[f"PinSocket_2x{colunas:02d}_P2.54mm_Vertical"] = "Connector_PinSocket_2.54mm"


def footprint_interligacao(c):
    colunas = int(c["lib"].split("_02x")[1][:2])
    return f"{'PinHeader' if c['andar'] == 'baixo' else 'PinSocket'}_2x{colunas:02d}_P2.54mm_Vertical"


class SemDisposicao(Exception):
    """Nenhuma disposição das peças cabe no lado máximo com esta folga."""


ALCANCE_FURO = 30.0     # mm: nenhum ponto da placa a mais disto do apoio mais próximo (canto em balanço vibra)
FUROS_MIN, FUROS_MAX = 4, 7


def escolher_furos(c, livre, R, limite=100.0, bloqueio=(), aceitar=None):
    """Furos de fixação da placa de um andar: os pontos livres que deixam o ponto da placa mais longe de um apoio o mais
    perto possível (problema dos k centros), sem canto em balanço nem placa manca. Começa com FUROS_MIN e acrescenta
    furos enquanto algum ponto ficar a mais de ALCANCE_FURO (até FUROS_MAX). Onde não há lugar livre (canto cheio de
    peças), a placa pode crescer uma faixa até `limite` mm de lado, fora das áreas de `bloqueio` (frente dos conectores,
    onde entra o plugue); cada mm a mais pesa no custo. aceitar(furos, contorno) -> (ok, nota, ventre): critério de
    parada (1º modo de vibração acima do alvo, pelo CalculiX) e o ponto que mais se move; com ele, cada furo a mais vai
    para o lugar livre mais perto do ventre do modo (sobe mais a frequência que o critério geométrico). Fica o menor
    número de furos aceito, senão o de maior nota. Devolve (furos, contorno)."""
    import numpy as np
    x0, y0, x1, y1 = c
    folga_x, folga_y = max(0.0, limite - (x1 - x0)), max(0.0, limite - (y1 - y0))
    m = R + 0.3
    fora = lambda x, y: any(a_ <= x <= c_ and b_ <= y <= d_ for a_, b_, c_, d_ in bloqueio)
    cand = []
    for x in np.arange(x0 - folga_x + m, x1 + folga_x - m + 1e-6, 1.0):
        for y in np.arange(y0 + m, y1 + folga_y - m + 1e-6, 1.0):     # a borda de cima (y0) fica fixa
            dentro = x0 + m <= x <= x1 - m and y0 + m <= y <= y1 - m
            if (dentro and livre(x, y)) or (not dentro and not fora(x, y) and livre(x, y)):
                cand.append((x, y))
    cand = np.array(cand)
    if len(cand) == 0:
        return [], list(c)
    amostra = np.array([(x, y) for x in np.linspace(x0, x1, 40) for y in np.linspace(y0, y1, 40)])
    dist = np.hypot(amostra[:, None, 0] - cand[None, :, 0], amostra[:, None, 1] - cand[None, :, 1])   # amostra × cand
    afast = np.hypot(cand[:, None, 0] - cand[None, :, 0], cand[:, None, 1] - cand[None, :, 1])
    cresce = np.maximum.reduce([np.maximum(0, x0 - (cand[:, 0] - m)), np.maximum(0, cand[:, 0] + m - x1),
                                np.maximum(0, cand[:, 1] + m - y1)])

    def contorno(sel):
        xs, ys = cand[sel, 0], cand[sel, 1]
        return [float(min(x0, xs.min() - m)), float(y0), float(max(x1, xs.max() + m)), float(max(y1, ys.max() + m))]

    def custo(sel):
        d = dist[:, sel].min(axis=1)
        k = contorno(sel)
        area = (k[2] - k[0]) * (k[3] - k[1]) - (x1 - x0) * (y1 - y0)
        if k[2] - k[0] > limite + 1e-6 or k[3] - k[1] > limite + 1e-6:
            return 1e9
        return d.max() + 0.01 * d.mean() + 0.02 * area

    melhor, ventre = None, None
    for n in range(FUROS_MIN, FUROS_MAX + 1):
        if ventre is not None and melhor is not None:  # furo a mais no ventre do 1º modo, mantendo os anteriores
            ant = list(melhor[1])
            ok_ = [k for k in range(len(cand)) if all(afast[k, s] >= 12 for s in ant) and custo(ant + [k]) < 1e8]
            if not ok_:
                break
            sel = ant + [min(ok_, key=lambda k: math.hypot(cand[k, 0] - ventre[0], cand[k, 1] - ventre[1]) + 2 * cresce[k])]
            alcance = dist[:, sel].min(axis=1).max()
            ok, nota, ventre = aceitar([(float(cand[i, 0]), float(cand[i, 1])) for i in sel], contorno(sel))
            print(f"    {len(sel)} furos: alcance {alcance:.0f} mm, {nota:.0f}")
            if nota > melhor[2]:
                melhor = (alcance, sel, nota)
            if ok:
                break
            continue
        # início: o mais perto do canto de baixo à esquerda, depois sempre o ponto mais desamparado
        sel = [int(np.argmin(np.hypot(cand[:, 0] - x0, cand[:, 1] - y1) + 5 * cresce))]
        while len(sel) < n:
            d = dist[:, sel].min(axis=1)
            alvo = amostra[int(np.argmax(d))]
            ok = [k for k in range(len(cand)) if all(afast[k, s] >= 15 for s in sel)]
            if not ok:
                break
            sel.append(min(ok, key=lambda k: math.hypot(cand[k, 0] - alvo[0], cand[k, 1] - alvo[1]) + 2 * cresce[k]))
        # melhoria local: troca cada furo pelo candidato que mais baixa o custo (furos a 15 mm ou mais entre si)
        atual = custo(sel)
        for _ in range(6):
            mudou = False
            for i in range(len(sel)):
                outros = sel[:i] + sel[i + 1:]
                for k in range(len(cand)):
                    if all(afast[k, s] >= 15 for s in outros):
                        c_ = custo(outros + [k])
                        if c_ < atual - 1e-3:
                            sel, atual, mudou = outros + [k], c_, True
                            outros = sel[:i] + sel[i + 1:]
            if not mudou:
                break
        alcance = dist[:, sel].min(axis=1).max()
        if aceitar is not None:
            ok, nota, ventre = aceitar([(float(cand[i, 0]), float(cand[i, 1])) for i in sel], contorno(sel))
            print(f"    {len(sel)} furos: alcance {alcance:.0f} mm, {nota:.0f}")
            if melhor is None or nota > melhor[2]:
                melhor = (alcance, sel, nota)
            if ok:
                melhor = (alcance, sel, nota)
                break
            continue
        if melhor is None or alcance < melhor[0] - 2.0:
            melhor = (alcance, sel, 0.0)
        if alcance <= ALCANCE_FURO:
            break
    alcance, sel, _ = melhor
    k = contorno(sel)
    print(f"  furos de fixação: {len(sel)}, nenhum ponto a mais de {alcance:.0f} mm de um apoio; placa "
          f"{k[2] - k[0]:.1f} × {k[3] - k[1]:.1f} mm")
    return [(float(cand[i, 0]), float(cand[i, 1])) for i in sel], k


class Placa:
    """Uma caixa do projeto: tabela de componentes, esquema (para os nomes das redes), blocos e arquivos de saída.
    A caixa tem dois andares (andares()), cada um com a sua placa."""

    def __init__(self, nome, pasta, tabela, raiz, folha, blocos, gnd, titulo, principal, potencia, folha_nome, sch=None,
                 radio=False, folha_arq=None, chanfro=0.0, um_andar=False):
        self.nome, self.pasta, self.tabela, self.raiz, self.folha = nome, pasta, tabela, raiz, folha
        self.blocos, self.gnd, self.titulo = blocos, gnd, titulo
        self.principal, self.potencia = principal, potencia        # redes de trilha larga (1,5 mm e 1,0 mm)
        self.prefixo = f"/{folha_nome}/"                           # redes locais da folha da placa
        self.sch = sch or os.path.join(pasta, nome + ".kicad_sch")   # esquema do projeto (nomes das redes)
        self.folha_arq = folha_arq                                 # arquivo da folha desta caixa no projeto
        self.radio = radio      # Bluetooth ligado nesta caixa: área livre embaixo da antena da ESP32
        self.chanfro = chanfro  # cantos do andar de baixo chanfrados (mm), para a caixa 1590BB2
        self.um_andar = um_andar  # caixa de uma placa só (peças numa face, conectores na borda): sem andar de cima

    def lados(self):
        """As duas metades da disposição: peças da face de baixo (potência e conectores) e da de cima (lógica)."""
        return Andar(self, "baixo"), Andar(self, "cima")

    def andares(self):
        """As placas fabricadas: duas (andares) ou uma só, com as duas metades nas duas faces (ANDARES = 1)."""
        if self.um_andar:
            return (Andar(self, "baixo"),)
        return self.lados() if ANDARES == 2 else (Andar(self, "unica"),)


class Andar:
    """Uma das duas placas de uma caixa (mesmas redes e regras da caixa, só as peças daquele andar)."""

    def __init__(self, caixa, qual):
        self.caixa, self.qual = caixa, qual
        cima = refs_de_cima(caixa.blocos, caixa.tabela)
        self.refs = {c["ref"] for c in caixa.tabela if not c["ref"].startswith("#")
                     and (qual == "unica" or (c.get("andar") == qual if c.get("andar") else (c["ref"] in cima) == (qual == "cima")))}
        self.tabela = [c for c in caixa.tabela if c["ref"] in self.refs]
        self.nome = f"{caixa.nome}-{qual}"
        self.titulo = f"{caixa.titulo}, " + ("placa única (duas faces)" if qual == "unica" else
                                             "placa (um andar)" if caixa.um_andar else f"andar de {qual}")
        self.pasta, self.sch, self.prefixo = caixa.pasta, caixa.sch, caixa.prefixo
        self.principal, self.potencia = caixa.principal, caixa.potencia
        self.pcb = os.path.join(caixa.pasta, self.nome + ".kicad_pcb")
        self.saida = os.path.join(caixa.pasta, "fabricacao", qual)

    def __getattr__(self, nome):
        """Ajustes da caixa (pre_potencia, pre_todas, folgas…) valem para cada andar: sem isto, getattr(andar, ...)
        caía no padrão e a placa de 2 camadas nunca pré-roteava a potência."""
        if nome == "caixa":
            raise AttributeError(nome)
        return getattr(self.caixa, nome)


TRASEIRA = Placa("agrale", AQUI, g.PCB, g.U("raiz"), g.U("folha-pcb"), blocos, ("J3", "2"), "Caixa",
                 principal=["BAT+"],
                 potencia=["ACC", "SETA_E", "SETA_D", "LUZ_FREIO", "COOLER", "BUZINA", "FAROL_BAIXO", "FAROL_ALTO"],
                 folha_nome="Caixa traseira (PCB)", folha_arq="caixa-traseira.kicad_sch", um_andar=False)
# 2026-12-06: dois andares. A placa única de 1 oz não fechou (com toda a potência pré-roteada: 5 sem rota, 3 violações,
# BAT+ a +41 °C); embaixo conectores, chaves e BAT+ (trilhas largas), em cima a lógica, pela barra de interligação
# placa simples (uma placa, sem microcontrolador): tenta 2 camadas e só passa a 4 se não fechar
TRASEIRA.fases_camadas = ((2,), (4,))  # dois andares: cada placa tem mais espaço; 2 camadas pode fechar
_fases_placa_unica = ((4,),)       # 2 camadas nunca fechou (2026-12-06, mesmo com a potência pré-roteada: no melhor caso
                                       # 3 sem rota e 4 violações); a fase de 2 custava ~1 h por rodada
TRASEIRA.folgas = (1.0, 1.2, 1.35, 1.5, 1.65, 1.75)  # da menor para a maior: entre as que fecham, fica a primeira (placa menor)
TRASEIRA.conectores_um_lado = True   # 2026-12-08: os plugues ficam dentro da caixa; numa borda só a caixa encolhe ~30 mm
TRASEIRA.pre_potencia = True    # BAT+ (até 25 A) e saídas largas traçadas antes do Freerouting, também em 2 camadas
# 2026-12-08: tentativa de caber na Hammond 1590BB2 (por dentro ~113 × 87 × 33,5 mm) com os plugues dentro (~25 mm) e
# borracha nas paredes: placa até 107 × 59 mm. Só a folga 1.0 coube (102 × 57 mm) e não fechou: 14–16 violações no
# andar de baixo, BAT+ +43 °C e ventoinha +39 °C em 1 oz. Fica a v2 (96 × 75 mm), que cabe na Hammond de 120 × 120 × 38
# com os plugues dentro, ou na 1590BB2 com os conectores passando pela parede. Para tentar outra caixa:
# TRASEIRA.caixa_max = (largura ao longo dos conectores, profundidade) em mm
TRASEIRA.folga_baixo = 3.0     # 2026-12-10: 3,0 com o quadro (andar de baixo 90,7 × 82,5, de cima 75 × 82,5 dentro dele;
                                # com 2,5 o de cima passava do de baixo e SETA/ACC não chegavam ao J1). Antes 2,5: dois andares: o de baixo só tem 37 peças; espaçar as chaves deixa lugar para o cobre
                                # largo do BAT+ e das saídas (com a folga normal o BAT+ saía em 1,5 mm e passava de +100 °C)
TRASEIRA.plano_potencia = "BAT+"   # 4 camadas: In2 inteira de BAT+ na placa do J3 (o Freerouting não usa a In2 nela)
TRASEIRA.pre_largura_max = 6.0   # andar de baixo espaçado: o BAT+ (25 A) cabe mais largo que os 4 mm padrão
TRASEIRA.cima_proprio = True     # True: andar de cima com contorno próprio (sem a reserva do antigo módulo), dentro do de
                                  # baixo. 2026-12-09: só fica menor (89 × 58) com 4 furos novos no andar de baixo, e aí a rota
                                  # dele não fechou em 2 camadas (faltou 1 ligação); desligado até decidir
TRASEIRA.furos_novos_baixo = False  # 2026-12-10: com furos novos embaixo as saídas SETA/ACC não chegavam ao J1. Com cima_proprio: o andar de cima pode pedir furos novos ao de baixo (False: só os que ele tem)
TRASEIRA.largura_min = 0     # largura mínima do andar de baixo (2026-12-13: 94,5 na versão sem a escada, que encolhia
                              # o andar de cima e puxava o de baixo para ~85 mm; com a escada não precisa)
TRASEIRA.rota_fixa = (1.0, 1, 2, "completa")   # 2026-12-10: farol pelo estator, ventoinha nova e R18 do 5 V: rota completa só da disposição 2 (com os PTCs F2–F4 embaixo sobravam 6 sem rota)
                                  # rota rápida do cache conferida pelo DRC (sem erro, 0 pads sem ligação)
TRASEIRA.quadro = True           # 2026-12-10: placas num quadro impresso dentro da caixa (sem furo na caixa): furos só perto
                                  # dos cantos, borda apertada em borracha (faixa sem peça) e poste do quadro no ventre do
                                  # andar de baixo no lugar dos furos a mais (vibracao.MONTAGEM = "quadro")
TRASEIRA.vibracao_baixo = False  # (com o quadro, o poste faz o papel destes furos) furos a mais no andar de baixo até 800 Hz; de preferência numa faixa fora das bordas sem
                                  # conector (dentro da placa, 6–7 furos davam 566–785 Hz e a rota deixava de fechar em 2 camadas)
TRASEIRA.pre_gnd = [("J3.2", "D1.2|C1.2|C4.2", 3.0)]   # 2026-12-10: GND da bateria até o TVS ou um capacitor da
                                  # entrada antes da potência (senão as saídas largas cercavam o J3.2)
TRASEIRA.pre_extra = [("BAT+", "J3.1", f"C{k}.1", 2.0) for k in (1, 2, 3, 4)]   # 2026-12-10: desacoplamento do BAT+
                                  # ligado ao tronco antes das saídas (o C1.1 ficava cercado)
TRASEIRA.pre_extra += [("SETA_E", "U2", "J1.6", 1.7), ("SETA_E", "J1.6", "J1.3", 0.85),   # 2026-12-10: as setas também
                       ("SETA_D", "U2", "J1.7", 1.7), ("SETA_D", "J1.7", "J1.4", 0.85)]   # (com as placas de 94 × 74 o
                                  # Freerouting deixava a SETA_E sem rota: 50 mm de 1,5 mm pela região mais cheia)
TRASEIRA.pre_todas = True       # 1 oz: faróis e ventoinha também pré-roteados (o Freerouting deixava a ventoinha sem rota)
g.PCB.sobem = set()
if ANDARES == 2 and not TRASEIRA.um_andar:
    interligar(g.PCB, blocos)      # barra de pinos J90/J91 entre os andares


def _flip(item, eixo_x):
    item.Flip(pcbnew.VECTOR2I(pcbnew.FromMM(eixo_x), 0), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)


ESCOLHAS = 3            # disposições candidatas por espaçamento que o roteamento experimenta (rota rápida em cada)


def gerar(P=TRASEIRA, folga=1.2, escolha=0):
    """Disposição das duas placas da caixa (sem trilhas): grava <caixa>-baixo.kicad_pcb e <caixa>-cima.kicad_pcb.
    escolha: qual das disposições candidatas usar (0 = a de menor comprimento ponderado das ligações; ver custo_fios)."""
    preparar_biblioteca()
    import vibracao
    vibracao.MONTAGEM = "quadro" if getattr(P, "quadro", False) else "furos"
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
    baixo, cima = P.lados()
    por_ref = {c["ref"]: c for c in P.tabela if not c["ref"].startswith("#")}

    nets_unica = {}

    def montar(A, board=None):
        """Placa com as peças de A; na placa única (ANDARES = 1) as duas metades vão para a mesma placa."""
        nets = nets_unica if board is not None or ANDARES == 1 else {}
        board = board or pcbnew.BOARD()
        board.SetCopperLayerCount(CAMADAS)
        fps = {}
        for c in A.tabela:
            ref = c["ref"]
            nome = c["fp"].split(":")[1]
            fp = carregar_fp(nome)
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
    Bc, fc = montar(cima, Bb if ANDARES == 1 else None)
    so_baixo = not fc                     # caixa de um andar: nada no de cima
    dois = ANDARES == 2 and not so_baixo
    fps = {**fb, **fc}
    J90 = next((r for r in fb if por_ref[r].get("andar")), None)     # sem interligação na placa única
    J91 = next((r for r in fc if por_ref[r].get("andar")), None)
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
        """Bloco com a largura de menor área (proporção até 3:1) e, em "variantes", outros formatos de área parecida
        (mais largo e baixo ou mais estreito e alto), para o encaixe escolher o que preenche melhor."""
        minw = max(medir(*(r if isinstance(r, tuple) else (r, 0)))[0] for r in rs)
        formas = {}
        for k in range(60):
            itens, w, h, _ = prateleiras(rs, minw + 1.0 * k)
            W, H = max(w + 2, len(titulo) * 0.9 + 2), h + TITULO + 1
            if max(W / H, H / W) <= 3:
                formas.setdefault(round(H, 1), (W * H, W, H, itens))
        assert formas, titulo
        menor = min(f[0] for f in formas.values())
        boas = sorted((f for f in formas.values() if f[0] <= 1.3 * menor), key=lambda f: f[1])
        boas = [boas[i] for i in sorted({round(j * (len(boas) - 1) / 4) for j in range(5)})]
        variantes = [dict(titulo=titulo, w=W, h=H, itens=[(r, a, x + 1, y + TITULO) for r, a, x, y in itens])
                     for _, W, H, itens in boas]
        principal = min(variantes, key=lambda v: v["w"] * v["h"])
        return dict(principal, variantes=variantes)

    def bloco_conectores(titulo, rs, lado, furo=False):
        """Alinha as bocas dos conectores ao perímetro, com espaço para puxar os plugues. furo: numa coluna lateral com
        dois ou mais conectores, deixa a vaga de um furo de fixação no meio (apoio junto dos plugues)."""
        if not rs:
            return None
        horizontal = lado == "B"
        med = []
        for r in rs:
            conector = footprint_de(por_ref[r]).startswith(("MiniFit", "MicroFit", "MegaFit"))
            ang = {"E": 90, "D": 270, "B": 180}[lado] if conector else 0
            w, h, cx, cy = medir(r, ang)
            med.append((r, ang, w, h, cx, cy))
        larg, alt = max(m[2] for m in med), max(m[3] for m in med)
        itens, cursor, furos_b = [], 0.0, []
        meio = (len(med) // 2 if len(med) >= 2 else len(med)) if furo else None   # vaga do furo entre os conectores
        for n_, (r, ang, w, h, cx, cy) in enumerate(med):
            if n_ == meio:
                if horizontal:
                    furos_b.append((1 + cursor + LADO_FURO / 2, TITULO + alt - LADO_FURO / 2))
                else:
                    furos_b.append((1 + larg / 2, TITULO + cursor + LADO_FURO / 2))
                cursor += LADO_FURO + GAP
            if horizontal:
                itens.append((r, ang, 1 + cursor + cx, TITULO + alt - h + cy))
                cursor += w + GAP
            else:
                x = larg - w if lado == "D" else 0.0
                itens.append((r, ang, 1 + x + cx, TITULO + cursor + cy))
                cursor += h + GAP
        if meio is not None and meio >= len(med):          # conector sozinho: a vaga vem depois dele
            if horizontal:
                furos_b.append((1 + cursor + LADO_FURO / 2, TITULO + alt - LADO_FURO / 2))
            else:
                furos_b.append((1 + larg / 2, TITULO + cursor + LADO_FURO / 2))
            cursor += LADO_FURO + GAP
        W = cursor - GAP if horizontal else larg
        H = alt if horizontal else cursor - GAP
        return dict(titulo=titulo, w=W + 2, h=H + TITULO + 1, itens=itens, furos=furos_b)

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
        formas = []
        for k in range(40):
            wr = 12.0 + 2.0 * k
            dentro, _, hd, sobra = prateleiras(outros, wr, hmax=max(0.0, fim_m - yr))
            fora, wf, hf, _ = prateleiras(sobra, xr - 1 + wr)
            W = xr + wr + 1
            H = max(fim_m, yr + hd) + (GAP + hf if sobra else 0) + 1
            formas.append((W * H, W, H, dentro, fora, max(fim_m, yr + hd)))
        # e o formato estreito: só o módulo na largura, as demais peças embaixo dele
        fora, wf, hf, _ = prateleiras(outros, max(wm, 12.0))
        formas.append(((1 + max(wm, wf) + 1) * (fim_m + GAP + hf + 1), 1 + max(wm, wf) + 1, fim_m + GAP + hf + 1, [], fora, fim_m))
        menor = min(f_[0] for f_ in formas)
        boas = sorted({round(f_[1]): f_ for f_ in formas if f_[0] <= 1.5 * menor}.values(), key=lambda f_: f_[1])
        boas = [boas[i] for i in sorted({round(j * (len(boas) - 1) / 4) for j in range(5)})]
        variantes = []
        for _, W, H, dentro, fora, ybase in boas:
            its = itens + [(r, a, xr + x, yr + y) for r, a, x, y in dentro]
            its += [(r, a, 1 + x, ybase + GAP + y) for r, a, x, y in fora]
            variantes.append(dict(titulo=titulo, w=W, h=H, itens=its, modulo=True))
        principal = min(variantes, key=lambda v: v["w"] * v["h"])
        return dict(principal, variantes=variantes)

    def encaixe(bls, W, ceu, obst):
        """Como skyline, mas com obstáculos soltos no meio da placa (x0, y0, x1, y1): cada bloco vai para o ponto
        livre mais alto (e mais à esquerda) que não encosta em nada já colocado."""
        G_ = 1.5
        rects = [(x_, 0.0, x_ + w_, yl) for x_, w_, yl in ceu if yl > 1e-6] + [(a_ - G_, b_ - G_, c_ + G_, d_ + G_) for a_, b_, c_, d_ in obst]
        pos = []
        for b0 in bls:
            melhor = None
            for b in b0.get("variantes", [b0]):
                xs = {0.0} | {r[2] for r in rects} | {r[0] - b["w"] for r in rects}
                ys = {0.0} | {r[3] for r in rects}
                for x in xs:
                    if x < -1e-6 or x + b["w"] > W + 1e-6:
                        continue
                    for y in sorted(ys):
                        if all(x + b["w"] <= r[0] + 1e-6 or x >= r[2] - 1e-6 or y + b["h"] <= r[1] + 1e-6 or y >= r[3] - 1e-6
                               for r in rects):
                            chave = (round(y + b["h"], 3), round(y, 3), x)
                            if melhor is None or chave < melhor[0]:
                                melhor = (chave, x, y, b)
                            break
            if melhor is None:
                return None
            _, x, y, b = melhor
            pos.append((b, x, y))
            rects.append((x, y, x + b["w"], y + b["h"] + G_))
        return pos, max([y + b["h"] for b, x, y in pos] + [0.0])

    def skyline(bls, W, ceu=None):
        """Encaixa os blocos (ordem dada) na largura W, sempre no ponto mais alto livre (estilo Tetris).
        ceu: perfil inicial [(x, largura, y livre)] (áreas já ocupadas junto da borda de cima)."""
        ceu, pos = sorted(ceu or [(0.0, W, 0.0)]), []
        for b0 in bls:
            melhor = None
            for b in b0.get("variantes", [b0]):    # cada formato do bloco, no lugar que deixa o topo mais baixo
                for sx, _, _ in ceu:
                    if sx + b["w"] > W + 1e-6:
                        continue
                    y = max(sy for x_, w_, sy in ceu if x_ < sx + b["w"] - 1e-6 and x_ + w_ > sx + 1e-6)
                    chave = (round(y + b["h"], 3), round(y, 3), sx) if not b0.get("modulo") else (round(y, 3), sx)
                    if melhor is None or chave < melhor[0]:
                        melhor = (chave, sx, y, b)
            if melhor is None:
                return None
            _, x, y, b = melhor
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
                nome_r = lambda r: r if not isinstance(r, tuple) else r[0]
                partes = {"cima": [r for r in rs if nome_r(r) in fc], "baixo": [r for r in rs if nome_r(r) in fb]}
                principal_f = max(partes, key=lambda f_: len(partes[f_]))
                for f_, rs_f in partes.items():         # um bloco pode ficar dividido entre os andares
                    if not rs_f:
                        continue
                    t_f = t if f_ == principal_f else (t + " (entrada)")
                    tem_modulo = any(por_ref[nome_r(r)]["lib"].startswith("RF_Module:ESP32") for r in rs_f)
                    GAP = folga * (getattr(P, "folga_baixo", 1.0) if f_ == "baixo" else 1.0)   # potência mais espaçada
                    blocos_and[f_].append(bloco_modulo(t_f, rs_f) if tem_modulo else bloco(t_f, rs_f))
                    GAP = folga
    blocos_and["baixo"].sort(key=lambda b: -b["h"])
    blocos_and["cima"].sort(key=lambda b: (not b.get("modulo"), -b["h"]))     # o módulo primeiro: fica na borda de cima
    ordens = {f: [sorted(bs, key=lambda b: (not b.get("modulo"), ch(b))) for ch in
                  (lambda b: -b["h"], lambda b: -b["w"] * b["h"], lambda b: -b["w"])] for f, bs in blocos_and.items()}
    # interligação deitada (pinos ao longo da largura) na borda de cima, logo depois do módulo no andar de cima; no andar
    # de baixo (montado visto por baixo e depois espelhado) a mesma área fica livre
    wi, hi, cxi, cyi = medir(J90, 90) if J90 else (0.0, 0.0, 0.0, 0.0)
    wo, ho = wi + 2, hi + 2 + GAP                      # área ocupada pela interligação
    hh = hi + 2
    LADO_FURO = 2 * 4.0 + 0.6                          # vaga de um furo M3 com o espaçador (raio livre de 4 mm)

    def distribuicoes(rs, furo):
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
                    if getattr(P, "conectores_um_lado", False) and (esq or dir_):
                        continue          # todos os conectores numa borda só: a caixa só precisa de folga para os plugues ali
                    if chave in vistas:
                        continue
                    vistas.add(chave)
                    yield (bloco_conectores("CHICOTE", esq, "E", furo), bloco_conectores("CHICOTE", dir_, "D", furo),
                           bloco_conectores("CHICOTE", list(baixo_rs), "B", furo))
    opcoes = {f: list(distribuicoes(con[f], f == "baixo")) for f in con}

    def andar(f, Wt, hx=None, furos_topo=None, obst=(), reserva=True):
        """Disposições do andar f na largura Wt, da mais baixa para a mais alta: [(altura, disposição)].
        Encaixe na largura toda: as colunas de conectores das laterais, a interligação e (em cima) o módulo entram como
        obstáculos presos à borda de cima, então os blocos podem descer por baixo de uma coluna curta; a fileira de
        conectores de baixo desliza até onde o perfil dos blocos deixa a placa mais baixa.
        reserva=False (placa simples, andar de cima já com tamanho próprio): sem a reserva no alto do primeiro bloco."""
        res = []
        G = 1.5
        cands = []
        for e, d, bb in opcoes[f]:
            if bb and bb["w"] > Wt:
                continue
            if f == "baixo" and hx is None:                # interligação logo depois da coluna da esquerda ou logo antes
                for hb_ in ((e["w"] + G) if e else 0.0, Wt - ((d["w"] + G) if d else 0.0) - wo):   # da direita
                    for xb_ in (hb_, hb_ + wo - LADO_FURO):                 # furo embaixo de uma das pontas
                        cands.append((e, d, bb, hb_, xb_, None))
            elif f == "cima" and not reserva and not blocos_and["cima"][0].get("modulo"):
                cands.append((e, d, bb, None, None, None))
            elif f == "cima":
                for mv in blocos_and["cima"][0]["variantes"]:              # formatos do bloco do módulo
                    cands.append((e, d, bb, None, None, mv))
            else:
                cands.append((e, d, bb, None, None, None))
        for e, d, bb, hb_c, xb_c, mod_v in cands:
            fixos = []                                     # (x0, x1, y livre abaixo), presos à borda de cima
            if e:
                fixos.append((0.0, e["w"], e["h"] + G))
            if d:
                fixos.append((Wt - d["w"], Wt, d["h"] + G))
            blocos_f, pos0 = blocos_and[f], []
            # um furo de fixação reservado logo abaixo de uma ponta da interligação (sem ele os furos ficavam todos
            # embaixo e a borda de cima das placas ficava em balanço); os outros são procurados depois
            if f == "cima" and mod_v is None:              # sem reserva: só a interligação e o furo do andar de baixo
                hx_f, ft = hx, furos_topo
                hb, xb = hx, ft[0]
            elif f == "cima":                              # interligação e furo onde o andar de baixo pôs; módulo ao lado
                mod = mod_v
                hx_f, ft = hx, furos_topo
                hb, xb = hx, ft[0]
                if hb >= mod["w"] + G:
                    mx = 0.0                               # cabe à esquerda
                else:
                    mx = hb + wo + G                       # vai para a direita
                fixos.append((mx, mx + mod["w"], mod["h"] + G))
                if mod.get("modulo"):
                    pos0.append((mod, mx, 0.0))
                else:
                    # placa simples (sem ESP32): o primeiro bloco faz só a reserva no alto, como antes, e é encaixado
                    # de novo com os outros. A reserva fica (é ela que dá a disposição que fecha a rota, 2026-12-09);
                    # some só a moldura vazia que aparecia com o nome do bloco
                    pos0.append((dict(mod, itens=[], fantasma=True), mx, 0.0))
                blocos_f = blocos_f[1:]
            elif hx is None:                               # andar de baixo escolhe (visto por baixo)
                hb, xb = hb_c, xb_c
                hx_f = Wt - hb - wo                        # posições vistas por cima
                ft = [Wt - xb - LADO_FURO]
            else:
                hx_f, ft = hx, furos_topo
                hb = Wt - hx - wo                          # visto por baixo
                xb = Wt - ft[0] - LADO_FURO
            if xb > hb + 1e-6:
                fixos.append((hb, xb, ho))
            fixos.append((xb, xb + LADO_FURO, hh + LADO_FURO + G))
            if hb + wo > xb + LADO_FURO + 1e-6:
                fixos.append((xb + LADO_FURO, hb + wo, ho))
            fixos.sort()
            if any(x0_ < -1e-6 or x1_ > Wt + 1e-6 for x0_, x1_, _ in fixos) or \
                    any(a1 > b0 + 1e-6 for (_, a1, _), (b0, _, _) in zip(fixos, fixos[1:])):
                continue                                   # obstáculos se sobrepõem ou saem da placa
            ceu, x = [], 0.0
            for x0, x1, yl in fixos:
                if x0 > x + 1e-6:
                    ceu.append((x, x0 - x, 0.0))
                ceu.append((x0, x1 - x0, yl))
                x = x1
            if x < Wt - 1e-6:
                ceu.append((x, Wt - x, 0.0))
            r = None
            for ordem in ordens[f]:                        # algumas ordens de encaixe; fica a mais baixa
                ordem = [b_ for b_ in ordem if not b_.get("modulo")] if f == "cima" else ordem
                ri = encaixe(ordem, Wt, ceu, obst) if obst else skyline(ordem, Wt, ceu)
                if ri and (r is None or ri[1] < r[1] - 1e-6):
                    r = ri
            if not r:
                continue
            pos = pos0 + r[0]
            # perfil de ocupação (fundo de cada coisa presa em cima) ao longo da largura
            caixas = [(x_, x_ + b_["w"], y_ + b_["h"]) for b_, x_, y_ in pos] + [(x0, x1, yl - G) for x0, x1, yl in fixos]
            Hc = max(c[2] for c in caixas)
            L, bx = Hc, None
            if bb:
                melhor_b = None
                for k in range(int(Wt - bb["w"]) + 1):
                    x0 = float(k)
                    fundo = max([c[2] for c in caixas if c[0] < x0 + bb["w"] - 1e-6 and c[1] > x0 + 1e-6] + [0.0])
                    Lb = max(Hc, fundo + GAP + bb["h"])
                    chave = (round(Lb, 2), abs(x0 + bb["w"] / 2 - Wt / 2))
                    if melhor_b is None or chave < melhor_b[0]:
                        melhor_b = (chave, Lb, x0)
                _, L, bx = melhor_b
            res.append((L, dict(e=e, d=d, b=bb, bx=bx, pos=pos, Hc=Hc, hx=hx_f, L=L, W=Wt, furos_topo=ft)))
        res.sort(key=lambda x: x[0])
        return res
    def vagas_de(db, Wt):
        """Vagas de furo do andar de baixo (entre os conectores), vistas por cima: no andar de cima viram obstáculos,
        para cada uma ser furo das duas placas."""
        v = []
        for blk, bx_, by_ in ((db["e"], 0.0, 0.0), (db["d"], (Wt - db["d"]["w"]) if db["d"] else 0.0, 0.0),
                              (db["b"], db["bx"], db["L"] - db["b"]["h"] if db["b"] else 0.0)):
            for hx_, hy_ in (blk or {}).get("furos", []):
                x_, y_ = Wt - (bx_ + hx_), by_ + hy_
                v.append((x_ - 4.0, y_ - 4.0, x_ + 4.0, y_ + 4.0))
        return v
    def furo_passante(ref):
        return any(p_.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) for p_ in fps[ref].Pads())

    def obst_cima(db, Wt):
        """Obstáculos do andar de cima: as vagas de furo e, na placa única, os pads das peças de furo passante da face
        de baixo (conectores etc.), que atravessam a placa."""
        v = vagas_de(db, Wt)
        if ANDARES == 2:
            return v
        lista = list(db["pos"]) + [(blk, bx_, by_) for blk, bx_, by_ in
                                   ((db["e"], 0.0, 0.0), (db["d"], (Wt - db["d"]["w"]) if db["d"] else 0.0, 0.0),
                                    (db["b"], db["bx"], db["L"] - db["b"]["h"] if db["b"] else 0.0)) if blk]
        for blk, bx_, by_ in lista:
            for ref, ang, ix, iy in blk["itens"]:
                if not furo_passante(ref):
                    continue
                fp = fps[ref]
                fp.SetOrientationDegrees(ang)
                pos_ = fp.GetPosition()
                bbs = [p_.GetBoundingBox() for p_ in fp.Pads()]
                dx0 = pcbnew.ToMM(min(b_.GetLeft() for b_ in bbs) - pos_.x); dx1 = pcbnew.ToMM(max(b_.GetRight() for b_ in bbs) - pos_.x)
                dy0 = pcbnew.ToMM(min(b_.GetTop() for b_ in bbs) - pos_.y); dy1 = pcbnew.ToMM(max(b_.GetBottom() for b_ in bbs) - pos_.y)
                X, Y = bx_ + ix, by_ + iy                  # visto por baixo; espelhado em x para a vista de cima
                v.append((Wt - (X + dx1), Y + dy0, Wt - (X + dx0), Y + dy1))
        return v
    # comprimento ponderado das ligações de uma disposição (sem rotear): meio perímetro de cada rede em cada andar,
    # pelo centro das peças; rede dos dois andares vai até a interligação. Peso pela corrente de projeto
    import correntes
    pesos = {r: max(1.0, i) for r, (_, _, i) in correntes.larguras("frente" in P.nome).items()}
    pesos.update({"GND": 0.05, "+5V": 0.3, "+3V3": 0.3})
    redes_ref = {}
    for ref, c in por_ref.items():
        for n in set(v for v in c["pinos"].values() if v):
            redes_ref.setdefault(n, set()).add(ref)

    def custo_fios(Wt_, db_, dc_):
        pos_ = {}
        for f_, d_ in (("baixo", db_), ("cima", dc_)):
            lista = list(d_["pos"])
            if d_["e"]:
                lista.append((d_["e"], 0.0, 0.0))
            if d_["d"]:
                lista.append((d_["d"], d_["W"] - d_["d"]["w"], 0.0))
            if d_["b"]:
                lista.append((d_["b"], d_["bx"], d_["L"] - d_["b"]["h"]))
            for b_, bx_, by_ in lista:
                for ref, _, ix, iy in b_["itens"]:
                    x_ = bx_ + ix
                    pos_[ref] = (f_, (Wt_ - x_) if f_ == "baixo" else x_, by_ + iy)   # tudo visto por cima
        inter = (db_["hx"] + wi / 2 + 1, hi / 2 + 1)
        total = 0.0
        for n, refs in redes_ref.items():
            por_andar = {}
            for r in refs:
                if r in pos_:
                    f_, x_, y_ = pos_[r]
                    por_andar.setdefault(f_, []).append((x_, y_))
            dois_ = len(por_andar) > 1
            for pts in por_andar.values():
                if dois_:
                    pts = pts + [inter]
                if len(pts) > 1:
                    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                    total += pesos.get(n.split("/")[-1], 1.0) * (max(xs) - min(xs) + max(ys) - min(ys))
        return total
    melhor, todas = None, []
    for k in range(60):
        Wt = 30 + 1.5 * k
        if Wt < getattr(P, "largura_min", 0):    # largura mínima do andar de baixo (as trilhas de potência precisam)
            continue
        vistos = set()
        for Lb, db in andar("baixo", Wt):                  # o andar de baixo (conectores) escolhe onde fica a interligação
            chave_h = (db["hx"], tuple(db["furos_topo"]))
            if chave_h in vistos or len(vistos) >= 6:
                continue
            vistos.add(chave_h)
            rc = ([(0.0, dict(e=None, d=None, b=None, bx=None, pos=[], Hc=0.0, hx=db["hx"], L=0.0, W=Wt, furos_topo=db["furos_topo"]))]
                  if so_baixo else andar("cima", Wt, db["hx"], db["furos_topo"], obst_cima(db, Wt)))
            if not rc:
                continue
            Lc, dc = rc[0]
            Ltot = max(Lb, Lc)
            if os.environ.get("DEPURAR_ANDARES"):
                print("  dep", P.nome, Wt, round(Lb, 1), round(Lc, 1))
            cx_ = getattr(P, "caixa_max", None)     # (largura ao longo dos conectores, profundidade) máximas da placa
            if cx_:
                pena = 1e7 if Wt + 4 > cx_[0] or Ltot + 4 > cx_[1] else 0
            else:
                pena = 1e6 if max(Wt / Ltot, Ltot / Wt) > 1.8 else 0
                pena += 1e7 if max(Wt, Ltot) + 4 > LADO_MAX else 0       # a caixa na moto não comporta mais que isso
            custo = Wt * Ltot + pena
            todas.append((custo, Wt, Ltot, db, dc))
            if melhor is None or custo < melhor[0]:
                melhor = (custo, Wt, Ltot, db, dc)
    assert melhor, "nenhuma disposição dos dois andares coube"
    # entre as disposições de área parecida (até 15 % acima da menor), a de menor comprimento ponderado das ligações:
    # o encaixe só olha o tamanho dos blocos e já pôs o pisca entre o J3 e as chaves. Métrica de colocação para
    # roteabilidade (meio perímetro por rede, pesado pela corrente; terra quase sem peso porque vai por plano), como em
    # KiCadRoutingTools/py_placer; o roteamento experimenta as ESCOLHAS primeiras (rota rápida) e fica com a melhor
    lado_ref = max(melhor[1], melhor[2]) + 2.0        # sem crescer o lado maior mais que 2 mm
    boas = sorted(((custo_fios(Wt_, db_, dc_), custo, Wt_, Ltot_, db_, dc_) for custo, Wt_, Ltot_, db_, dc_ in todas
                   if custo <= 1.15 * melhor[0] and custo < 1e6 and max(Wt_, Ltot_) <= lado_ref), key=lambda t: (t[0], t[1]))
    unicas = []
    for t in boas:                         # disposições repetidas (mesmo custo) contam uma vez
        if not unicas or abs(t[0] - unicas[-1][0]) > 1e-6:
            unicas.append(t)
    if not unicas:
        raise SemDisposicao(f"{P.titulo}: nenhuma disposição cabe em {LADO_MAX:.0f} mm com a folga {folga}")
    _, _, Wt, Ltot, disp_b, disp_c = unicas[min(escolha, len(unicas) - 1)]
    print(f"  ({P.titulo}: disposição {min(escolha, len(unicas) - 1) + 1} de {len(unicas)}, comprimento ponderado "
          f"{unicas[min(escolha, len(unicas) - 1)][0]:.0f}; a de menor área teria {custo_fios(*melhor[1:2], *melhor[3:5]):.0f})")
    # o andar de cima pode ficar menor que o de baixo: a menor área que cabe na altura da caixa, com a interligação
    # no mesmo lugar
    for Wu in [Wt - 1.0 * k for k in range(1, int(Wt / 2))] if dois else ():
        for Lu, dc in andar("cima", Wu, disp_c["hx"], disp_c["furos_topo"], vagas_de(disp_b, Wt)):
            if Lu <= Ltot + 1e-6 and Wu * Lu < disp_c["W"] * disp_c["L"] - 1e-6:
                disp_c = dc
    print(f"  ({P.titulo}: {Wt:.0f} × {Ltot:.0f} mm de área útil; conectores embaixo {con['baixo']}, em cima {con['cima']})")
    # ---------------- aplica: andar de baixo é montado visto por baixo e depois espelhado para a face de baixo
    contorno = {"baixo": [], "cima": []}
    furos_col = {"baixo": [], "cima": []}
    colocados = set()
    for f, dsp in (("baixo", disp_b), ("cima", disp_c)):
        lista = list(dsp["pos"])
        if dsp["e"]:
            lista.append((dsp["e"], 0.0, 0.0))
        if dsp["d"]:
            lista.append((dsp["d"], dsp["W"] - dsp["d"]["w"], 0.0))
        if dsp["b"]:
            lista.append((dsp["b"], dsp["bx"], dsp["L"] - dsp["b"]["h"]))
        for b, bx, by in lista:
            for hx_, hy_ in b.get("furos", []):
                furos_col[f].append(((Wt - (bx + hx_)) if f == "baixo" else bx + hx_, by + hy_))
            for ref, ang, ix, iy in b["itens"]:
                fps[ref].SetOrientationDegrees(ang)
                fps[ref].SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(bx + ix), pcbnew.FromMM(by + iy)))
                colocados.add(ref)
            if not b.get("fantasma"):
                contorno[f].append((b["titulo"], bx, by, b["w"], b["h"]))
    contorno_b, contorno_c = contorno["baixo"], contorno["cima"]
    colocados |= {J90, J91} - {None}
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
            t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.9), pcbnew.FromMM(0.9)))
            t.SetTextThickness(pcbnew.FromMM(0.15))
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
            t.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(bx + 1), pcbnew.FromMM(by + 1.0)))   # 1,6 caía na referência da 1ª peça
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
    alvo = {p.GetNumber(): p.GetPosition() for p in fps[J90].Pads()} if J90 else {}
    sq = fps[J91] if J91 else None
    if sq is not None:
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
    # ---------------- contorno de cada andar (rente ao que ele tem, 2 mm de margem) e furos de fixação (os mesmos nos
    # dois: espaçadores), dentro da área comum às duas placas
    def bb_mm(fp):
        """Caixa da peça pelo pátio (courtyard) e pelos pads, recalculados (a caixa guardada pelo KiCad pode ficar
        desatualizada depois de espelhar a peça para a face de baixo)."""
        fp.BuildCourtyardCaches()
        cy = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
        xs, ys = [], []
        if cy.OutlineCount():
            b_ = cy.BBox()
            xs += [b_.GetLeft(), b_.GetRight()]
            ys += [b_.GetTop(), b_.GetBottom()]
        for pd_ in fp.Pads():
            b_ = pd_.GetBoundingBox()
            xs += [b_.GetLeft(), b_.GetRight()]
            ys += [b_.GetTop(), b_.GetBottom()]
        if not xs:
            b_ = fp.GetBoundingBox(False)
            xs, ys = [b_.GetLeft(), b_.GetRight()], [b_.GetTop(), b_.GetBottom()]
        return pcbnew.ToMM(min(xs)), pcbnew.ToMM(min(ys)), pcbnew.ToMM(max(xs)), pcbnew.ToMM(max(ys))
    contornos = {}
    for qual, cont, inter, espelho in (("baixo", contorno_b, J90, True),) + ((("cima", contorno_c, J91, False),) if not so_baixo else ()):
        cx = [(Wt - bx - bw, by, Wt - bx, by + bh) if espelho else (bx, by, bx + bw, by + bh) for _, bx, by, bw, bh in cont]
        if inter:
            cx.append(bb_mm(fps[inter]))
        contornos[qual] = [max(-2.0, min(c[0] for c in cx) - 2), -2.0,
                           min(Wt + 2.0, max(c[2] for c in cx) + 2), min(Ltot + 2.0, max(c[3] for c in cx) + 2)]
    lmin = getattr(P, "largura_min", 0)    # o andar de baixo não estreita abaixo disso (espaço para as trilhas de potência)
    if lmin and contornos["baixo"][2] - contornos["baixo"][0] < lmin - 2.5:
        falta = (lmin - 2.5) - (contornos["baixo"][2] - contornos["baixo"][0])
        contornos["baixo"][0] -= falta / 2
        contornos["baixo"][2] += falta / 2
    if so_baixo:
        contornos["cima"] = list(contornos["baixo"])
    if ANDARES == 1:                       # placa única: o contorno cobre as duas metades
        uniao = [min(c[0] for c in contornos.values()), -2.0, max(c[2] for c in contornos.values()),
                 max(c[3] for c in contornos.values())]
        contornos = {"baixo": list(uniao), "cima": list(uniao)}
    x0 = max(c[0] for c in contornos.values())
    x1 = min(c[2] for c in contornos.values())
    y0 = -2.0
    y1 = min(c[3] for c in contornos.values())
    def bb_furo(fp):
        """Caixa da peça para afastar os furos de fixação: capacitor cerâmico grande (1206 ou maior) com 2 mm a mais,
        porque trinca se a placa flexionar perto dele (aperto do parafuso, vibração)."""
        a_, b_, c_, d_ = bb_mm(fp)
        m = 2.0 if str(fp.GetFPID().GetLibItemName()).startswith(("C_1206", "C_1210", "C_1812")) else 0.0
        return a_ - m, b_ - m, c_ + m, d_ + m
    caixas_de = {"baixo": [bb_furo(fp) for fp in fb.values()], "cima": [bb_furo(fp) for fp in fc.values()]}
    caixas = [bb_furo(fp) for fp in fps.values()]
    if ANDARES == 1:
        caixas_de = {"baixo": caixas, "cima": caixas}
    R = 4.0   # raio livre em volta do furo (espaçador sextavado M3)

    def livre(cx, cy):
        return all(cx + R < a_ or cx - R > c_ or cy + R < b_ or cy - R > d_ for a_, b_, c_, d_ in caixas)
    furos = [(x_ + LADO_FURO / 2, hh + LADO_FURO / 2) for x_ in disp_c["furos_topo"]]   # o reservado junto da interligação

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
    # (um furo já tem vaga reservada junto da interligação; os quatro cantos são procurados)
    for (cx, cy), d1, d2 in pedidos:
        if len(furos) >= 4:                    # quatro colunas de espaçadores bastam
            break
        p = colocar(cx, cy, *d1) or colocar(cx, cy, *d2)
        if p is None:             # sem lugar na borda: o espaço livre mais próximo dentro da placa
            livres = [(abs(px - cx) + abs(py - cy), px, py)
                      for px in [x0 + R + 1.0 * k for k in range(int(x1 - x0 - 2 * R))]
                      for py in [y0 + R + 1.0 * k for k in range(int(y1 - y0 - 2 * R))]
                      if livre(px, py) and all(abs(px - fx) + abs(py - fy) > 25 for fx, fy in furos)]
            if livres:
                _, px, py = min(livres)
                p = (px, py)
        if p is None:             # sem lugar livre: este furo fica de fora (as placas não crescem por causa dele;
            continue              # as vagas entre os conectores garantem os apoios)
        if all(abs(p[0] - fx) + abs(p[1] - fy) >= 20 for fx, fy in furos):
            furos.append(p)
    # onde um andar passa muito da área comum (o de cima é menor), furos só dele nos cantos da sobra: espaçador do fundo
    # da caixa e parafuso por cima
    # vagas entre os conectores do andar de baixo: furo dos dois andares se o de cima também estiver livre ali (e dentro
    # dele); senão só do de baixo (espaçador do fundo e parafuso por cima, antes de encaixar o andar de cima)
    so_de = {"baixo": [], "cima": []}
    cc = contornos["cima"]
    for p_ in furos_col["baixo"]:
        if any(abs(p_[0] - fx) + abs(p_[1] - fy) < 12 for fx, fy in furos + so_de["baixo"]):
            continue
        dentro = cc[0] + R <= p_[0] <= cc[2] - R and cc[1] + R <= p_[1] <= cc[3] - R
        livre_c = all(p_[0] + R < a_ or p_[0] - R > c_ or p_[1] + R < b_ or p_[1] - R > d_ for a_, b_, c_, d_ in caixas_de["cima"])
        (furos if dentro and livre_c else so_de["baixo"]).append(p_)
    # o andar de cima precisa de pelo menos 3 apoios: se faltar, cresce até ~10 mm para alcançar a vaga mais próxima
    while len(furos) < 3:
        cands_ = []
        for p_ in so_de["baixo"]:
            livre_c = all(p_[0] + R < a_ or p_[0] - R > c_ or p_[1] + R < b_ or p_[1] - R > d_ for a_, b_, c_, d_ in caixas_de["cima"])
            novo = [min(cc[0], p_[0] - R - 0.3), cc[1], max(cc[2], p_[0] + R + 0.3), max(cc[3], p_[1] + R + 0.3)]
            cresce = (novo[2] - novo[0]) * (novo[3] - novo[1]) - (cc[2] - cc[0]) * (cc[3] - cc[1])
            if livre_c and max(cc[0] - novo[0], novo[2] - cc[2], novo[3] - cc[3]) <= 10.0:
                cands_.append((cresce, p_, novo))
        cb_ = contornos["baixo"]
        for k in range(int(cc[2] - cc[0] - 2 * R)):          # ou um ponto livre nas duas placas logo abaixo dela
            px = cc[0] + R + k
            for j in range(11):
                py = cc[3] - R - 0.3 + j
                if py + R > cb_[3] or not livre(px, py) or any(abs(px - fx) + abs(py - fy) < 20 for fx, fy in furos):
                    continue
                cands_.append((max(0.0, py + R + 0.3 - cc[3]) * (cc[2] - cc[0]), (px, py), [cc[0], cc[1], cc[2], max(cc[3], py + R + 0.3)]))
                break
        if not cands_:
            break
        _, p_, novo = min(cands_)
        cc[:] = [max(-2.0, novo[0]), novo[1], min(Wt + 2.0, novo[2]), min(Ltot + 2.0, novo[3])]
        if p_ in so_de["baixo"]:
            so_de["baixo"].remove(p_)
        furos.append(p_)
    for qual, c in contornos.items():
        cx_ = [p_ for p_ in caixas_de[qual]]
        def livre_q(px, py):
            return all(px + R < a_ or px - R > c_ or py + R < b_ or py - R > d_ for a_, b_, c_, d_ in cx_)
        cantos = []
        if c[2] - x1 > 12:
            cantos += [(c[2] - m, c[1] + m, -1, 1), (c[2] - m, c[3] - m, -1, -1)]
        if x0 - c[0] > 12:
            cantos += [(c[0] + m, c[1] + m, 1, 1), (c[0] + m, c[3] - m, 1, -1)]
        if c[3] - y1 > 12:
            cantos += [(c[0] + m, c[3] - m, 1, -1), (c[2] - m, c[3] - m, -1, -1)]
        for cx, cy, dx, dy in cantos:
            achou = None
            for k in range(40):
                for px, py in ((cx + dx * k, cy), (cx, cy + dy * k)):
                    if c[0] + R <= px <= c[2] - R and c[1] + R <= py <= c[3] - R and livre_q(px, py) and \
                            all(abs(px - fx) + abs(py - fy) >= 20 for fx, fy in furos + so_de[qual]):
                        achou = (px, py)
                        break
                if achou:
                    break
            if achou:
                so_de[qual].append(achou)
    if dois and getattr(P, "vibracao_baixo", False):
        # dois andares: furos a mais só no andar de baixo (do fundo da caixa à placa de baixo), no ventre do 1º modo,
        # até o modo passar de 2× a maior frequência do motor (vibracao.alvo_hz) ou chegar a FUROS_MAX
        import vibracao
        pecas_b = [vibracao.peca(str(fp.GetFPID().GetLibItemName()), r_, bb_mm(fp)) for r_, fp in fb.items()]
        cb_ = contornos["baixo"]
        while True:
            fs_ = furos + so_de["baixo"]
            fn, ventre = vibracao.primeiro_modo(cb_, fs_, pecas_b, ventre=True)
            print(f"    andar de baixo: {len(fs_)} furos, 1º modo {fn:.0f} Hz")
            if fn >= vibracao.alvo_hz() or len(fs_) >= FUROS_MAX + 1:   # até 8 no andar de baixo
                break
            # candidatos: dentro da placa (onde não há peça) e numa faixa de até 2R fora das bordas sem conector
            # (esquerda, direita, cima): a placa cresce só o necessário e o furo não toma lugar de peça nem de trilha
            ext = 2 * R
            gx = [cb_[0] - ext + R + 0.5 * i for i in range(int((cb_[2] - cb_[0] + 2 * ext - 2 * R) / 0.5) + 1)]
            gy = [cb_[1] - ext + R + 0.5 * j for j in range(int((cb_[3] - cb_[1] + ext - 2 * R) / 0.5) + 1)]
            cands_ = []
            for qx in gx:
                for qy in gy:
                    if qy + R > cb_[3]:
                        continue                       # borda de baixo: conectores
                    novo_c = [min(cb_[0], qx - R), min(cb_[1], qy - R), max(cb_[2], qx + R), cb_[3]]
                    cresce = (novo_c[2] - novo_c[0]) * (novo_c[3] - novo_c[1]) / max(1.0, (cb_[2] - cb_[0])) - (cb_[3] - cb_[1])
                    if max(novo_c[2] - novo_c[0], novo_c[3] - novo_c[1]) > LADO_MAX:
                        continue
                    if getattr(P, "caixa_max", None) and (novo_c[2] - novo_c[0] > P.caixa_max[0]
                                                          or novo_c[3] - novo_c[1] > P.caixa_max[1]):
                        continue                       # a faixa dos furos também precisa caber na caixa
                    if not all(qx + R < a_ or qx - R > c_ or qy + R < b_ or qy - R > d_ for a_, b_, c_, d_ in caixas_de["baixo"]):
                        continue
                    if not all(math.hypot(qx - fx, qy - fy) >= 12 for fx, fy in fs_):
                        continue
                    dentro = novo_c == list(cb_)
                    cands_.append((math.hypot(qx - ventre[0], qy - ventre[1]) + (15 if dentro else 2 * max(0.0, cresce)),
                                   (qx, qy), novo_c))
            if not cands_:
                break
            _, q_, novo_c = min(cands_)
            so_de["baixo"].append(q_)
            cb_[:] = novo_c
            contornos["baixo"] = cb_
        # os furos a mais servem também ao andar de cima onde ele não tem peça: o espaçador passa a sustentar as duas
        # placas e o andar de cima cresce até eles (a caixa já tem esse tamanho por causa do de baixo)
        cc_ = contornos["cima"]
        for q_ in list(so_de["baixo"]):
            if all(q_[0] + R < a_ or q_[0] - R > c_ or q_[1] + R < b_ or q_[1] - R > d_ for a_, b_, c_, d_ in caixas_de["cima"]) \
                    and all(math.hypot(q_[0] - fx, q_[1] - fy) >= 12 for fx, fy in so_de["cima"]):
                so_de["baixo"].remove(q_)
                furos.append(q_)
                cc_[:] = [min(cc_[0], q_[0] - R), min(cc_[1], q_[1] - R), max(cc_[2], q_[0] + R), max(cc_[3], q_[1] + R)]
    if so_baixo:                          # placa de um andar só: apoio distribuído (sem ponto manco nem canto em balanço)
        bloqueio = []                     # frente de cada conector de borda: o plugue entra por ali
        cb0 = contornos["baixo"]
        for fp in fps.values():
            if not str(fp.GetFPID().GetLibItemName()).startswith(("MiniFit", "MicroFit", "MegaFit")):
                continue
            a_, b_, c_, d_ = bb_mm(fp)
            bordas = {"e": a_ - cb0[0], "d": cb0[2] - c_, "c": b_ - cb0[1], "b": cb0[3] - d_}
            lado = min(bordas, key=bordas.get)
            bloqueio.append({"e": (a_ - 40, b_ - R, c_, d_ + R), "d": (a_, b_ - R, c_ + 40, d_ + R),
                             "c": (a_ - R, b_ - 40, c_ + R, d_), "b": (a_ - R, b_, c_ + R, d_ + 40)}[lado])
        import vibracao
        pecas_v = [vibracao.peca(str(fp.GetFPID().GetLibItemName()), fp.GetReference(), bb_mm(fp)) for fp in fps.values()]

        def aceitar(fs, k):               # 1º modo de vibração (CalculiX) acima de 2× a maior frequência do motor
            fn, v = vibracao.primeiro_modo(k, fs, pecas_v, ventre=True)
            return fn >= vibracao.alvo_hz(), fn, v
        furos[:], novo_c = escolher_furos(cb0, livre, R, bloqueio=bloqueio, aceitar=aceitar)
        contornos = {"baixo": list(novo_c), "cima": list(novo_c)}
        so_de = {"baixo": [], "cima": []}
    if dois and getattr(P, "cima_proprio", False):
        # andar de cima com contorno próprio (placa simples). Tudo acima (disposição, furos, contorno do andar de baixo)
        # sai como na v3, com a reserva no alto: o andar de baixo mantém disposição e contorno. Aqui o andar de cima é
        # encaixado de novo sem a reserva, na menor área com um apoio perto de cada canto (furo existente ou novo, que
        # o andar de baixo também ganha) e 1º modo de vibração acima do alvo. Placa compacta não tem lugar livre no
        # meio para um apoio: se faltar, uma vaga de furo (onde o andar de baixo não tem peça, perto do ventre do modo)
        # entra como obstáculo e os blocos são encaixados em volta dela. Furos que ficam fora dele: só do andar de baixo
        import vibracao
        cb_ = contornos["baixo"]
        jx0, jy0, jx1, jy1 = bb_mm(fps[J91]) if J91 else (cb_[0], cb_[1], cb_[0], cb_[1])
        furos0, so_b0 = list(furos), list(so_de["baixo"])
        alvo_v = vibracao.alvo_hz()
        # sem furo novo no andar de baixo (a rota dele está no limite: com 4 furos novos deixou de fechar, 2026-12-09):
        # os apoios do andar de cima são furos que ele já tem, e esses furos entram como vagas no encaixe
        so_existentes = not getattr(P, "furos_novos_baixo", False)
        CUSTO_FURO_NOVO = getattr(P, "custo_furo_novo", 40.0)     # mm² de placa que um furo novo no andar de baixo "vale"

        def area(c):
            return (c[2] - c[0]) * (c[3] - c[1])

        def com(c, f_):
            return [min(c[0], f_[0] - R - 0.3), min(c[1], f_[1] - R - 0.3), max(c[2], f_[0] + R + 0.3), max(c[3], f_[1] + R + 0.3)]

        def livre_em(px, py, caixas_):
            return all(px + R < a_ or px - R > c_ or py + R < b_ or py - R > d_ for a_, b_, c_, d_ in caixas_) \
                and cb_[0] + R <= px <= cb_[2] - R and cb_[1] + R <= py <= cb_[3] - R

        # no quadro impresso o andar de cima pode passar do de baixo (o de baixo cresce depois até conter o de cima):
        # vale a área da união dos dois, e o andar de cima pode sair largo e baixo em vez de estreito e comprido
        # (antes o de baixo crescia 8 mm além dos conectores para conter um andar de cima comprido)
        cresce = bool(getattr(P, "quadro", False))
        def recorta(c):
            if cresce:
                return list(c)
            return [max(c[0], cb_[0]), max(c[1], cb_[1]), min(c[2], cb_[2]), min(c[3], cb_[3])]
        def area_q(c):
            if not cresce:
                return area(c)
            return area([min(c[0], cb_[0]), min(c[1], cb_[1]), max(c[2], cb_[2]), max(c[3], cb_[3])]) + 0.1 * area(c)
        def encaixes(vagas):
            """Encaixes do andar de cima com estas vagas de furo internas: [(custo, disposição, contorno, apoios)]."""
            obst = [(x_ - R - 0.3, y_ - R - 0.3, x_ + R + 0.3, y_ + R + 0.3) for x_, y_ in vagas]
            res = []
            conta = {"total": 0, "comprido": 0, "passa": 0, "apoios": 0}
            for Wu in [Wt - 1.0 * k for k in range(0, int(Wt / 2))]:
                # a interligação (e o furo junto dela) fica onde está, na direita: a placa estreita pela esquerda
                # (antes estreitava pela direita, a interligação saía da placa e só a largura toda servia)
                dx = Wt - Wu
                obst_d = [(a_ - dx, b_, c_ - dx, d_) for a_, b_, c_, d_ in obst]
                for Lu, dc0 in andar("cima", Wu, disp_c["hx"] - dx, [f_ - dx for f_ in disp_c["furos_topo"]], obst_d, reserva=False):
                    dc = dict(dc0, pos=[(b, bx + dx, by) for b, bx, by in dc0["pos"]], hx=dc0["hx"] + dx,
                              furos_topo=[f_ + dx for f_ in dc0["furos_topo"]], W=Wt)
                    conta["total"] += 1
                    if Lu > Ltot + 1e-6:
                        conta["comprido"] += 1
                        if os.environ.get("DEPURAR_CIMA") and Wu <= 89:
                            print("      comprido:", Wu, round(Lu, 1), round(Ltot, 1))
                        continue
                    blocos_n = [(bx - 0.5, by - 0.5, bx + b["w"] + 0.5, by + b["h"] + 0.5) for b, bx, by in dc["pos"]] + [(jx0, jy0, jx1, jy1)]
                    cx = [(bx, by, bx + b["w"], by + b["h"]) for b, bx, by in dc["pos"]] + [(jx0, jy0, jx1, jy1)]
                    if not cresce and (max(c[3] for c in cx) + 2 > cb_[3] + 1e-6 or min(c[0] for c in cx) - 2 < cb_[0] - 1e-6
                                       or max(c[2] for c in cx) + 2 > cb_[2] + 1e-6):
                        conta["passa"] += 1
                        if os.environ.get("DEPURAR_CIMA") and Wu <= 89:
                            print("      passa:", Wu, [round(v, 1) for v in (min(c[0] for c in cx), max(c[2] for c in cx), max(c[3] for c in cx))], [round(v, 1) for v in cb_])
                        continue                           # os blocos passam do andar de baixo: peça fora da placa
                    c0 = [min(c[0] for c in cx) - 2, cb_[1], max(c[2] for c in cx) + 2, max(c[3] for c in cx) + 2]
                    if not cresce:
                        c0 = [max(cb_[0], c0[0]), c0[1], min(cb_[2], c0[2]), min(cb_[3], c0[3])]
                    for v_ in vagas:                       # a placa vai até a vaga (o furo fica dentro dela)
                        c0 = com(c0, v_)
                    c0 = recorta(c0)
                    if any(not (c0[0] + R - 0.5 <= x_ <= c0[2] - R + 0.5 and c0[1] + R - 0.5 <= y_ <= c0[3] - R + 0.5) for x_, y_ in vagas):
                        continue                           # a vaga não cabe dentro do andar de baixo                           # a vaga ficou fora da placa: não serve de apoio interno
                    tudo = caixas_de["baixo"] + blocos_n
                    existentes = [f_ for f_ in furos0 + so_b0 if livre_em(*f_, tudo)]
                    c, apoios = list(c0), list(vagas)
                    for qx, qy in ((c0[0], c0[1]), (c0[2], c0[1]), (c0[0], c0[3]), (c0[2], c0[3])):
                        perto = [f_ for f_ in existentes if abs(f_[0] - qx) <= 20 and abs(f_[1] - qy) <= 20]
                        grade = [] if so_existentes else [(float(qx + i_), float(qy + j_)) for i_ in range(-20, 21)
                                                          for j_ in range(-20, 21) if livre_em(qx + i_, qy + j_, tudo)]
                        cands_ = [(area(com(c, f_)) - area(c) - 30.0, f_) for f_ in perto] + [(area(com(c, f_)) - area(c), f_) for f_ in grade]
                        cands_ = [t for t in cands_ if all(math.hypot(t[1][0] - a_[0], t[1][1] - a_[1]) >= 12 for a_ in apoios)
                                  and all(t[1] == e_ or math.hypot(t[1][0] - e_[0], t[1][1] - e_[1]) >= 12 for e_ in furos0 + so_b0)]
                        if cands_:
                            _, f_ = min(cands_, key=lambda t: (t[0], abs(t[1][0] - qx) + abs(t[1][1] - qy)))
                            apoios.append(f_)
                            c = com(c, f_)
                    if len(apoios) < (0 if cresce else 3):    # no quadro a borda (borracha) já segura a placa
                        conta["apoios"] += 1
                        continue
                    c = recorta(c)
                    dentro = list(dict.fromkeys(apoios + [f_ for f_ in existentes
                                                          if c[0] + R <= f_[0] <= c[2] - R and c[1] + R <= f_[1] <= c[3] - R]))
                    novos = sum(1 for f_ in dentro if f_ not in furos0 + so_b0)
                    res.append((area_q(c) + CUSTO_FURO_NOVO * novos, dc, c, dentro))
            res.sort(key=lambda t: t[0])
            if os.environ.get("DEPURAR_CIMA"):
                print("      encaixes:", conta, "aceitos", len(res))
            return res

        def aplicar_cima(dc):
            for b, bx, by in dc["pos"]:
                for ref, ang, ix, iy in b["itens"]:
                    fps[ref].SetOrientationDegrees(ang)
                    fps[ref].SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(bx + ix), pcbnew.FromMM(by + iy)))

        def avaliar(dc, c, dentro):
            """Põe as peças, acrescenta apoios no ventre até o alvo (ou FUROS_MAX) e devolve (Hz, contorno, furos, ventre)."""
            aplicar_cima(dc)
            caixas_c = [bb_furo(fp) for fp in fc.values()]
            tudo = caixas_de["baixo"] + caixas_c
            pecas_c = [vibracao.peca(str(fp.GetFPID().GetLibItemName()), r_, bb_mm(fp)) for r_, fp in fc.items()]
            c, fs = list(c), list(dentro)
            while True:
                fn, ventre = vibracao.primeiro_modo(c, fs, pecas_c, ventre=True)
                if fn >= alvo_v or len(fs) >= FUROS_MAX:
                    return fn, c, fs, ventre
                cands_ = []
                for qx in ([] if so_existentes else [c[0] - 2 * R + i_ for i_ in range(int(c[2] - c[0] + 4 * R) + 1)]):
                    for qy in [c[1] - 2 * R + j_ for j_ in range(int(c[3] - c[1] + 4 * R) + 1)]:
                        if livre_em(qx, qy, tudo) and all(math.hypot(qx - fx, qy - fy) >= 12 for fx, fy in fs + furos0 + so_b0):
                            cands_.append((math.hypot(qx - ventre[0], qy - ventre[1]) + (area(com(c, (qx, qy))) - area(c)) / 20.0, (qx, qy)))
                for f_ in furos0 + so_b0:              # furo que o andar de baixo já tem: sem custo de furo novo
                    if f_ not in fs and livre_em(*f_, tudo) and all(math.hypot(f_[0] - fx, f_[1] - fy) >= 12 for fx, fy in fs):
                        cands_.append((math.hypot(f_[0] - ventre[0], f_[1] - ventre[1]) + (area(com(c, f_)) - area(c)) / 20.0 - 5.0, f_))
                if not cands_:
                    return fn, c, fs, ventre
                _, f_ = min(cands_)
                fs.append(f_)
                c = recorta(com(c, f_))

        def melhor_que(a_, b_):                    # passa do alvo > menor área > mais Hz
            return b_ is None or (a_[0], -a_[1] if a_[0] else a_[2]) > (b_[0], -b_[1] if b_[0] else b_[2])
        melhor_n = None
        if so_existentes:
            # vagas = os furos existentes até uma certa altura (dos mais altos para baixo): cada corte dá uma placa
            exist_ = sorted(set(furos0 + so_b0), key=lambda f_: f_[1])
            for k_ in range(len(exist_) + 1):
                vagas = exist_[:k_]
                for _, dc, c, dentro in encaixes(vagas)[:3]:
                    fn, c, fs, _ = avaliar(dc, c, dentro)
                    cand = (fn >= alvo_v, area_q(c), fn, dc, c, fs)
                    print(f"    andar de cima com {k_} furos existentes como vaga: {c[2] - c[0]:.0f} × {c[3] - c[1]:.0f} mm, "
                          f"{len(fs)} apoios, {fn:.0f} Hz")
                    if melhor_que(cand, melhor_n):
                        melhor_n = cand
                    break
        tent = [] if so_existentes else encaixes([])
        if tent:
            _, dc, c, dentro = tent[0]
            fn, c, fs, ventre = avaliar(dc, c, dentro)
            melhor_n = (fn >= alvo_v, area_q(c), fn, dc, c, fs)
            if fn < alvo_v:
                # vagas internas: onde o andar de baixo não tem peça, das mais perto do ventre
                pts = [(math.hypot(x_ - ventre[0], y_ - ventre[1]), (float(x_), float(y_)))
                       for x_ in range(int(c[0] + 12), int(c[2] - 12) + 1, 2) for y_ in range(int(c[1] + 12), int(c[3] - 12) + 1, 2)
                       if livre_em(x_, y_, caixas_de["baixo"]) and all(math.hypot(x_ - e_[0], y_ - e_[1]) >= 12 for e_ in furos0 + so_b0)]
                pts += [(math.hypot(f_[0] - ventre[0], f_[1] - ventre[1]) - 5.0, f_) for f_ in furos0 + so_b0
                        if c[0] + 12 <= f_[0] <= c[2] - 12 and c[1] + 12 <= f_[1] <= c[3] - 12]
                vistos = []
                for _, p_ in sorted(pts):
                    if any(math.hypot(p_[0] - v_[0], p_[1] - v_[1]) < 6 for v_ in vistos):
                        continue
                    vistos.append(p_)
                    if len(vistos) > 8:
                        break
                    tent = encaixes([p_])
                    if not tent:
                        continue
                    _, dc, c, dentro = tent[0]
                    fn, c, fs, _ = avaliar(dc, c, dentro)
                    cand = (fn >= alvo_v, area_q(c), fn, dc, c, fs)
                    print(f"    andar de cima, vaga interna em ({p_[0]:.0f}, {p_[1]:.0f}): {c[2] - c[0]:.0f} × {c[3] - c[1]:.0f} mm, {len(fs)} furos, {fn:.0f} Hz")
                    if melhor_que(cand, melhor_n):
                        melhor_n = cand
        if melhor_n is None:
            print("  andar de cima: nenhum encaixe próprio com 3 apoios; fica com o contorno da v3")
            aplicar_cima(disp_c)
            # a v3 não conferia a vibração do andar de cima: apoios a mais no ventre do 1º modo até o alvo. Primeiro um
            # furo que só o andar de baixo tem e que cai livre no de cima; senão um furo novo, livre nos dois andares
            caixas_de["cima"] = [bb_furo(fp) for fp in fc.values()]
            pecas_c = [vibracao.peca(str(fp.GetFPID().GetLibItemName()), r_, bb_mm(fp)) for r_, fp in fc.items()]
            cc_ = contornos["cima"]

            def livre_cima(qx, qy, todos):
                return (cc_[0] + R <= qx <= cc_[2] - R and cc_[1] + R <= qy <= cc_[3] - R
                        and all(qx + R < a_ or qx - R > c_ or qy + R < b_ or qy - R > d_ for a_, b_, c_, d_ in caixas_de["cima"])
                        and all(math.hypot(qx - fx, qy - fy) >= 12 for fx, fy in todos if (fx, fy) != (qx, qy)))
            while True:
                fs_c = furos + so_de["cima"]
                fn, ventre = vibracao.primeiro_modo(cc_, fs_c, pecas_c, ventre=True)
                print(f"    andar de cima: {len(fs_c)} furos, 1º modo {fn:.0f} Hz")
                if fn >= alvo_v or len(fs_c) >= FUROS_MAX + 1:
                    break
                todos = furos + so_de["cima"] + so_de["baixo"]
                promov = [q_ for q_ in so_de["baixo"] if livre_cima(q_[0], q_[1], todos)]
                if promov:
                    q_ = min(promov, key=lambda q: math.hypot(q[0] - ventre[0], q[1] - ventre[1]))
                    so_de["baixo"].remove(q_)
                    furos.append(q_)
                    continue
                cands_ = []
                for i in range(int((cc_[2] - cc_[0]) / 0.5) + 1):
                    for j in range(int((cc_[3] - cc_[1]) / 0.5) + 1):
                        qx, qy = cc_[0] + 0.5 * i, cc_[1] + 0.5 * j
                        if livre_cima(qx, qy, todos) and \
                                all(qx + R < a_ or qx - R > c_ or qy + R < b_ or qy - R > d_ for a_, b_, c_, d_ in caixas_de["baixo"]):
                            cands_.append((math.hypot(qx - ventre[0], qy - ventre[1]), (qx, qy)))
                if not cands_:
                    print("    andar de cima: sem lugar livre nos dois andares para mais um apoio")
                    break
                furos.append(min(cands_)[1])
        else:
            ok_v, _, fn, dc, c, fs = melhor_n
            aplicar_cima(dc)
            for d_ in list(Bc.GetDrawings()):              # molduras e títulos do andar de cima, refeitos
                if d_.GetLayer() == pcbnew.F_SilkS:
                    Bc.Remove(d_)
            contorno_c = [(b["titulo"], bx, by, b["w"], b["h"]) for b, bx, by in dc["pos"] if not b.get("fantasma")]
            molduras(Bc, contorno_c)
            contornos["cima"] = c
            novos_ = [f_ for f_ in fs if f_ not in furos0 + so_b0]
            so_de["baixo"] = [f_ for f_ in furos0 + so_b0 if f_ not in fs]
            so_de["cima"] = []
            furos = list(fs)
            caixas_de["cima"] = [bb_furo(fp) for fp in fc.values()]
            print(f"  andar de cima com contorno próprio: {c[2] - c[0]:.1f} × {c[3] - c[1]:.1f} mm, {len(fs)} furos dos dois andares"
                  f" ({len(novos_)} novos no andar de baixo), 1º modo {fn:.0f} Hz (alvo {alvo_v:.0f}"
                  f"{'' if ok_v else ', NÃO ALCANÇADO'})")
    if dois and getattr(P, "quadro", False):
        # borda apertada pela borracha do quadro: faixa de vibracao.FAIXA_BORDA mm sem peça (menos os conectores, que
        # ficam na borda de propósito); a placa cresce onde faltar
        fx_ = vibracao.FAIXA_BORDA
        for qual, fps_q in (("baixo", fb), ("cima", fc)):
            c = contornos[qual]
            antes = list(c)
            for r_, fp in fps_q.items():
                if str(fp.GetFPID().GetLibItemName()).startswith(vibracao.CONECTORES):
                    continue
                a_, b_, c_, d_ = bb_mm(fp)
                novo_ = [min(c[0], a_ - fx_), min(c[1], b_ - fx_), max(c[2], c_ + fx_), max(c[3], d_ + fx_)]
                if any(abs(u - v) > 0.3 for u, v in zip(novo_, c)):
                    print(f"    {qual}: {r_} ({fp.GetFPID().GetLibItemName()}) a menos de {fx_:g} mm da borda {[round(v, 1) for v in (a_, b_, c_, d_)]}")
                c[:] = novo_
            if c != antes:
                print(f"  andar de {qual}: faixa de {fx_:g} mm da borracha, cresce de {antes[2] - antes[0]:.1f} × {antes[3] - antes[1]:.1f}"
                      f" para {c[2] - c[0]:.1f} × {c[3] - c[1]:.1f} mm")
    # um andar dentro do outro: se sobrar, sobra só um (nunca cada um para um lado). O que menos precisa crescer vira a
    # união dos dois (normalmente nada muda: o de cima já sai dentro do de baixo)
    if dois:
        cb_, cc_ = contornos["baixo"], contornos["cima"]
        def contem(a, b):
            return a[0] <= b[0] + 1e-6 and a[1] <= b[1] + 1e-6 and a[2] >= b[2] - 1e-6 and a[3] >= b[3] - 1e-6
        if not (contem(cb_, cc_) or contem(cc_, cb_)):
            un = [min(cb_[0], cc_[0]), min(cb_[1], cc_[1]), max(cb_[2], cc_[2]), max(cb_[3], cc_[3])]
            def area(c):
                return (c[2] - c[0]) * (c[3] - c[1])
            qual = "baixo" if area(un) - area(cb_) <= area(un) - area(cc_) else "cima"
            print(f"  andar de {qual} cresce para {un[2] - un[0]:.1f} × {un[3] - un[1]:.1f} mm: um andar dentro do outro")
            contornos[qual][:] = un
        print(f"  contornos: baixo {cb_[2] - cb_[0]:.1f} × {cb_[3] - cb_[1]:.1f} mm, cima {cc_[2] - cc_[0]:.1f} × {cc_[3] - cc_[1]:.1f} mm")
    pilares = []
    if dois and getattr(P, "quadro", False):
        # poste do quadro (sem furo) no ventre do 1º modo do andar de baixo, num lugar sem peça, até o alvo (máx. 2)
        cb_ = contornos["baixo"]
        pecas_b = [vibracao.peca(str(fp.GetFPID().GetLibItemName()), r_, bb_mm(fp)) for r_, fp in fb.items()]
        rp_ = vibracao.R_PILAR + 0.5
        fs_b = furos + so_de["baixo"]
        while True:
            fn, ventre = vibracao.primeiro_modo(cb_, fs_b, pecas_b, ventre=True, pilares=pilares)
            print(f"    andar de baixo no quadro: {len(fs_b)} furos, {len(pilares)} poste(s), 1º modo {fn:.0f} Hz")
            if fn >= vibracao.alvo_hz() or len(pilares) >= 2:
                break
            m_ = vibracao.FAIXA_BORDA + rp_
            cands_ = [(math.hypot(qx - ventre[0], qy - ventre[1]), (qx, qy))
                      for qx in [cb_[0] + m_ + 0.5 * i for i in range(int((cb_[2] - cb_[0] - 2 * m_) / 0.5) + 1)]
                      for qy in [cb_[1] + m_ + 0.5 * j for j in range(int((cb_[3] - cb_[1] - 2 * m_) / 0.5) + 1)]
                      if all(qx + rp_ < a_ or qx - rp_ > c_ or qy + rp_ < b_ or qy - rp_ > d_ for a_, b_, c_, d_ in caixas_de["baixo"])
                      and all(math.hypot(qx - fx, qy - fy) >= 8 for fx, fy in fs_b + pilares)]
            if not cands_:
                print("    andar de baixo: sem lugar livre para o poste do quadro")
                break
            pilares.append(min(cands_)[1])
        print(f"  andar de baixo no quadro: 1º modo {fn:.0f} Hz com {len(pilares)} poste(s) "
              + " ".join(f"({x_:.1f}, {y_:.1f})" for x_, y_ in pilares)
              + ("" if fn >= vibracao.alvo_hz() else f" (alvo {vibracao.alvo_hz():.0f}, NÃO ALCANÇADO)"))
        for i, (px, py) in enumerate(pilares, 1):
            fp = carregar_fp(PILAR_FP)
            fp.SetReference(f"P{i}")
            fp.SetFPID(pcbnew.LIB_ID("Agrale", PILAR_FP))
            fp.SetBoardOnly(True)
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
            fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(px), pcbnew.FromMM(py)))
            Bb.Add(fp)
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)     # face das peças do andar de baixo
    # conferência final: nenhum furo (com o espaçador, raio livre R) em cima de peça do andar dele
    for lista, quais in ((furos, ("baixo", "cima")),) + tuple((so_de[q], (q,)) for q in so_de):
        for fx, fy in list(lista):
            if any(not (fx + R < a_ or fx - R > c_ or fy + R < b_ or fy - R > d_) for q in quais for a_, b_, c_, d_ in caixas_de[q]):
                print(f"  aviso: furo em ({fx:.1f}, {fy:.1f}) cairia sobre uma peça; retirado")
                lista.remove((fx, fy))
    for board, qual in ((Bb, "baixo"), (Bc, "cima")) if dois else ((Bb, "baixo"),):
        for i, (fx, fy) in enumerate(furos + so_de[qual], 1):
            fp = carregar_fp(FURO_FIXACAO)
            fp.SetReference(f"H{i}")
            fp.SetValue("Ilhós de silicone M3 (furo 4,2 mm)")
            fp.SetFPID(pcbnew.LIB_ID("Agrale", FURO_FIXACAO))
            fp.SetBoardOnly(True)
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
            fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(fx), pcbnew.FromMM(fy)))
            fp.Reference().SetVisible(False)
            board.Add(fp)
        c = contornos[qual]
        k = P.chanfro if qual == "baixo" else 0.0      # cantos chanfrados (pinos de rosca da tampa da caixa)
        if k:
            x0_, y0_, x1_, y1_ = c
            cantos = ((x0_, y0_, 1, 1), (x1_, y0_, -1, 1), (x1_, y1_, -1, -1), (x0_, y1_, 1, -1))
            for a_, b_, c_, d_ in caixas_de[qual] + [(fx - R, fy - R, fx + R, fy + R) for fx, fy in furos + so_de[qual]]:
                for cx, cy, sx, sy in cantos:          # ponto da caixa mais perto do canto dentro do triângulo cortado
                    px = min(max(cx, a_), c_)
                    py = min(max(cy, b_), d_)
                    if abs(px - cx) + abs(py - cy) < k - 1e-6:
                        raise RuntimeError(f"{P.titulo}: peça ou furo no canto chanfrado ({cx:.1f}, {cy:.1f})")
            pts = [(x0_ + k, y0_), (x1_ - k, y0_), (x1_, y0_ + k), (x1_, y1_ - k), (x1_ - k, y1_), (x0_ + k, y1_),
                   (x0_, y1_ - k), (x0_, y0_ + k)]
            for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
                r = pcbnew.PCB_SHAPE(board)
                r.SetShape(pcbnew.SHAPE_T_SEGMENT)
                r.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(ax), pcbnew.FromMM(ay)))
                r.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(bx), pcbnew.FromMM(by)))
                r.SetLayer(pcbnew.Edge_Cuts)
                r.SetWidth(pcbnew.FromMM(0.1))
                board.Add(r)
            continue
        r = pcbnew.PCB_SHAPE(board)
        r.SetShape(pcbnew.SHAPE_T_RECT)
        r.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(c[0]), pcbnew.FromMM(c[1])))
        r.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(c[2]), pcbnew.FromMM(c[3])))
        r.SetLayer(pcbnew.Edge_Cuts)
        r.SetWidth(pcbnew.FromMM(0.1))
        board.Add(r)
    # andar de baixo: sem cobre embaixo da antena da ESP32 (o andar de cima fica a 11 mm, com a antena na borda)
    if P.radio and not ANTENA_EXTERNA:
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
        ax0, ax1 = max(ax0, contornos["baixo"][0]), min(ax1, contornos["baixo"][2])
        for px, py in ((ax0, y0), (ax1, y0), (ax1, ay1), (ax0, ay1)):
            ol.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
        Bb.Add(z)
    for board, A in ((Bb, baixo), (Bc, cima)) if dois else ((Bb, P.andares()[0]),):
        plano_gnd(board, board.FindNet("GND"))
        board.Save(A.pcb)
        preencher(A.pcb)
    import json as _json
    os.makedirs(os.path.join(P.pasta, "renders"), exist_ok=True)     # lido pelas páginas de visualização
    caixa_x0 = min(c[0] for c in contornos.values())
    caixa_x1 = max(c[2] for c in contornos.values())
    caixa_y1 = max(c[3] for c in contornos.values())
    medidas = {q: (round(c[2] - c[0], 1), round(c[3] - c[1], 1)) for q, c in contornos.items()}
    altura = (ALTURA_PECAS["baixo"] + ESPESSURA + (ESPACO_ANDARES + ESPESSURA if ANDARES == 2 else 0.0)
              + ALTURA_PECAS["cima"] + 2 * FOLGA_CAIXA) if not so_baixo else ALTURA_PECAS["baixo"] + ESPESSURA + 2 * FOLGA_CAIXA + 3
    _json.dump({"placa": P.titulo, "largura_mm": round(caixa_x1 - caixa_x0, 1), "altura_mm": round(caixa_y1 + 2, 1),
                "medidas_andares": {q: {"largura_mm": w, "altura_mm": h} for q, (w, h) in medidas.items()},
                "componentes": len(fps), "andares": {"baixo": len(fb), "cima": len(fc)},
                "espaco_entre_andares_mm": ESPACO_ANDARES, "espessura_mm": ESPESSURA,
                "altura_pecas_mm": ALTURA_PECAS, "folga_caixa_mm": FOLGA_CAIXA,
                "contornos": {q: [round(v, 2) for v in c] for q, c in contornos.items()},
                "furos": [[round(fx, 2), round(fy, 2)] for fx, fy in furos],
                "furos_so_de": {q: [[round(fx, 2), round(fy, 2)] for fx, fy in v] for q, v in so_de.items()},
                "interligacao": por_ref[J90]["lib"].split("_02x")[1][:2] if J90 else None,
                "arranjo": {"andares": ANDARES, "camadas": CAMADAS_FORCADAS, "folgas": FOLGAS, "folga_usada": folga,
                            "placas": [A.qual for A in P.andares()]},
                "quadro": bool(getattr(P, "quadro", False)), "postes": [[round(x_, 2), round(y_, 2)] for x_, y_ in pilares],
                "altura_interna_mm": round(altura, 1)},
               open(os.path.join(P.pasta, "renders", "medidas.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"Placa ({P.titulo}): ocupa {caixa_x1 - caixa_x0:.0f} × {caixa_y1 + 2:.0f} mm (andar de baixo "
          f"{medidas['baixo'][0]:.0f} × {medidas['baixo'][1]:.0f}, de cima {medidas['cima'][0]:.0f} × {medidas['cima'][1]:.0f}; sem trilhas); "
          f"{len(fb)} peças embaixo, {len(fc)} em cima; "
          + (f"interligação 2×{int(por_ref[J90]['lib'].split('_02x')[1][:2])}; " if J90 else
             "um andar só; " if so_baixo else "placa única (duas faces); ")
          + f"altura interna da caixa ~{altura:.0f} mm; "
          f"{len(furos)} furos de fixação nos dois andares" + "".join(f" + {len(v)} só no de {q}" for q, v in so_de.items() if v))


if __name__ == "__main__":
    gerar()
