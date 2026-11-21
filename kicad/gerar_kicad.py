#!/usr/bin/env python3
"""Gera o projeto KiCad "agrale": folha raiz + folha Chicote + folha Caixa de dispositivos (PCB).

Fontes:
  - Chicote: ../dados/chicote.json (compartilhado com o documento de montagem WireViz)
  - PCB: tabela PCB abaixo (referência, símbolo, valor, posição, rede de cada pino)

Cada pino recebe um rótulo com o nome da rede. Redes que passam pelos conectores J1/J2
(e o GND) são rótulos globais, então a verificação elétrica cobre chicote + PCB.
Componentes do chicote são marcados "fora da placa" (on_board no).

Uso: python3 gerar_kicad.py && kicad-cli sch erc agrale.kicad_sch
"""
import json
import math
import os
import re
import uuid

AQUI = os.path.dirname(os.path.abspath(__file__))
PROJETO = "agrale"
LIBDIR = "/usr/share/kicad/symbols"
NS = uuid.UUID("6f1c2d3e-0000-4000-8000-a90a1e000000")
U = lambda *p: str(uuid.uuid5(NS, "/".join(map(str, p))))
FONTE = ["effects", ["font", ["size", "1.27", "1.27"]]]


# ------------------------------------------------------------ s-expressions
def ler(txt):
    pilha = [[]]
    for m in re.finditer(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+', txt):
        t = m.group(0)
        if t == "(":
            pilha.append([])
        elif t == ")":
            no = pilha.pop(); pilha[-1].append(no)
        else:
            pilha[-1].append(t)
    return pilha[0]


def escrever(no, nivel=0):
    if not isinstance(no, list):
        return no
    if all(not isinstance(x, list) for x in no):
        return "(" + " ".join(no) + ")"
    cab, resto = [], []
    for x in no:
        (resto if (isinstance(x, list) or resto) else cab).append(escrever(x, nivel + 1))
    ind = "\t" * (nivel + 1)
    return "(" + " ".join(cab) + "".join("\n" + ind + p for p in resto) + "\n" + "\t" * nivel + ")"


q = lambda s: '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
f2 = lambda v: f"{v:.2f}"


# ------------------------------------------------------------------ símbolos
_cache = {}


def lib_simbolo(lib, nome):
    if lib not in _cache:
        arv = ler(open(os.path.join(LIBDIR, lib + ".kicad_sym"), encoding="utf-8").read())[0]
        _cache[lib] = {x[1].strip('"'): x for x in arv if isinstance(x, list) and x and x[0] == "symbol"}
    simb = [list(x) if isinstance(x, list) else x for x in _cache[lib][nome]]
    ext = next((x for x in simb if isinstance(x, list) and x[0] == "extends"), None)
    if ext:  # achata "extends": gráficos e pinos do pai, propriedades do filho
        pai_nome = ext[1].strip('"')
        pai = lib_simbolo(lib, pai_nome)
        simb = [x for x in simb if not (isinstance(x, list) and x[0] == "extends")]
        for x in pai[2:]:
            if isinstance(x, list) and x[0] == "symbol":
                y = list(x); y[1] = q(y[1].strip('"').replace(pai_nome, nome, 1)); simb.append(y)
            elif isinstance(x, list) and x[0] in ("pin_names", "pin_numbers", "exclude_from_sim", "in_bom", "on_board") \
                    and not any(isinstance(z, list) and z[0] == x[0] for z in simb):
                simb.insert(2, x)
    simb[1] = q(lib + ":" + nome)
    return simb


def simbolo_custom(nome, ref, largura, esquerda, direita):
    """Retângulo com pinos passivos à esquerda e à direita."""
    n = max(len(esquerda), len(direita))
    topo = round((n + 1) * 2.54 / 2 / 2.54) * 2.54
    w = largura / 2
    pinos, num = [], 1
    for lado, lista in ((-1, esquerda), (1, direita)):
        for i, pn in enumerate(lista):
            pinos.append(["pin", "passive", "line", ["at", f2(lado * (w + 5.08)), f2(topo - 2.54 * (i + 1)), "0" if lado < 0 else "180"],
                          ["length", "5.08"], ["name", q(pn), FONTE], ["number", q(num), FONTE]])
            num += 1
    return ["symbol", q("Agrale:" + nome), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            ["property", '"Reference"', q(ref), ["at", "0", f2(topo + 1.27), "0"], FONTE],
            ["property", '"Value"', q(nome), ["at", "0", f2(-topo - 1.27), "0"], FONTE],
            ["property", '"Footprint"', '""', ["at", "0", "0", "0"], FONTE + ["hide"]],
            ["property", '"Datasheet"', '""', ["at", "0", "0", "0"], FONTE + ["hide"]],
            ["symbol", q(f"{nome}_0_1"), ["rectangle", ["start", f2(-w), f2(topo)], ["end", f2(w), f2(-topo)],
                                         ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]],
            ["symbol", q(f"{nome}_1_1")] + pinos]


ESP_ESQ = ["5V", "3V3", "GND", "GPIO34", "GPIO35", "GPIO32", "GPIO33", "GPIO36", "GPIO39"]
ESP_DIR = ["GPIO4", "GPIO13", "GPIO18", "GPIO19", "GPIO21", "GPIO22", "GPIO23", "GPIO25", "GPIO26", "GPIO27", "GPIO14", "GPIO2"]
CUSTOM = {
    "ESP32-PICO-D4_Placa": simbolo_custom("ESP32-PICO-D4_Placa", "U", 20.32, ESP_ESQ, ESP_DIR),
    "Buck_5V": simbolo_custom("Buck_5V", "U", 15.24, ["IN+", "GND"], ["OUT+"]),
}


def definicao(lib_id):
    lib, nome = lib_id.split(":")
    return CUSTOM[nome] if lib == "Agrale" else lib_simbolo(lib, nome)


def pinos_de(defn):
    """{número: (x, y, ângulo)} em coordenadas do símbolo (y para cima)."""
    nome = defn[1].strip('"').split(":")[1]
    out = {}
    for sub in defn:
        if isinstance(sub, list) and sub[0] == "symbol":
            m = re.match(re.escape(nome) + r"_(\d+)_(\d+)$", sub[1].strip('"'))
            if not m or m.group(1) not in ("0", "1") or m.group(2) not in ("0", "1"):
                continue
            for p in sub:
                if isinstance(p, list) and p[0] == "pin":
                    at = next(x for x in p if isinstance(x, list) and x[0] == "at")
                    num = next(x for x in p if isinstance(x, list) and x[0] == "number")[1].strip('"')
                    out[num] = (float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0)
    return out


# ------------------------------------------------------------- PCB (tabela)
PCB = []


def comp(ref, lib_id, valor, x, y, pinos, fp=""):
    PCB.append(dict(ref=ref, lib=lib_id, valor=valor, x=x, y=y, pinos=pinos, fp=fp, placa=True))


comp("J1", "Connector_Generic:Conn_01x12", "Deutsch DT15-12PA", 40.64, 81.28, {
    "1": "NTC_RET", "2": "NTC", "3": "FAN_F", "4": "GND", "5": "FAROL", "6": "ACC",
    "7": "POSICAO", "8": "CHAVE", "9": "AUX", "10": "BAT_F", "11": "SETA", "12": "COOLER"})
comp("J2", "Connector_Generic:Conn_01x06", "Deutsch DT15-6P", 40.64, 142.24, {
    "1": "MOST_12V", "2": "MOST_SIG", "3": "GND", "4": "RESERVA", "5": "COMB_SENS", "6": "COMB_RET"})
comp("J3", "Connector_Generic:Conn_01x02", "Borne 2 vias (rabicho do DTP04-2P, 25 A)", 0, 0, {"1": "BAT+", "2": "GND"})
for i, (ref, val, a, b) in enumerate([
        ("F1", "3A", "BAT+", "BAT_F"), ("F2", "10A", "IGN", "ACC"), ("F3", "5A", "IGN", "FAROL_COM"),
        ("F4", "5A", "BAT+", "AUX"), ("F6", "10A", "BAT+", "FAN_F"), ("F7", "15A", "BAT+", "IGN_F")]):
    comp(ref, "Device:Fuse", val, 101.6 + 30.48 * (i % 3), 66.04 + 30.48 * (i // 3), {"1": a, "2": b})
comp("K1", "Relay:Relay_SPDT", "Relé do farol", 106.68, 147.32,
     {"A1": "+12F", "A2": "K1_DRV", "11": "FAROL_COM", "12": "FAROL", "14": "POSICAO"})
comp("K2", "Relay:Relay_SPDT", "Relé cooler", 147.32, 147.32,
     {"A1": "FAN_DRV", "A2": "GND", "11": "FAN_F", "12": None, "14": "COOLER"})
# relé principal: a botão de ignição só aciona a bobina (corrente da moto não passa mais pela chave)
comp("K4", "Relay:Relay_SPDT", "Relé principal 30A", 0, 0, {"A1": "CHAVE", "A2": "GND", "11": "IGN_F", "12": None, "14": "IGN"})
comp("D5", "Device:D", "1N4007", 0, 0, {"1": "CHAVE", "2": "GND"})
comp("D1", "Device:D", "1N4007", 218.44, 50.8, {"1": "+12F", "2": "ACC"})
comp("D3", "Device:D_TVS", "SMBJ18A", 218.44, 76.2, {"1": "+12F", "2": "GND"})
comp("C1", "Device:C_Polarized", "470µF 50V", 248.92, 76.2, {"1": "+12F", "2": "GND"})
comp("U1", "Agrale:Buck_5V", "Módulo buck 5V, entrada ≥ 40V (ex.: LM2596HV)", 233.68, 101.6, {"1": "+12F", "2": "GND", "3": "+5V"})
comp("C21", "Device:C", "100nF", 248.92, 127.0, {"1": "+3V3", "2": "GND"})
comp("R1", "Device:R", "DEFINIR", 203.2, 152.4, {"1": "+3V3", "2": "NTC"})
comp("R2", "Device:R", "1k", 223.52, 152.4, {"1": "NTC", "2": "ADC_NTC"})
comp("C3", "Device:C", "100nF", 243.84, 152.4, {"1": "ADC_NTC", "2": "NTC_RET"})
comp("RV1", "Device:R_Potentiometer_Trim", "10k", 203.2, 182.88, {"1": "+3V3", "2": "SET_W", "3": "GND"})
comp("R5", "Device:R", "1k", 223.52, 182.88, {"1": "SET_W", "2": "ADC_SET"})
comp("C5", "Device:C", "100nF", 243.84, 182.88, {"1": "ADC_SET", "2": "GND"})
comp("R20", "Device:R", "470", 203.2, 213.36, {"1": "+3V3", "2": "COMB_N"})
comp("R22", "Device:R", "33", 223.52, 213.36, {"1": "COMB_N", "2": "COMB_SENS"})
comp("R21", "Device:R", "10k", 243.84, 213.36, {"1": "COMB_N", "2": "ADC_COMB"})
comp("C20", "Device:C", "1µF", 264.16, 213.36, {"1": "ADC_COMB", "2": "COMB_RET"})
# retornos dos sensores: cada um encontra o GND num ponto só, junto do ESP32
comp("R70", "Device:R", "0Ω", 0, 0, {"1": "NTC_RET", "2": "GND"})
comp("R73", "Device:R", "0Ω", 0, 0, {"1": "COMB_RET", "2": "GND"})
# tensão da bateria (pelo ACC: não consome nada com a chave desligada)
comp("R71", "Device:R", "100k", 0, 0, {"1": "ACC", "2": "ADC_VBAT"})
comp("R72", "Device:R", "22k", 0, 0, {"1": "ADC_VBAT", "2": "GND"})
comp("C71", "Device:C", "100nF", 0, 0, {"1": "ADC_VBAT", "2": "GND"})
# relé do farol comandado pelo ESP32 (motor ligado = bateria carregando)
comp("R46", "Device:R", "1k", 0, 0, {"1": "FAROL_CTL", "2": "FAROL_G"})
comp("R47", "Device:R", "100k", 0, 0, {"1": "FAROL_G", "2": "GND"})
comp("Q43", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "FAROL_G", "2": "GND", "3": "K1_DRV"})
comp("D4", "Device:D", "1N4148", 0, 0, {"1": "+12F", "2": "K1_DRV"})
comp("SW1", "Switch:SW_Push", "CAL", 213.36, 238.76, {"1": "CAL", "2": "GND"})
_ESP = {"5V": "+5V", "3V3": "+3V3", "GND": "GND", "GPIO34": "ADC_NTC", "GPIO35": "ADC_SET", "GPIO32": "ADC_COMB",
        "GPIO33": "CAL", "GPIO36": "ADC_VBAT", "GPIO39": "SETA_SENSE", "GPIO4": "Q0", "GPIO13": "Q1", "GPIO18": "Q2", "GPIO19": "Q3", "GPIO21": "Q4",
        "GPIO22": "Q5", "GPIO23": "Q6", "GPIO25": "Q7", "GPIO26": "FAN_CTL", "GPIO27": "RES_CTL", "GPIO14": "FAROL_CTL", "GPIO2": "PISCA_CTL"}
comp("U2", "Agrale:ESP32-PICO-D4_Placa", "ESP32-PICO-D4 (placa)", 312.42, 101.6,
     {str(i + 1): _ESP[n] for i, n in enumerate(ESP_ESQ + ESP_DIR)})
for k in range(8):
    y = 45.72 + 25.4 * k
    topo = "MOST_SIG" if k == 0 else f"T{k}"
    base = "GND" if k == 7 else f"T{k + 1}"
    comp(f"R{30 + k}", "Device:R", "23.7 1% 0.5W", 381.0, y, {"1": topo, "2": base})
    comp(f"Q{20 + k}", "Transistor_FET:AO3400A", "AO3400", 406.4, y, {"1": f"G{k}", "2": "GND", "3": topo})
    comp(f"R{50 + k}", "Device:R", "100", 431.8, y, {"1": f"Q{k}", "2": f"G{k}"})
    comp(f"R{60 + k}", "Device:R", "100k", 452.12, y, {"1": f"G{k}", "2": "GND"})
comp("R40", "Device:R", "1k", 497.84, 50.8, {"1": "FAN_CTL", "2": "FAN_G"})
comp("R43", "Device:R", "100k", 518.16, 50.8, {"1": "FAN_G", "2": "GND"})
comp("Q40", "Transistor_FET:2N7002", "2N7002", 497.84, 76.2, {"1": "FAN_G", "2": "GND", "3": "FAN_B"})
comp("R9", "Device:R", "2k2", 518.16, 76.2, {"1": "FAN_B", "2": "Q1_B"})
comp("R10", "Device:R", "10k", 538.48, 76.2, {"1": "Q1_B", "2": "+12F"})
comp("Q1", "Transistor_BJT:BC327", "BC327", 518.16, 101.6, {"1": "FAN_DRV", "2": "Q1_B", "3": "+12F"})
comp("D2", "Device:D", "1N4148", 538.48, 101.6, {"1": "FAN_DRV", "2": "GND"})
comp("R41", "Device:R", "1k", 497.84, 142.24, {"1": "RES_CTL", "2": "RES_G"})
comp("R45", "Device:R", "100k", 518.16, 142.24, {"1": "RES_G", "2": "GND"})
comp("Q41", "Transistor_FET:2N7002", "2N7002", 497.84, 167.64, {"1": "RES_G", "2": "GND", "3": "RES_B"})
comp("R44", "Device:R", "2k2", 518.16, 167.64, {"1": "RES_B", "2": "Q42_B"})
comp("R42", "Device:R", "10k", 538.48, 167.64, {"1": "Q42_B", "2": "+12F"})
comp("Q42", "Transistor_FET:DMP3099L", "DMP3099L", 518.16, 193.04, {"1": "Q42_B", "2": "+12F", "3": "RESERVA"})
# pisca eletrônico: ESP32 liga e desliga o SETA (lâmpadas incandescentes; serve também para LED)
comp("R87", "Device:R", "1k", 0, 0, {"1": "PISCA_CTL", "2": "PISCA_G"})
comp("R88", "Device:R", "100k", 0, 0, {"1": "PISCA_G", "2": "GND"})
comp("Q47", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "PISCA_G", "2": "GND", "3": "PISCA_B"})
comp("R89", "Device:R", "1k", 0, 0, {"1": "PISCA_B", "2": "Q46_G"})
comp("R90", "Device:R", "10k", 0, 0, {"1": "Q46_G", "2": "ACC"})
comp("Q46", "Transistor_FET:IRF4905", "IRF4905", 0, 0, {"1": "Q46_G", "2": "SETA", "3": "ACC"})
# leitura do comando de seta (punho em E/D puxa o SETA para o terra pelas lâmpadas)
comp("R86", "Device:R", "10k", 0, 0, {"1": "+12F", "2": "SETA"})
comp("R84", "Device:R", "47k", 0, 0, {"1": "SETA", "2": "SETA_SENSE"})
comp("R85", "Device:R", "10k", 0, 0, {"1": "SETA_SENSE", "2": "GND"})
comp("F20", "Device:Polyfuse", "PTC 0.5A", 518.16, 228.6, {"1": "+12F", "2": "MOST_12V"})
TEXTOS_PCB = [(20.32, 25.4, "Conectores"), (93.98, 25.4, "Fusíveis e relés"), (198.12, 25.4, "Alimentação e entradas"),
              (292.1, 25.4, "ESP32"), (375.92, 25.4, "Mostrador de combustível (sensor virtual 0–190Ω)"),
              (492.76, 25.4, "Acionamentos")]
NOTA_PCB = ("ESP32 alimentado pela ignição (ACC) para não descarregar a bateria com a moto desligada. "
            "Relé principal K4: a botão de ignição só aciona a bobina (F1 3A); a corrente da moto passa por F7 15A e pelo contato de K4. "
            "Farol à prova de falha: K1 em repouso acende o FAROL; o ESP32 aciona K1 (luz de posição) só com a chave ligada e o motor parado "
            "(bateria < ~13,3 V). ESP32 sem energia ou travado = farol aceso. "
            "Ventoinha: fusível próprio F6; interruptor térmico de reserva no chicote em paralelo com K2; firmware liga a ventoinha se o NTC sair da faixa. "
            "Pisca: Q46 comandado pelo ESP32 (~1,5 Hz); SETA_SENSE indica seta selecionada no punho (pisca rápido se uma lâmpada queimar). "
            "NTC_RET e COMB_RET: retorno próprio de cada sensor, ligado ao GND só em R70/R73 (junto do ESP32). "
            "Conectores: J1 Deutsch DT15-12PA, J2 DT15-6P, J3 rabicho do DTP04-2P (25 A). "
            "R1 depende do sensor NTC: definir após medir. Firmware e mapa de pinos: draw.io, página Central ESP32.")


# ----------------------------------------------------------- Chicote (dados)
def chicote():
    dados = json.load(open(os.path.join(AQUI, "..", "dados", "chicote.json"), encoding="utf-8"))
    pino_rede = {}
    for nome, r in dados["redes"].items():
        for c, p in r["pinos"]:
            pino_rede[(c, p)] = nome
    comps, x, y, larg = [], 45.72, 45.72, 76.2
    # J1/J2 da PCB aparecem no chicote como os plugues que encaixam neles (P1/P2)
    ordem = sorted(dados["conectores"], key=lambda k: (k not in ("J1", "J2", "J3"), k.startswith(("BAT", "ESTATOR", "BOB", "VELA")), k))
    for k in ordem:
        c = dados["conectores"][k]
        n = c["pinos"]
        h = n * 2.54 + 17.78
        if y + h > 380:
            x += larg; y = 45.72
        ref = {"J1": "P1", "J2": "P2", "J3": "P3"}.get(k, k)
        desc = c["descricao"] if k not in ("J1", "J2", "J3") else f"Plugue do {k} — " + c["descricao"]
        cy = y + math.ceil((n - 1) / 2) * 2.54
        comps.append(dict(ref=ref, lib=f"Connector_Generic:Conn_01x{n:02d}", valor=desc, x=x, y=round(cy / 2.54) * 2.54,
                          pinos={str(p): pino_rede.get((k, p)) for p in range(1, n + 1)}, fp="", placa=False))
        y += h
    import textwrap
    linhas = []
    for nome, r in sorted(dados["redes"].items()):
        b = r.get("bitola")
        txt = f"{nome} ({r['cor']}, {b if isinstance(b, str) else str(b).replace('.', ',') + ' mm²'}): " + ", ".join(f"{c}.{p}" for c, p in r["pinos"])
        linhas += textwrap.wrap(txt, 95, subsequent_indent="      ")
    pend = [p for p in dados["_leia"] if p.startswith("Pendências")]
    return comps, linhas, pend


# ---------------------------------------------------------------- emissão
def folha(comps, globais, raiz, folha_uuid, titulo, papel, textos, extra_txt):
    usados, corpo = {}, []
    caminho = f"/{raiz}/{folha_uuid}"
    for c in comps:
        defn = definicao(c["lib"]); usados[c["lib"]] = defn
        pins = pinos_de(defn)
        assert set(c["pinos"]) == set(pins), (c["ref"], set(c["pinos"]) ^ set(pins))
        meia = max(abs(p[1]) for p in pins.values()) if (c["lib"].startswith(("Agrale:", "Connector"))) else 3.81
        x, y, ref = c["x"], c["y"], c["ref"]
        sim = "yes" if c["placa"] else "no"
        props = [["property", '"Reference"', q(ref), ["at", f2(x + 3.81), f2(y - meia - 1.27), "0"], FONTE + [["justify", "left"]]],
                 ["property", '"Value"', q(c["valor"]), ["at", f2(x + 3.81), f2(y + meia + 2.54), "0"], FONTE + [["justify", "left"]]],
                 ["property", '"Footprint"', q(c["fp"]), ["at", f2(x), f2(y), "0"], FONTE + ["hide"]],
                 ["property", '"Datasheet"', '""', ["at", f2(x), f2(y), "0"], FONTE + ["hide"]]]
        corpo.append(["symbol", ["lib_id", q(c["lib"])], ["at", f2(x), f2(y), "0"], ["unit", "1"], ["exclude_from_sim", "no"],
                      ["in_bom", "yes"], ["on_board", sim], ["dnp", "no"], ["uuid", U("sym", folha_uuid, ref)]] + props +
                     [["pin", q(n), ["uuid", U("pin", folha_uuid, ref, n)]] for n in pins] +
                     [["instances", ["project", q(PROJETO), ["path", q(caminho), ["reference", q(ref)], ["unit", "1"]]]]])
        for n, (px, py, ang) in pins.items():
            tx, ty = x + px, y - py
            rede = c["pinos"][n]
            if rede is None:
                corpo.append(["no_connect", ["at", f2(tx), f2(ty)], ["uuid", U("nc", folha_uuid, ref, n)]]); continue
            dx, dy = round(-math.cos(math.radians(ang))), round(math.sin(math.radians(ang)))
            ex, ey = tx + 2.54 * dx, ty + 2.54 * dy
            corpo.append(["wire", ["pts", ["xy", f2(tx), f2(ty)], ["xy", f2(ex), f2(ey)]],
                          ["stroke", ["width", "0"], ["type", "default"]], ["uuid", U("w", folha_uuid, ref, n)]])
            la = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[(dx, dy)]
            just = "left" if la in (0, 90) else "right"
            if rede in globais or not c["placa"]:
                corpo.append(["global_label", q(rede), ["shape", "passive"], ["at", f2(ex), f2(ey), str(la)], ["fields_autoplaced", "yes"],
                              FONTE + [["justify", just]], ["uuid", U("g", folha_uuid, ref, n)],
                              ["property", '"Intersheetrefs"', '"${INTERSHEET_REFS}"', ["at", f2(ex), f2(ey), "0"],
                               FONTE + [["justify", just], "hide"]]])
            else:
                corpo.append(["label", q(rede), ["at", f2(ex), f2(ey), str(la)], ["fields_autoplaced", "yes"],
                              FONTE + [["justify", just, "bottom"]], ["uuid", U("l", folha_uuid, ref, n)]])
    for tx, ty, t in textos:
        corpo.append(["text", q(t), ["exclude_from_sim", "no"], ["at", f2(tx), f2(ty), "0"],
                      ["effects", ["font", ["size", "2.54", "2.54"], ["thickness", "0.508"], "bold"], ["justify", "left", "bottom"]],
                      ["uuid", U("t", folha_uuid, t)]])
    for tx, ty, t, tam in extra_txt:
        corpo.append(["text", q(t), ["exclude_from_sim", "no"], ["at", f2(tx), f2(ty), "0"],
                      ["effects", ["font", ["size", tam, tam]], ["justify", "left", "top"]], ["uuid", U("x", folha_uuid, t[:40])]])
    return ["kicad_sch", ["version", "20231120"], ["generator", '"eeschema"'], ["generator_version", '"8.0"'],
            ["uuid", folha_uuid], ["paper", q(papel)],
            ["title_block", ["title", q(titulo)], ["company", '"Agrale"'],
             ["comment", "1", '"Gerado por kicad/gerar_kicad.py — não editar à mão; edite as fontes e gere de novo"']],
            ["lib_symbols"] + list(usados.values())] + corpo


def gravar(nome, doc):
    with open(os.path.join(AQUI, nome), "w", encoding="utf-8") as f:
        f.write(escrever(doc) + "\n")


def gerar():
    raiz, f_ch, f_pcb = U("raiz"), U("folha-chicote"), U("folha-pcb")
    ch_comps, linhas, pend = chicote()
    redes_pcb = {r for c in PCB for r in c["pinos"].values() if r}
    redes_ch = {r for c in ch_comps for r in c["pinos"].values() if r}
    globais = (redes_pcb & redes_ch) | {"GND"}
    # folha do chicote com fios contínuos (ver chicote_desenho.py)
    import chicote_desenho as cd
    dados = json.load(open(os.path.join(AQUI, "..", "dados", "chicote.json"), encoding="utf-8"))
    Fch, ybar_fim, larg, alt = cd.desenhar(dados, globais)
    erros = cd.validar(Fch)
    assert not erros, f"curto no desenho do chicote: {erros[:5]}"
    por_col = -(-len(linhas) // 3)
    extras = [(12.7, ybar_fim + 15, "Fios (rede, cor do fio = base + listra, bitola, ligações)", 1.778, True)]
    for i in range(0, len(linhas), por_col):
        extras.append((12.7 + (larg / 3) * (i // por_col), ybar_fim + 22, "\n".join(linhas[i:i + por_col]), 1.27, False))
    extras.append((12.7, 25.4, "\n".join(pend + ["P1/P2 encaixam nos conectores J1/J2 da PCB (folha Caixa de dispositivos). "
                                               "Montagem: chicote-montagem/chicote.html (WireViz, mesmos dados)."]), 1.524, False))
    gravar("chicote.kicad_sch", cd.emitir(Fch, raiz, f_ch, larg, alt, extras))
    import pcb_desenho as pd
    Dp = pd.desenhar(PCB, globais)
    erros = cd.validar(Dp.F)
    assert not erros, f"curto no desenho da PCB: {erros[:5]}"
    gravar("caixa-dispositivos.kicad_sch", pd.emitir(Dp, raiz, f_pcb, NOTA_PCB))
    folhas = []
    for i, (fu, nome, arq) in enumerate([(f_ch, "Chicote", "chicote.kicad_sch"),
                                         (f_pcb, "Caixa de dispositivos (PCB)", "caixa-dispositivos.kicad_sch")]):
        x = 30 + 110 * i
        folhas.append(["sheet", ["at", f2(x), "50"], ["size", "80", "40"], ["fields_autoplaced", "yes"],
                       ["stroke", ["width", "0.1524"], ["type", "solid"]], ["fill", ["color", "0", "0", "0", "0.0000"]],
                       ["uuid", fu],
                       ["property", '"Sheetname"', q(nome), ["at", f2(x), "49.3", "0"], FONTE + [["justify", "left", "bottom"]]],
                       ["property", '"Sheetfile"', q(arq), ["at", f2(x), "90.6", "0"], FONTE + [["justify", "left", "top"]]],
                       ["instances", ["project", q(PROJETO), ["path", q("/" + raiz), ["page", q(i + 2)]]]]])
    gravar("agrale.kicad_sch", ["kicad_sch", ["version", "20231120"], ["generator", '"eeschema"'], ["generator_version", '"8.0"'],
                                ["uuid", raiz], ["paper", '"A4"'],
                                ["title_block", ["title", '"Agrale — sistema elétrico"'], ["company", '"Agrale"']],
                                ["lib_symbols"]] + folhas +
           [["text", q("Abra cada folha: Chicote (visão completa do chicote) e Caixa de dispositivos (PCB).\n"
                       "As redes dos conectores J1/J2 e o GND são globais: a verificação elétrica cobre as duas folhas."),
             ["exclude_from_sim", "no"], ["at", "30", "110", "0"], FONTE + [["justify", "left", "top"]], ["uuid", U("raiz-txt")]],
            ["sheet_instances", ["path", '"/"', ["page", '"1"']]]])
    lib = ["kicad_symbol_lib", ["version", "20231120"], ["generator", '"gerar_kicad"'], ["generator_version", '"8.0"']]
    for s in CUSTOM.values():
        s2 = list(s); s2[1] = q(s[1].strip('"').split(":")[1]); lib.append(s2)
    gravar("Agrale.kicad_sym", lib)
    with open(os.path.join(AQUI, "sym-lib-table"), "w", encoding="utf-8") as f:
        f.write('(sym_lib_table\n  (version 7)\n  (lib (name "Agrale")(type "KiCad")(uri "${KIPRJMOD}/Agrale.kicad_sym")(options "")(descr "Símbolos do projeto"))\n)\n')
    pro = os.path.join(AQUI, PROJETO + ".kicad_pro")
    if not os.path.exists(pro):
        with open(pro, "w", encoding="utf-8") as f:
            f.write('{\n  "meta": {\n    "filename": "%s.kicad_pro",\n    "version": 1\n  }\n}\n' % PROJETO)
    print(f"Chicote: {len(ch_comps)} conectores | PCB: {len(PCB)} componentes | redes globais: {len(globais)}")


if __name__ == "__main__":
    gerar()
