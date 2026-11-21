"""Gera a placa (agrale.kicad_pcb) a partir da tabela PCB de gerar_kicad.py: footprints, ligações e uma
disposição inicial por blocos (fusíveis na borda, chaves automotivas, alimentação, ESP32, mostrador, conectores).

As trilhas ainda não são roteadas: a placa mostra tamanho, disposição e as ligações a fazer (ratsnest).
Footprints: biblioteca oficial do KiCad (tag 9.0.9, baixada para Agrale.pretty) + provisórios do projeto
(conector Deutsch, módulo buck, placa ESP32), que devem ser conferidos com as peças reais.
"""
import os
import urllib.request

import pcbnew

import gerar_kicad as g

AQUI = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(AQUI, "Agrale.pretty")
TAG = "9.0.9"
OFICIAIS = {  # nome -> pasta na biblioteca oficial
    "R_0805_2012Metric": "Resistor_SMD", "R_2010_5025Metric": "Resistor_SMD", "C_0805_2012Metric": "Capacitor_SMD",
    "CP_Radial_D10.0mm_P5.00mm": "Capacitor_THT", "D_SMA": "Diode_SMD", "D_SMB": "Diode_SMD", "D_SOD-323": "Diode_SMD",
    "SOT-23": "Package_TO_SOT_SMD", "SOT-23-5": "Package_TO_SOT_SMD", "Infineon_PG-TSDSO-14-22": "Package_SO",
    "Fuseholder_Blade_Mini_Keystone_3568": "Fuse", "Potentiometer_Bourns_3296W_Vertical": "Potentiometer_THT",
    "SW_PUSH_6mm": "Button_Switch_THT", "C_1206_3216Metric": "Capacitor_SMD", "L_1206_3216Metric": "Inductor_SMD", "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal": "TerminalBlock_Phoenix",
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


def preparar_biblioteca():
    os.makedirs(LIB, exist_ok=True)
    for nome, pasta in OFICIAIS.items():
        destino = os.path.join(LIB, nome + ".kicad_mod")
        if not os.path.exists(destino):
            url = f"https://gitlab.com/kicad/libraries/kicad-footprints/-/raw/{TAG}/{pasta}.pretty/{urllib.request.quote(nome)}.kicad_mod"
            urllib.request.urlretrieve(url, destino)
    # Deutsch DT15-12PA: 2 fileiras de 6, passo 4,44 mm (conferir no desenho do fabricante)
    p = 4.44
    pads = [(str(i + 1), (i - 2.5) * p, -p / 2) for i in range(6)] + [(str(12 - i), (i - 2.5) * p, p / 2) for i in range(6)]
    prov = {
        "Deutsch_DT15-12PA_PROVISORIO": ("Deutsch DT15-12PA, 12 pinos retos — PROVISÓRIO: conferir furação e numeração", 34, 16,
                                        [(n, x, y, 2.6, 1.7) for n, x, y in pads]),
        "Modulo_Buck_PROVISORIO": ("Módulo buck 5 V (ex.: LM2596HV) — PROVISÓRIO: medir o módulo real (1 IN+, 2 IN-, 3 OUT+, 4 OUT-)",
                                   44, 21, [("1", -20, -8), ("2", -20, 8), ("3", 20, -8), ("4", 20, 8)]),
        "ESP32-PICO-D4_Placa_PROVISORIO": ("Placa ESP32-PICO-D4 com pinos — PROVISÓRIO: posição real dos pinos da placa usada",
                                           52, 26, [(str(i + 1), -20.32 + 2.54 * i, -11.43) for i in range(len(g.ESP_ESQ))] +
                                           [(str(len(g.ESP_ESQ) + i + 1), -20.32 + 2.54 * i, 11.43) for i in range(len(g.ESP_DIR))]),
    }
    for nome, (descr, w, h, pads) in prov.items():
        with open(os.path.join(LIB, nome + ".kicad_mod"), "w", encoding="utf-8") as f:
            f.write(_provisorio(nome, descr, w, h, pads))
    with open(os.path.join(AQUI, "fp-lib-table"), "w", encoding="utf-8") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "Agrale")(type "KiCad")(uri "${KIPRJMOD}/Agrale.pretty")(options "")(descr "Footprints do projeto"))\n)\n')


