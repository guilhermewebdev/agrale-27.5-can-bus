#!/usr/bin/env python3
"""Gera o projeto KiCad "agrale": folha raiz + folha Chicote (a partir de ../dados/chicote.json, compartilhado com o
documento de montagem WireViz). Também guarda a infraestrutura de símbolos e a classe Tabela usada pela controladora
genérica (gerar_controladora.py: projeto kicad/controladora, a mesma placa nas duas caixas).

Cada pino recebe um rótulo com o nome da rede; as redes que chegam às controladoras são rótulos globais.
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


def simbolo_wireguard(nome):
    """PROFET Wire Guard 12V (BTG7007A-1EPW, PG-TSDSO-14): fusível eletrônico com proteção I²t do fio por hardware
    (1 GND, 2 IN, 3 DEN, 4 IS, 5 I2t, 6 IDL, 7 OCT, 11 n.c., 8-10/12-14 OUT, ilha térmica = VS). Mesma disposição
    da PROFET (IN/DEN/IS à esquerda, VS/OUT à direita) mais I2t embaixo à esquerda e OCT/IDL à direita."""
    def pino(num, nomep, x, y, ang, oculto=False):
        return ["pin", "passive", "line", ["at", f2(x), f2(y), ang], ["length", "2.54"]] + (["hide"] if oculto else []) + \
               [["name", q(nomep), FONTE], ["number", q(num), FONTE]]
    pinos = [pino("2", "IN", -10.16, 2.54, "0"), pino("3", "DEN", -10.16, 0, "0"), pino("4", "IS", -10.16, -2.54, "0"),
             pino("5", "I2t", -10.16, -5.08, "0"), pino("15", "VS", 10.16, 2.54, "180"), pino("7", "OCT", 10.16, 0, "180"),
             pino("6", "IDL", 10.16, -5.08, "180"), pino("1", "GND", 0, -10.16, "90")]
    pinos += [pino(n, "OUT", 10.16, -2.54, "180", oculto=(n != "8")) for n in ("8", "9", "10", "11", "12", "13", "14")]
    return ["symbol", q("Agrale:" + nome), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            ["property", '"Reference"', '"U"', ["at", "0", "8.89", "0"], FONTE],
            ["property", '"Value"', q(nome), ["at", "0", "6.35", "0"], FONTE],
            ["property", '"Footprint"', '""', ["at", "0", "0", "0"], FONTE + ["hide"]],
            ["property", '"Datasheet"', '""', ["at", "0", "0", "0"], FONTE + ["hide"]],
            ["symbol", q(f"{nome}_0_1"), ["rectangle", ["start", "-7.62", "5.08"], ["end", "7.62", "-7.62"],
                                         ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]],
            ["symbol", q(f"{nome}_1_1")] + pinos]


def simbolo_profet(nome):
    """PROFET+2 12V de 1 canal (BTS7004-1EPP / BTS7008-1EPP, PG-TSDSO-14): pinagem conforme datasheet Infineon
    (1 GND, 2 IN, 3 DEN, 4 IS, 5-7/11 n.c., 8-10/12-14 OUT, ilha térmica = VS). Pinos OUT empilhados (só o 8 aparece)."""
    def pino(num, nomep, x, y, ang, oculto=False):
        return ["pin", "passive", "line", ["at", f2(x), f2(y), ang], ["length", "2.54"]] + (["hide"] if oculto else []) + \
               [["name", q(nomep), FONTE], ["number", q(num), FONTE]]
    pinos = [pino("2", "IN", -10.16, 2.54, "0"), pino("3", "DEN", -10.16, 0, "0"), pino("4", "IS", -10.16, -2.54, "0"),
             pino("15", "VS", 10.16, 2.54, "180"), pino("1", "GND", 0, -10.16, "90")]
    # pino 11 é n.c. (não ligado internamente): fica junto da saída para a barra de cobre sobre os pinos 8–14
    pinos += [pino(n, "OUT", 10.16, -2.54, "180", oculto=(n != "8")) for n in ("8", "9", "10", "11", "12", "13", "14")]
    return ["symbol", q("Agrale:" + nome), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            ["property", '"Reference"', '"U"', ["at", "0", "8.89", "0"], FONTE],
            ["property", '"Value"', q(nome), ["at", "0", "6.35", "0"], FONTE],
            ["property", '"Footprint"', '""', ["at", "0", "0", "0"], FONTE + ["hide"]],
            ["property", '"Datasheet"', '""', ["at", "0", "0", "0"], FONTE + ["hide"]],
            ["symbol", q(f"{nome}_0_1"), ["rectangle", ["start", "-7.62", "5.08"], ["end", "7.62", "-7.62"],
                                         ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]],
            ["symbol", q(f"{nome}_1_1")] + pinos]


# módulo ESP32-S3-WROOM-1 soldado na placa (montado pela JLCPCB): pino do símbolo/footprint oficial -> nome do sinal.
# O ESP32-S3 tem USB próprio (GPIO19/20): um cabo USB-C comum alimenta e grava, e entra em gravação sozinho.
ESP_MOD = {"1": "GND", "2": "3V3", "3": "EN", "4": "GPIO4", "5": "GPIO5", "6": "GPIO6", "7": "GPIO7", "8": "GPIO15",
           "9": "GPIO16", "10": "GPIO17", "11": "GPIO18", "12": "GPIO8", "13": "USB_D-", "14": "USB_D+", "15": "GPIO3",
           "16": "GPIO46", "17": "GPIO9", "18": "GPIO10", "19": "GPIO11", "20": "GPIO12", "21": "GPIO13", "22": "GPIO14",
           "23": "GPIO21", "24": "GPIO47", "25": "GPIO48", "26": "GPIO45", "27": "GPIO0", "28": "GPIO35", "29": "GPIO36",
           "30": "GPIO37", "31": "GPIO38", "32": "GPIO39", "33": "GPIO40", "34": "GPIO41", "35": "GPIO42", "36": "RXD0",
           "37": "TXD0", "38": "GPIO2", "39": "GPIO1", "40": "GND", "41": "GND"}
CUSTOM = {
    "YC164": simbolo_custom("YC164", "RN", 10.16, ["R1A", "R2A", "R3A", "R4A"], ["R4B", "R3B", "R2B", "R1B"]),
    "2N7002BKS": simbolo_custom("2N7002BKS", "Q", 10.16, ["S1", "G1", "D2"], ["S2", "G2", "D1"]),
    "Buck_5V": simbolo_custom("Buck_5V", "U", 15.24, ["IN+", "GND"], ["OUT+"]),
    "BTS7004-1EPP": simbolo_profet("BTS7004-1EPP"),
    "BTS7008-1EPP": simbolo_profet("BTS7008-1EPP"),
    "BTG7007A-1EPW": simbolo_wireguard("BTG7007A-1EPW"),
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
class Tabela(list):
    """Componentes de uma placa: referência, símbolo, valor, posição (não usada no desenho) e a rede de cada pino."""

    def comp(self, ref, lib_id, valor, x, y, pinos, fp=""):
        self.append(dict(ref=ref, lib=lib_id, valor=valor, x=x, y=y, pinos=pinos, fp=fp, placa=True))

    def fonte5v(self):
        """Fonte de 5 V na placa (no lugar do módulo buck de 44 × 21 mm): TI LMR16006YQ5 (4–40 V, 0,6 A, saída fixa de
        5 V, SOT-23-6), indutor de 10 µH (Sunlord SWPA4020S100MT, 4 × 4 mm), diodo Schottky SS14, bootstrap 100 nF.
        A entrada (BUCK_IN) já tem C88 e o +5V tem C87; o SMBJ18A limita a entrada abaixo de ~29 V."""
        self.comp("U1", "Regulator_Switching:LMR16006YQ5", "LMR16006YQ5", 0, 0,
                  {"1": "BUCK_CB", "2": "GND", "3": "+5V", "4": "BUCK_EN", "5": "BUCK_IN", "6": "BUCK_SW"})
        self.comp("R66", "Device:R", "100k", 0, 0, {"1": "BUCK_IN", "2": "BUCK_EN"})
        self.comp("C65", "Device:C", "100nF", 0, 0, {"1": "BUCK_CB", "2": "BUCK_SW"})
        self.comp("L1", "Device:L", "10µH 1A", 0, 0, {"1": "BUCK_SW", "2": "+5V"})
        self.comp("D21", "Device:D_Schottky", "SS14", 0, 0, {"1": "BUCK_SW", "2": "GND"})

    def esp32(self, mapa):
        """Módulo ESP32-S3-WROOM-1 (U2) com USB-C de gravação (J20, vertical): um cabo USB-C comum alimenta a placa
        (por D20, com o +5V) e grava; o próprio chip entra em modo de gravação pelo USB, sem botão. 3,3 V por U20
        (AP2112K-3.3, baixa queda: funciona só com o USB). U21 protege as linhas do USB contra descarga eletrostática."""
        fixos = {"GND": "GND", "3V3": "+3V3", "EN": "ESP_EN", "USB_D-": "USB_DM", "USB_D+": "USB_DP", "GPIO38": "LED_ST"}
        self.comp("R78", "Device:R", "1k", 0, 0, {"1": "LED_ST", "2": "LED_A"})          # LED de status (no lugar do botão:
        self.comp("D22", "Device:LED", "LED verde", 0, 0, {"1": "GND", "2": "LED_A"})    # a gravação entra sozinha pelo USB)
        self.comp("U2", "RF_Module:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1-N8", 0, 0,
                  {p: (fixos.get(n) or mapa.get(n)) if n else None for p, n in ESP_MOD.items()})
        self.comp("C62", "Device:C", "100nF", 0, 0, {"1": "+3V3", "2": "GND"})        # desacoplamento junto do módulo
        self.comp("R60", "Device:R", "10k", 0, 0, {"1": "+3V3", "2": "ESP_EN"})       # EN: liga com atraso RC
        self.comp("C63", "Device:C", "1µF", 0, 0, {"1": "ESP_EN", "2": "GND"})
        self.comp("U20", "Regulator_Linear:AP2112K-3.3", "AP2112K-3.3", 0, 0, {"1": "+5V", "2": "GND", "3": "+5V", "4": None, "5": "+3V3"})
        self.comp("C60", "Device:C", "10µF", 0, 0, {"1": "+5V", "2": "GND"})
        self.comp("C61", "Device:C", "10µF", 0, 0, {"1": "+3V3", "2": "GND"})
        usb = {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "S1": "GND", "A4": "VBUS", "A9": "VBUS", "B4": "VBUS",
               "B9": "VBUS", "A5": "USB_CC1", "B5": "USB_CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM", "B7": "USB_DM",
               "A8": None, "B8": None}
        self.comp("J20", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C vertical (gravação)", 0, 0, usb)
        self.comp("R61", "Device:R", "5.1k", 0, 0, {"1": "USB_CC1", "2": "GND"})      # identifica como dispositivo (5 V do host)
        self.comp("R62", "Device:R", "5.1k", 0, 0, {"1": "USB_CC2", "2": "GND"})
        self.comp("D20", "Device:D_Schottky", "SS14", 0, 0, {"1": "+5V", "2": "VBUS"})   # o USB nunca recebe corrente da moto
        self.comp("U21", "Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", 0, 0,
                  {"1": "USB_DP", "6": "USB_DP", "3": "USB_DM", "4": "USB_DM", "5": "VBUS", "2": "GND"})

    def wireguard(self, ref, vs, out, inn, den, ri2t, curva, rgnd, cvs, rden=None):
        """Fusível eletrônico PROFET Wire Guard BTG7007A-1EPW: protege o fio sozinho (curva I²t escolhida por R entre o
        pino I2t e o GND), desliga e fica travado até o IN ficar baixo por > 100 ms (chave desligada e religada).
        OCT e IDL abertos (maior limite de sobrecorrente, para a partida das lâmpadas); IS sem uso."""
        r_i2t = {1: "9.76k", 2: "14.7k", 3: "21.5k", 4: "32.4k", 5: "46.4k", 6: "68.1k"}[curva]
        pinos = {"15": vs, "1": f"{ref}_GND", "2": inn, "3": den, "4": None, "5": f"{ref}_I2T", "6": None, "7": None}
        pinos.update({n: out for n in OUTP})
        self.comp(ref, "Agrale:BTG7007A-1EPW", "BTG7007A-1EPW", 0, 0, pinos)
        self.comp(ri2t, "Device:R", r_i2t, 0, 0, {"1": f"{ref}_I2T", "2": f"{ref}_GND"})    # curva I²t (datasheet)
        self.comp(rgnd, "Device:R", "47", 0, 0, {"1": f"{ref}_GND", "2": "GND"})
        self.comp(cvs, "Device:C", "100nF", 0, 0, {"1": vs, "2": "GND"})
        if rden:
            self.comp(rden, "Device:R", "4.7k", 0, 0, {"1": "GND", "2": den})

    def profet(self, ref, parte, vs, out, inn, den, is_, rgnd, cvs, valor=None):
        """Chave PROFET+2 com o RGND e o CVS do datasheet."""
        pinos = {"15": vs, "1": f"{ref}_GND", "2": inn, "3": den, "4": is_}
        pinos.update({n: out for n in OUTP})
        self.comp(ref, "Agrale:" + parte, valor or parte, 0, 0, pinos)
        self.comp(rgnd, "Device:R", "47", 0, 0, {"1": f"{ref}_GND", "2": "GND"})       # RGND (datasheet)
        self.comp(cvs, "Device:C", "100nF", 0, 0, {"1": vs, "2": "GND"})              # CVS (datasheet)

    def entrada(self, refs, contato, sinal, alim, para_massa):
        """Entrada de chave do chicote para o ESP32, aguenta 12 V e transientes da linha:
        resistor de limpeza do contato (~4 mA), divisor 10k/10k para a porta de um 2N7002 e pull-up de 10k no GPIO.
        para_massa: o contato fecha para a massa (sensores de neutro/óleo; resistor de limpeza puxa para o 12 V);
        senão o contato liga o 12 V na entrada (comandos dos punhos; resistor puxa para a massa)."""
        rl, rs, rg, rp, q = refs
        self.comp(rl, "Device:R", "3.3k", 0, 0, {"1": alim, "2": contato} if para_massa else {"1": contato, "2": "GND"})
        self.comp(rs, "Device:R", "10k", 0, 0, {"1": contato, "2": f"{sinal}_G"})
        self.comp(rg, "Device:R", "10k", 0, 0, {"1": f"{sinal}_G", "2": "GND"})
        self.comp(q, "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": f"{sinal}_G", "2": "GND", "3": sinal})
        self.comp(rp, "Device:R", "10k", 0, 0, {"1": "+3V3", "2": sinal})

    def agrupar_entradas(self, primeiras):
        """Agrupa só divisores/pull-ups de 10 kΩ e MOSFETs de entrada.

        Devolve as peças físicas do bloco e os equivalentes discretos para a simulação.
        """
        por_ref = {c["ref"]: c for c in self}
        limpeza = [f"R{n}" for n in primeiras]
        # Agrupa primeiro os resistores que têm a mesma função em cada canal.
        resistores = [por_ref[f"R{n + k}"] for canais in (primeiras[:4], primeiras[4:])
                      for k in (1, 2, 3) for n in canais]
        mosfets = [por_ref[f"Q{50 + k}"] for k in range(len(primeiras))]
        equivalentes = {c["ref"]: c for c in resistores + mosfets}
        for c in resistores + mosfets:
            self.remove(c)
        fisicos = list(limpeza)
        for i in range(0, len(resistores), 4):
            grupo = resistores[i:i + 4]
            pinos = dict.fromkeys(map(str, range(1, 9)))
            for k, r in enumerate(grupo, 1):
                assert r["valor"] == "10k"
                pinos[str(k)] = r["pinos"]["1"]
                pinos[str(9 - k)] = r["pinos"]["2"]
            ref = f"RN{140 + i // 4}"
            self.comp(ref, "Agrale:YC164", "YC164-FR-0710KL", 0, 0, pinos)
            fisicos.append(ref)
        for i in range(0, len(mosfets), 2):
            q1 = mosfets[i]
            if i + 1 == len(mosfets):
                self.append(q1)
                fisicos.append(q1["ref"])
                continue
            a, b = q1["pinos"], mosfets[i + 1]["pinos"]
            pinos = dict(zip(map(str, range(1, 7)), (a["2"], a["1"], b["3"], b["2"], b["1"], a["3"])))
            self.comp(q1["ref"], "Agrale:2N7002BKS", "2N7002BKS,115", 0, 0, pinos)
            fisicos.append(q1["ref"])
        return fisicos, equivalentes

    def can(self, u, cvcc, cvio, r1, r2, ct, d):
        """Transceptor CAN TJA1051T/3 (5 V, lógica 3,3 V pelo VIO), terminação dividida 2 × 60,4 Ω + 4,7 nF e protetor NUP2105L."""
        self.comp(u, "Interface_CAN_LIN:TJA1051T-3", "TJA1051T/3", 0, 0,
                  {"1": "CAN_TX", "2": "GND", "3": "+5V", "4": "CAN_RX", "5": "+3V3", "6": "CAN_L", "7": "CAN_H", "8": "GND"})
        self.comp(cvcc, "Device:C", "100nF", 0, 0, {"1": "+5V", "2": "GND"})
        self.comp(cvio, "Device:C", "100nF", 0, 0, {"1": "+3V3", "2": "GND"})
        self.comp(r1, "Device:R", "60.4", 0, 0, {"1": "CAN_H", "2": "CAN_TERM"})
        self.comp(r2, "Device:R", "60.4", 0, 0, {"1": "CAN_TERM", "2": "CAN_L"})
        self.comp(ct, "Device:C", "4.7nF", 0, 0, {"1": "CAN_TERM", "2": "GND"})
        self.comp(d, "Power_Protection:NUP2105L", "NUP2105L", 0, 0, {"1": "CAN_L", "2": "CAN_H", "3": "GND"})


OUTP = ("8", "9", "10", "11", "12", "13", "14")
# ----------------------------------------------------------- Chicote (dados)
def chicote():
    dados = json.load(open(os.path.join(AQUI, "..", "dados", "chicote.json"), encoding="utf-8"))
    pino_rede = {}
    for nome, r in dados["redes"].items():
        for c, p in r["pinos"]:
            pino_rede[(c, p)] = nome
    comps, x, y, larg = [], 45.72, 45.72, 76.2
    # conectores das caixas (J1…J5) aparecem no chicote como os plugues que encaixam neles (P1…P5)
    caixas = {k for k, c in dados["conectores"].items() if c.get("caixa")}
    ordem = sorted(dados["conectores"], key=lambda k: (k not in caixas, k.startswith(("BAT", "ESTATOR", "BOB", "VELA")), k))
    for k in ordem:
        c = dados["conectores"][k]
        n = c["pinos"]
        h = n * 2.54 + 17.78
        if y + h > 380:
            x += larg; y = 45.72
        ref = "P" + k[1:] if k in caixas else k
        desc = c["descricao"] if k not in caixas else f"Plugue do {k} — " + c["descricao"]
        cy = y + math.ceil((n - 1) / 2) * 2.54
        comps.append(dict(ref=ref, lib=f"Connector_Generic:Conn_01x{n:02d}", valor=desc, x=x, y=round(cy / 2.54) * 2.54,
                          pinos={str(p): pino_rede.get((k, p)) for p in range(1, n + 1)}, fp="", placa=False))
        y += h
    import textwrap
    linhas = []
    for nome, r in sorted(dados["redes"].items()):
        b = r.get("bitola")
        awg = dados.get("fio", {}).get("awg", {}).get(str(b))
        txt = f"{nome} ({r['cor']}, {b if isinstance(b, str) else str(b).replace('.', ',') + ' mm²' + (f'/{awg} AWG' if awg else '')}): " + ", ".join(f"{c}.{p}" for c, p in r["pinos"])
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
    raiz, f_ch = U("raiz"), U("folha-chicote")
    ch_comps, linhas, pend = chicote()
    dados = json.load(open(os.path.join(AQUI, "..", "dados", "chicote.json"), encoding="utf-8"))
    # redes que chegam às controladoras: rótulo global (a ligação entre os pinos da mesma caixa é feita pela placa)
    caixas = {k for k, c in dados["conectores"].items() if c.get("caixa")}
    globais = {n for n, r in dados["redes"].items() if any(c in caixas for c, _ in r["pinos"])} | {"GND"}
    import chicote_desenho as cd
    Fch, ybar_fim, larg, alt = cd.desenhar(dados, globais)
    erros = cd.validar(Fch)
    assert not erros, f"curto no desenho do chicote: {erros[:5]}"
    por_col = -(-len(linhas) // 3)
    extras = [(12.7, ybar_fim + 15, "Fios (rede, cor do fio = base + listra, bitola, ligações)", 1.778, True)]
    for i in range(0, len(linhas), por_col):
        extras.append((12.7 + (larg / 3) * (i // por_col), ybar_fim + 22, "\n".join(linhas[i:i + por_col]), 1.27, False))
    try:  # fios que atravessam cada divisa da moto (mesma topologia da montagem)
        import gerar_montagem
        awg = {float(k): v for k, v in dados.get("fio", {}).get("awg", {}).items()}
        for div, fs in gerar_montagem.passagens(dados).items():
            pend.append(f"{div}: {len(fs)} fios (feixe ~{gerar_montagem.diametro_feixe(fs, awg):.0f} mm) — "
                        + ", ".join(sorted(f['rede'] for f in fs)))
    except ImportError:
        pass
    extras.append((12.7, 25.4, "\n".join(pend + ["PENDÊNCIAS do projeto: notas em vermelho dentro dos blocos. P1–P4 encaixam nos conectores J1–J4 da controladora "
                                               "traseira e P5–P8 nos J5–J8 da controladora da frente: a mesma placa genérica nas duas caixas "
                                               "(projeto kicad/controladora, ver CONTROLADORA.md). As duas conversam pela rede CAN. "
                                               "Montagem: chicote-montagem/chicote.html (WireViz, mesmos dados)."]), 1.524, False))
    gravar("chicote.kicad_sch", cd.emitir(Fch, raiz, f_ch, larg, alt, extras))
    folhas = [["sheet", ["at", "30", "50"], ["size", "80", "40"], ["fields_autoplaced", "yes"],
               ["stroke", ["width", "0.1524"], ["type", "solid"]], ["fill", ["color", "0", "0", "0", "0.0000"]],
               ["uuid", f_ch],
               ["property", '"Sheetname"', q("Chicote"), ["at", "30", "49.3", "0"], FONTE + [["justify", "left", "bottom"]]],
               ["property", '"Sheetfile"', q("chicote.kicad_sch"), ["at", "30", "90.6", "0"], FONTE + [["justify", "left", "top"]]],
               ["instances", ["project", q(PROJETO), ["path", q("/" + raiz), ["page", '"2"']]]]]]
    gravar("agrale.kicad_sch", ["kicad_sch", ["version", "20231120"], ["generator", '"eeschema"'], ["generator_version", '"8.0"'],
                                ["uuid", raiz], ["paper", '"A4"'],
                                ["title_block", ["title", '"Agrale — chicote"'], ["company", '"Agrale"']],
                                ["lib_symbols"]] + folhas +
           [["text", q("Chicote completo da moto. As duas caixas usam a mesma controladora genérica (projeto kicad/controladora, "
                       "CONTROLADORA.md): P1–P4 encaixam na traseira, P5–P8 na da frente; as duas conversam pela rede CAN."),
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
    print(f"Chicote: {len(ch_comps)} conectores, {len(dados['redes'])} redes")


if __name__ == "__main__":
    gerar()