def footprint_de(c):
    ref, lib, val = c["ref"], c["lib"], c["valor"]
    if ref.startswith("#"):
        return ""
    if ref == "J1":
        return "Deutsch_DT15-12PA_PROVISORIO"
    if ref == "J3":
        return "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal"
    if ref == "U1":
        return "Modulo_Buck_PROVISORIO"
    if ref == "U2":
        return "ESP32-PICO-D4_Placa_PROVISORIO"
    if lib.startswith("Agrale:BTS"):
        return "Infineon_PG-TSDSO-14-22"
    tabela = {"Device:C": "C_0805_2012Metric", "Device:C_Polarized": "CP_Radial_D10.0mm_P5.00mm", "Device:D": "D_SMA",
              "Device:D_Schottky": "D_SOD-323", "Device:D_TVS": "D_SMB", "Device:Fuse": "Fuseholder_Blade_Mini_Keystone_3568",
              "Device:R_Potentiometer_Trim": "Potentiometer_Bourns_3296W_Vertical", "Switch:SW_Push": "SW_PUSH_6mm",
              "Comparator:LMV331": "SOT-23-5", "Amplifier_Operational:MCP6001-OT": "SOT-23-5"}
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
    chave = lambda u, extra: [u] + extra
    esquerda = [
        [("FUSÍVEIS (tampa vedada)", 66, ["F2", "F3", "F6"]), ("ENTRADA DE POTÊNCIA", 36, ["J3", "D9"])],
        [("CHAVE PRINCIPAL", 34, chave("U3", ["R100", "C80", "R105", "R106", "R110"])),
         ("FAROL", 34, chave("U4", ["R101", "C81", "R107", "R108", "R111", "Q43", "R46", "R47"])),
         ("POSIÇÃO", 34, chave("U5", ["R102", "C82", "R109", "R112"]))],
        [("VENTOINHA", 34, chave("U6", ["R103", "C83", "R113", "R114", "U8", "R120", "R121", "R122", "R123", "D10", "C85"])),
         ("PISCA", 34, chave("U7", ["R104", "C84", "R115", "R116", "R117", "R118", "D8"])),
         ("RESERVA", 34, ["Q42", "Q41", "R41", "R42", "R44", "R45"])],
        [("ALIMENTAÇÃO 5 V", 104, ["U1", "D1", "D3", "C1", "FB1", "C88", "C87"])],
    ]
    direita = [
        [("ESP32 E ENTRADAS", 60, ["U2", "C21", "SW1", "RV1", "R1", "R2", "C3", "R5", "C5", "R20", "R21", "R22",
                                   "C20", "R70", "R73", "R71", "R72", "C71", "U9", "R124", "R125", "R126", "C86"])],
        [("MOSTRADOR (escada 0–190 Ω)", 60, [f"Q{20 + k}" for k in range(8)] + [f"R{30 + k}" for k in range(8)] +
          [f"R{60 + k}" for k in range(8)])],
        [("CONECTOR J1 (chicote)", 60, ["J1"])],
    ]
    return [(4, esquerda), (112, direita)]


def gerar():
    preparar_biblioteca()
    for c in g.PCB:
        c["fp"] = ("Agrale:" + footprint_de(c)) if not c["ref"].startswith("#") else ""
    raiz, f_pcb = g.U("raiz"), g.U("folha-pcb")
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    ds = board.GetDesignSettings()
    nets = {}
    for c in g.PCB:
        for rede in c["pinos"].values():
            if rede and rede not in nets:
                ni = pcbnew.NETINFO_ITEM(board, rede)
                board.Add(ni)
                nets[rede] = ni
    por_ref = {c["ref"]: c for c in g.PCB if not c["ref"].startswith("#")}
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
            if rede:
                pad.SetNet(nets[rede])
        board.Add(fp)
        fps[ref] = fp
    # disposição: dentro do bloco, prateleiras; blocos em linhas, cada linha logo abaixo da anterior
    def montar(bw, rs):
        itens, x, y, alt = [], 1.0, 4.0, 0.0
        for ref in rs:
            fp = fps[ref]
            bb = fp.GetBoundingBox(False)
            w, h = pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())
            if x + w > bw and x > 1:
                x, y, alt = 1.0, y + alt + 1.5, 0.0
            cx, cy = pcbnew.ToMM(fp.GetPosition().x - bb.GetLeft()), pcbnew.ToMM(fp.GetPosition().y - bb.GetTop())
            itens.append((ref, x + cx, y + cy))
            x += w + 1.5
            alt = max(alt, h)
        return itens, y + alt + 1
    colocados, contorno = set(), []
    for x0c, coluna in blocos():
        y = 4.0
        for linha in coluna:
            x, hmax, montados = x0c, 0.0, []
            for titulo, bw, rs in linha:
                itens, bh = montar(bw, rs)
                montados.append((titulo, x, bw, itens, bh))
                hmax = max(hmax, bh)
                x += bw + 2
            for titulo, bx, bw, itens, bh in montados:
                for ref, ix, iy in itens:
                    fps[ref].SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(bx + ix), pcbnew.FromMM(y + iy)))
                    colocados.add(ref)
                contorno.append((titulo, bx, y, bw, hmax))
            y += hmax + 2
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
        t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.2), pcbnew.FromMM(1.2)))
        t.SetTextThickness(pcbnew.FromMM(0.18))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        t.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(bx + 1), pcbnew.FromMM(by + 1.6)))
        board.Add(t)
    # contorno da placa
    xs = [b[1] for b in contorno] + [b[1] + b[3] for b in contorno]
    ys = [b[2] for b in contorno] + [b[2] + b[4] for b in contorno]
    x0, y0, x1, y1 = min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2
    r = pcbnew.PCB_SHAPE(board)
    r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x0), pcbnew.FromMM(y0)))
    r.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
    r.SetLayer(pcbnew.Edge_Cuts)
    r.SetWidth(pcbnew.FromMM(0.1))
    board.Add(r)
    # plano de terra no lado de baixo
    z = pcbnew.ZONE(board)
    z.SetLayer(pcbnew.B_Cu)
    z.SetNet(nets["GND"])
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetLocalClearance(pcbnew.FromMM(0.4))
    ol = z.Outline()
    ol.NewOutline()
    for px, py in ((x0 + 0.5, y0 + 0.5), (x1 - 0.5, y0 + 0.5), (x1 - 0.5, y1 - 0.5), (x0 + 0.5, y1 - 0.5)):
        ol.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
    board.Add(z)
    # (o preenchimento do plano é feito pelo KiCad ao abrir — tecla B; a API sem interface trava ao preencher)
    caminho = os.path.join(AQUI, g.PROJETO + ".kicad_pcb")
    board.Save(caminho)
    print(f"Placa: {len(fps)} componentes, {x1 - x0:.0f} × {y1 - y0:.0f} mm (sem trilhas; footprints provisórios: J1, U1, U2)")


if __name__ == "__main__":
    gerar()
