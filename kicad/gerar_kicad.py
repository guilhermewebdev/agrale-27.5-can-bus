#!/usr/bin/env python3
"""Gera o projeto KiCad "agrale": folha raiz + folha Chicote + folha Caixa traseira (PCB).
e folha Caixa da frente (PCB) (gerada por gerar_frente.py).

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


def simbolo_profet2(nome):
    """PROFET+2 12V de 2 canais (BTS7008-2EPA, PG-TSDSO-14): 1 GND, 2 IN0, 3 DEN, 4 IS, 5 DSEL, 6 IN1, 7 n.c.,
    12–14 OUT0, 8–10 OUT1, ilha térmica = VS. O pino 11 (n.c., não ligado por dentro) não tem pad no footprint (deixa
    as duas barras de saída separadas). Pinos OUT empilhados (só o 12 e o 8 aparecem)."""
    def pino(num, nomep, x, y, ang, oculto=False):
        return ["pin", "passive", "line", ["at", f2(x), f2(y), ang], ["length", "2.54"]] + (["hide"] if oculto else []) + \
               [["name", q(nomep), FONTE], ["number", q(num), FONTE]]
    pinos = [pino("2", "IN0", -10.16, 5.08, "0"), pino("6", "IN1", -10.16, 2.54, "0"), pino("3", "DEN", -10.16, 0, "0"),
             pino("5", "DSEL", -10.16, -2.54, "0"), pino("4", "IS", -10.16, -5.08, "0"),
             pino("15", "VS", 10.16, 5.08, "180"), pino("7", "n.c.", 10.16, -5.08, "180"), pino("1", "GND", 0, -10.16, "90")]
    pinos += [pino(n, "OUT0", 10.16, 2.54, "180", oculto=(n != "12")) for n in ("12", "13", "14")]
    pinos += [pino(n, "OUT1", 10.16, 0, "180", oculto=(n != "8")) for n in ("8", "9", "10")]
    return ["symbol", q("Agrale:" + nome), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            ["property", '"Reference"', '"U"', ["at", "0", "11.43", "0"], FONTE],
            ["property", '"Value"', q(nome), ["at", "0", "8.89", "0"], FONTE],
            ["property", '"Footprint"', '""', ["at", "0", "0", "0"], FONTE + ["hide"]],
            ["property", '"Datasheet"', '""', ["at", "0", "0", "0"], FONTE + ["hide"]],
            ["symbol", q(f"{nome}_0_1"), ["rectangle", ["start", "-7.62", "7.62"], ["end", "7.62", "-7.62"],
                                         ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]],
            ["symbol", q(f"{nome}_1_1")] + pinos]


# módulo ESP32-S3-WROOM-1U (mesma pinagem do WROOM-1, antena externa) soldado na placa (montado pela JLCPCB): pino do símbolo/footprint oficial -> nome do sinal.
# O ESP32-S3 tem USB próprio (GPIO19/20): o conector J20 (4 pinos) com cabo adaptador USB-A alimenta e grava, e entra em gravação sozinho.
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
    "BTS7008-2EPA": simbolo_profet2("BTS7008-2EPA"),
    "BTS7040-2EPA": simbolo_profet2("BTS7040-2EPA"),
    # LM393: dois comparadores de coletor aberto num símbolo só (o da biblioteca tem três unidades)
    "LM393": simbolo_custom("LM393", "U", 12.7, ["OUTA", "INA-", "INA+", "GND"], ["INB+", "INB-", "OUTB", "VCC"]),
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
        """Módulo ESP32-S3-WROOM-1 (U2) com conector de gravação J20 (4 pinos, USB do próprio chip): um cabo adaptador
        USB-A alimenta a placa (por D20, com o +5V) e grava; o chip entra em modo de gravação pelo USB, sem botão. 3,3 V
        por U20 (AP2112K-3.3, baixa queda: funciona só com o USB); U24 (MCP120-315) segura o EN com o 3,3 V baixo."""
        fixos = {"GND": "GND", "3V3": "+3V3", "EN": "ESP_EN", "USB_D-": "USB_DM", "USB_D+": "USB_DP", "GPIO38": "LED_ST"}
        self.comp("R78", "Device:R", "1k", 0, 0, {"1": "LED_ST", "2": "LED_A"})          # LED de status (no lugar do botão:
        self.comp("D22", "Device:LED", "LED verde", 0, 0, {"1": "GND", "2": "LED_A"})    # a gravação entra sozinha pelo USB)
        self.comp("U2", "RF_Module:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1U-N8", 0, 0,
                  {p: (fixos.get(n) or mapa.get(n)) if n else None for p, n in ESP_MOD.items()})
        self.comp("C62", "Device:C", "100nF", 0, 0, {"1": "+3V3", "2": "GND"})        # desacoplamento junto do módulo
        self.comp("R60", "Device:R", "10k", 0, 0, {"1": "+3V3", "2": "ESP_EN"})       # EN: liga com atraso RC
        self.comp("C63", "Device:C", "1µF", 0, 0, {"1": "ESP_EN", "2": "GND"})
        # supervisor de tensão: segura o EN em zero com o 3,3 V abaixo de ~3,08 V (a ESP32-S3 pede ≥ 3,0 V), na partida do
        # motor ou com a bateria arriando devagar; evita a ESP32 rodar fora da faixa e gravar lixo na flash. Saída em dreno
        # aberto, então convive com o atraso RC de R60/C63; solta de novo só depois de ~120 ms com a tensão boa
        self.comp("U24", "Power_Supervisor:MCP120-xxxxTT", "MCP120-315", 0, 0, {"1": "ESP_EN", "2": "+3V3", "3": "GND"})
        self.comp("U20", "Regulator_Linear:AP2112K-3.3", "AP2112K-3.3", 0, 0, {"1": "+5V", "2": "GND", "3": "+5V", "4": None, "5": "+3V3"})
        self.comp("C60", "Device:C", "10µF", 0, 0, {"1": "+5V", "2": "GND"})
        self.comp("C61", "Device:C", "10µF", 0, 0, {"1": "+3V3", "2": "GND"})
        # gravação por um conector simples de 4 pinos (5 V, D−, D+, GND) e um cabo adaptador USB-A (um carregador ou
        # porta USB-A entrega 5 V sem os resistores CC do USB-C); some o USB-C de 16 vias e a proteção dele, que
        # tomavam o andar de cima. Usado só na bancada, com a caixa aberta.
        self.comp("J20", "Connector_Generic:Conn_01x04", "Gravação USB (5V D- D+ GND)", 0, 0,
                  {"1": "VBUS", "2": "USB_DM", "3": "USB_DP", "4": "GND"})
        self.comp("D20", "Device:D_Schottky", "SS14", 0, 0, {"1": "+5V", "2": "VBUS"})   # o USB nunca recebe corrente da moto

    def wireguard(self, ref, vs, out, inn, den, ri2t, curva, rgnd, cvs, rden=None):
        """Fusível eletrônico PROFET Wire Guard BTG7007A-1EPW: protege o fio sozinho (curva I²t escolhida por R entre o
        pino I2t e o GND), desliga e fica travado até o IN ficar baixo por > 100 ms (chave desligada e religada).
        OCT e IDL abertos (maior limite de sobrecorrente, para a partida das lâmpadas); IS sem uso."""
        # valores do datasheet (E96); a curva 6 usa 68k (basic na JLCPCB, 0,15 % do 68,1k: dentro da tolerância de 1 %)
        r_i2t = {1: "9.76k", 2: "14.7k", 3: "21.5k", 4: "32.4k", 5: "46.4k", 6: "68k"}[curva]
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
PCB = Tabela()        # a caixa (placa única, atrás, sem microcontrolador)
comp = PCB.comp
OUT0, OUT1 = ("12", "13", "14"), ("8", "9", "10")


def profet2(ref, out0, out1, in0, in1, rgnd, cvs, rden, peca="BTS7008-2EPA"):
    """PROFET+2 de dois canais, mesma pinagem e encapsulamento: BTS7008-2EPA (2 × 8 mΩ, 7,5 A nominais, desarme 77–99 A)
    ou BTS7040-2EPA (2 × 19 mΩ, 3,5 A nominais, desarme 40–52 A). VS na BAT+, RGND e CVS do datasheet, DEN e DSEL
    juntos num 10 kΩ ao GND (diagnóstico sem uso), IS aberto (datasheet: "if not used: left open")."""
    pinos = {"15": "BAT+", "1": f"{ref}_GND", "2": in0, "6": in1, "3": f"{ref}_DEN", "5": f"{ref}_DEN", "4": None, "7": None}
    pinos.update({n: out0 for n in OUT0})
    pinos.update({n: out1 for n in OUT1})
    comp(ref, f"Agrale:{peca}", peca, 0, 0, pinos)
    comp(rgnd, "Device:R", "47", 0, 0, {"1": f"{ref}_GND", "2": "GND"})
    comp(cvs, "Device:C", "100nF", 0, 0, {"1": "BAT+", "2": "GND"})
    comp(rden, "Device:R", "10k", 0, 0, {"1": f"{ref}_DEN", "2": "GND"})


def lm393(ref, a, b, cdec):
    """LM2903 (dois comparadores de coletor aberto, o LM393 de −40 a 105 °C; 2026-12-11: o LM393 é só 0 a 70 °C) no +5V;
    a/b = (saída, entrada −, entrada +). O símbolo e os modelos de simulação continuam com o nome LM393 (mesmo circuito)."""
    comp(ref, "Agrale:LM393", "LM2903", 0, 0, {"1": a[0], "2": a[1], "3": a[2], "4": "GND",
                                             "5": b[2], "6": b[1], "7": b[0], "8": "+5V"})
    comp(cdec, "Device:C", "100nF", 0, 0, {"1": "+5V", "2": "GND"})


def r(ref, valor, a, b, **kw):
    comp(ref, "Device:R", valor, 0, 0, {"1": a, "2": b})
    if kw.get("pacote"):
        PCB[-1]["pacote"] = kw["pacote"]


# ---------------------------------------------------------------- conectores (Mini-Fit Jr. na borda da placa)
comp("J1", "Connector_Generic:Conn_01x12", "Mini-Fit Jr. 12 vias: potência (faróis, setas, ACC, freio, buzina, ventoinha)", 0, 0, {
    "1": "FAROL_BAIXO", "2": "FAROL_ALTO", "3": "SETA_E", "4": "SETA_D", "5": "ACC", "6": "SETA_E", "7": "SETA_D",
    "8": "ACC", "9": "LUZ_FREIO", "10": "BUZINA", "11": "COOLER", "12": None})
comp("J2", "Connector_Generic:Conn_01x16", "Micro-Fit 3.0 16 vias: sinais (chave, AUX, sensores, mostrador, punhos, painel, estator)", 0, 0, {
    "1": "CHAVE", "2": "AUX", "3": "NTC", "4": "NTC_RET", "5": "COMB_SENS", "6": "COMB_RET", "7": "MOST_SIG", "8": "SEL_ALTO",
    "9": "SW_SETA_E", "10": "SW_SETA_D", "11": "SW_BUZINA", "12": "FREIO_D", "13": "SW_ALERTA", "14": "IND_ALERTA",
    "15": "RESERVA", "16": "ESTATOR_A"})
comp("J3", "Connector_Generic:Conn_01x02", "Mega-Fit 2 vias: cabo da bateria (BAT+, GND)", 0, 0, {"1": "BAT+", "2": "GND"})
# ---------------------------------------------------------------- proteção
comp("D1", "Device:D_TVS", "SMBJ36A", 0, 0, {"1": "BAT+", "2": "GND"})              # transientes; unidirecional: bateria invertida queima o fusível principal
comp("F1", "Device:Polyfuse", "0.5A 30V PTC", 0, 0, {"1": "BAT+", "2": "AUX"})       # AUX: botão de ignição e sensor de presença
# ---------------------------------------------------------------- chaves (PROFET+2 de dois canais, todas na BAT+)
# 2026-12-09 (testes de energia, PLACA-SIMPLES.md): setas e ventoinha/ACC na BTS7040-2EPA. Com a de 8 mΩ um curto de
# 0,3–1 Ω (fio esfolado, ventoinha travada) puxava 15–40 A sem desarmar (disparo 77–99 A) e a trilha virava o fusível;
# a de 19 mΩ desarma com 40–52 A e esquenta 2,4× mais, cortando por temperatura bem antes. Faróis e freio/buzina seguem
# na de 8 mΩ (lâmpadas de 55/60 W: partida a frio de ~27 A, perto do disparo da menor).
# Sem chave geral: com todos os IN em zero (chave desligada) cada chip dorme (µA). Cada IN aceita o fio de 12 V direto por
# 15 kΩ: grampo interno de ~7 V e até 2 mA (datasheet, tabela 7); (29 V − 6,5 V)/15 kΩ = 1,5 mA no pior transiente.
profet2("U1", "FAROL_BAIXO", "FAROL_ALTO", "BAIXO_IN", "ALTO_IN", "R1", "C1", "R5")
profet2("U2", "SETA_E", "SETA_D", "SETA_E_IN", "SETA_D_IN", "R2", "C2", "R6", peca="BTS7040-2EPA")
profet2("U3", "LUZ_FREIO", "BUZINA", "FREIO_IN", "BUZ_IN", "R3", "C3", "R7")
profet2("U4", "COOLER", "ACC", "FAN_IN", "ACC_IN", "R4", "C4", "R8", peca="BTS7040-2EPA")
# roda livre da buzina: a bobina (10–50 mH) despejava 0,2–0,9 J no grampo da U3 ao soltar o botão (limite E_AS 75 mJ);
# com o diodo a energia fica nele e na própria bobina. SS56 (60 V, 5 A): acima do grampo do TVS na BAT+
comp("D9", "Device:D_Schottky", "SS56", 0, 0, {"1": "BUZINA", "2": "GND"})
r("R10", "15k", "CHAVE", "BAIXO_IN")        # farol baixo: aceso com a chave...
r("R11", "15k", "SEL_ALTO", "ALTO_IN")      # alto: seletor do punho (o lampejador, se houver, liga o mesmo fio)
r("R26", "10k", "SEL_ALTO", "BAIXO_G")      # ...e apagado pelo Q1 quando o alto liga
r("R27", "10k", "BAIXO_G", "GND")
comp("Q1", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "BAIXO_G", "2": "GND", "3": "BAIXO_IN"})
r("R12", "15k", "SW_SETA_E", "SETA_E_IN")
r("R13", "15k", "SW_ALERTA", "SETA_E_IN")   # pisca-alerta: as duas entradas pelo mesmo pisca
r("R14", "15k", "SW_SETA_D", "SETA_D_IN")
r("R15", "15k", "SW_ALERTA", "SETA_D_IN")
r("R16", "15k", "FREIO_D", "FREIO_IN")      # manete; o pedal traseiro liga a lâmpada direto (ACC -> LUZ_FREIO)
r("R17", "15k", "SW_BUZINA", "BUZ_IN")
r("R18", "4.7k", "+5V", "FAN_IN")          # ventoinha: o comparador U7A puxa para zero com o motor frio. Do 5 V da lógica: sem lógica
                                           # (fim do pós-funcionamento, FAN_V caindo) a entrada cai e a ventoinha não liga sozinha
r("R19", "15k", "CHAVE", "ACC_IN")          # ACC: posição, lanterna, placa, painel, mostrador e o comum dos punhos
# limpeza dos contatos dos punhos (~4 mA) e entrada definida com o contato aberto
for ref, net in (("R20", "SEL_ALTO"), ("R21", "SW_SETA_E"), ("R22", "SW_SETA_D"), ("R23", "SW_BUZINA"), ("R24", "FREIO_D"),
                 ("R25", "SW_ALERTA")):
    r(ref, "3.3k", net, "GND", pacote="1206")   # 24 V por 60 s (partida auxiliada): 0,17 W (0603 só 0,1 W; robustez 2026-12-10)
# ---------------------------------------------------------------- 5 V da lógica (comparadores, pisca, portas)
# chave ou pisca-alerta (este funciona com a chave desligada, alimentado pelo AUX no punho)
# B5819W (40 V): o BAT54 (30 V) levava ~34 V reversos no load dump de 35 V (robustez, 2026-12-10)
comp("D2", "Device:D_Schottky", "B5819W", 0, 0, {"1": "VLOG", "2": "CHAVE"})
comp("D3", "Device:D_Schottky", "B5819W", 0, 0, {"1": "VLOG", "2": "SW_ALERTA"})
comp("D14", "Device:D_Schottky", "B5819W", 0, 0, {"1": "VLOG", "2": "FAN_V"})   # pós-funcionamento da ventoinha
r("R28", "330", "VLOG", "VLOG_F")           # divide a dissipação com o regulador (~10 mA) e segura picos com C5
comp("C5", "Device:C", "1µF 50V", 0, 0, {"1": "VLOG_F", "2": "GND"})
comp("D4", "Device:D_Zener", "MMSZ5254B", 0, 0, {"1": "VLOG_F", "2": "GND"})   # 27 V: o 78L05 aguenta 30 V; picos acima vão para R28
comp("U5", "Regulator_Linear:L78L05_SOT89", "78L05", 0, 0, {"3": "VLOG_F", "2": "GND", "1": "+5V"})
comp("C6", "Device:C", "1µF", 0, 0, {"1": "+5V", "2": "GND"})
comp("#FLG01", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "GND"})
comp("#FLG02", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "VLOG_F"})
# ---------------------------------------------------------------- pisca das quatro setas (NE555)
# parado (RESET em zero, saída baixa) sem seta pedida; pedir uma seta solta o RESET e a saída sobe na hora (primeira
# piscada imediata, ~0,53 s); depois ~0,33 s acesa e ~0,33 s apagada (~91 por minuto; norma: 90 ± 30). Ritmo fixo:
# lâmpada queimada não muda nada. Saída alta = acesas: Q2 inverte e Q3/Q4 apagam as entradas de U2 na fase apagada.
comp("U6", "Timer:NE555D", "NA555", 0, 0, {"1": "GND", "2": "PISCA_C", "3": "PISCA_OUT", "4": "PISCA_RST",
                                          "5": "PISCA_CV", "6": "PISCA_C", "7": "PISCA_DIS", "8": "+5V"})
r("R30", "10k", "+5V", "PISCA_DIS")
r("R31", "470k", "PISCA_DIS", "PISCA_C")
comp("C7", "Device:C", "1µF", 0, 0, {"1": "PISCA_C", "2": "GND"})
comp("C8", "Device:C", "10nF", 0, 0, {"1": "PISCA_CV", "2": "GND"})
comp("C9", "Device:C", "100nF", 0, 0, {"1": "+5V", "2": "GND"})
for ref, net in (("D5", "SW_SETA_E"), ("D6", "SW_SETA_D"), ("D7", "SW_ALERTA")):
    comp(ref, "Device:D", "1N4148W", 0, 0, {"1": "PISCA_EN", "2": net})   # 75 V (BAT54: 30 V, estourava no load dump)
r("R32", "22k", "PISCA_EN", "PISCA_RST")    # 12–14,4 V -> 3,8–4,5 V no RESET
r("R33", "10k", "PISCA_RST", "GND")
comp("D8", "Device:D_Schottky", "BAT54", 0, 0, {"1": "+5V", "2": "PISCA_RST"})   # grampo
comp("Q2", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "PISCA_OUT", "2": "GND", "3": "PISCA_N"})
r("R34", "10k", "+5V", "PISCA_N")
comp("Q3", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "PISCA_N", "2": "GND", "3": "SETA_E_IN"})
comp("Q4", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "PISCA_N", "2": "GND", "3": "SETA_D_IN"})
# ---------------------------------------------------------------- ventoinha, sensor solto e superaquecimento
# termômetro de baixa resistência (medido: ~127 Ω a 13 °C, ~2,2 Ω a 100 °C; B ≈ 5000), alimentado por FAN_V com 1,1 kΩ
# (~13 mA). Os limites saem de uma escada da mesma FAN_V: a medição é proporcional, a tensão da bateria não importa.
# 2026-12-10: liga a 98 °C, desliga a 93 °C, alerta a 108 °C (como os interruptores térmicos de moto; tampa
# pressurizada ferve ~120 °C). RV1 é a CALIBRAÇÃO do sensor: está no topo da escada, então mexe nos três limites juntos
# (±25 % da resistência do sensor: ponto de ligar de ~89 a ~106 °C, ~1,5 °C por volta das 11).
# 2026-12-10 (robustez): o sinal do sensor (~1 mV/°C perto de 100 °C) era da ordem do offset do LM393 (até ±5 mV): de
# placa para placa o ponto de ligar ia de 96 a 105 °C e o alerta podia acender antes da ventoinha. Agora U14 (TLV333,
# deriva zero, offset ~2 µV) amplifica 21× a tensão do sensor medida contra o próprio retorno (NTC_RET), e a corrente
# caiu à metade (4,7k || 4,7k): menos calor nos resistores, sinal 10× maior nos comparadores.
r("R40", "4.7k", "FAN_V", "NTC", pacote="1206")       # ~44 mW cada a 14,4 V, 0,26 W no load dump de 35 V (1206: 0,25 W)
r("R41", "4.7k", "FAN_V", "NTC", pacote="1206")
# retorno do sensor pelo PTC: com o fio do retorno encostado no 12 V o R42 de 0 Ω virava um curto de ~200 A à massa.
# A queda no PTC (< 1 Ω) não entra na medida: o amplificador mede contra o NTC_RET
comp("F5", "Device:Polyfuse", "0.5A 30V PTC", 0, 0, {"1": "NTC_RET", "2": "GND"})
r("R43", "10k", "NTC", "NTC_F")
comp("C10", "Device:C", "100nF", 0, 0, {"1": "NTC_F", "2": "GND"})
# NTC_A = 48 × (NTC_F − NTC_RET) + NTC_RET = 48 × (queda no sensor) + (queda no PTC)
# 2026-12-11: ganho de 21 para 48 (R106 20k -> 47k), escada R45/R52 510/1,2k -> 1,2k/2,7k, R44 56k -> 51k e histerese
# R46 1M -> 470k na mesma proporção. Com o LM2903 (offset até ±7 mV) a distância alerta − ventoinha ia de 7,6 a
# 10,7 °C em 200 placas; com o sinal 2,3× maior nos comparadores o offset pesa 2,3× menos em graus. Perto de 100 °C o
# NTC_A fica em ~0,7 V; abaixo de ~50 °C o TLV333 satura no 5 V (= frio, o que está certo)
comp("U14", "Amplifier_Operational:MCP6001-OT", "TLV333", 0, 0, {"1": "NTC_A", "2": "GND", "3": "NTC_F", "4": "NTC_G", "5": "+5V"})
r("R106", "47k", "NTC_A", "NTC_G")   # ganho 48 (era 21; 2026-12-11: alerta preciso)
r("R107", "1k", "NTC_G", "NTC_RET")
comp("C23", "Device:C", "100nF", 0, 0, {"1": "+5V", "2": "GND"})
# escada: FAN_V -R44- RV1 (reostato) - VTH_L -R45- VWARN -R52- GND. Meio do RV1: liga 98,5 °C, desliga 93 °C, alerta 108,6 °C
# (R45/R52 10× os de antes: o sinal amplificado é ~9,8× maior)
r("R44", "56k", "FAN_V", "TRIM_A")
comp("RV1", "Device:R_Potentiometer_Trim", "50k multivoltas (3224W SMD)", 0, 0, {"1": "TRIM_A", "2": "VTH_L", "3": "VTH_L"})
r("R45", "1.5k", "VTH_L", "VWARN")
r("R52", "2.7k", "VWARN", "GND")
# histerese só no limite da ventoinha: R97 isola VTH da escada (e casa com R43 a corrente de polarização do LM393);
# ligada, FAN_IN (~4,9 V, do 5 V por R18) por R46 sobe VTH ~49 mV: desliga ~4,5 °C abaixo. O alerta não se mexe.
r("R97", "10k", "VTH_L", "VTH")
r("R46", "470k", "FAN_IN", "VTH")
# partida: VTH sobe em ~10 ms (R97/C22) e NTC_F em ~1 ms (R43/C10): ao ligar a chave a placa começa lendo "frio" e a
# histerese não prende a ventoinha ligada entre 93 e 98 °C (achado pelos testes de comportamento, 2026-12-10)
comp("C22", "Device:C", "1µF", 0, 0, {"1": "VTH", "2": "GND"})
# U7A: quente (NTC_F < VTH) -> saída solta -> FAN_IN sobe por R18 -> ventoinha liga. U7B: sensor solto (NTC_DIV alto)
# solta SENS_AB -> Q24 encosta NTC_F no terra (~3 mV, abaixo dos limites de ~20–30 mV): a ventoinha liga e a luz de
# alerta acende (U8A). Antes a própria saída do U7B puxava NTC_F por R43, mas sobravam ≥ 80 mV (V_OL do LM393 e
# o divisor R43/saída) e a ventoinha não ligava (achado pelos testes de comportamento, 2026-12-10)
lm393("U7", ("FAN_IN", "NTC_A", "VTH"), ("SENS_AB", "VOPEN", "NTC_DIV"), "C11")
r("R104", "100k", "+5V", "SENS_AB")
comp("Q24", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "SENS_AB", "2": "GND", "3": "NTC_F"})
r("R47", "47k", "NTC", "NTC_DIV")
r("R48", "10k", "NTC_DIV", "GND")
r("R49", "20k", "+5V", "VOPEN")             # 1,67 V: sensor acima de ~1,2 kΩ (aberto; −20 °C dá ~1,24 kΩ e ainda passa)
r("R50", "10k", "VOPEN", "GND")
# ---------------------------------------------------------------- pós-funcionamento da ventoinha (depois da chave)
# FAN_V = CHAVE (D13) ou AUX por Q22 durante ~3–7,5 min depois de desligar a chave: o termômetro, a escada, a entrada da
# ventoinha e o 5 V da lógica (D14) continuam vivos; a ventoinha gira se passar de 98 °C (o calor parado sobe a
# temperatura logo depois de desligar) e para a 93 °C ou no fim do tempo. Luz de alerta, mostrador e reserva não acendem
# (são alimentados pelo ACC, que segue a chave). Temporizador: C21 carrega pela CHAVE (D15/R102, divisor ½: Vgs ≤ 15 V)
# e descarrega por R103 (τ ≈ 130–220 s com o C21 real); Q23 (BSS138, 50 V, limiar 0,8–1,5 V: o 2N7002, de 1,0 a 2,5 V,
# dava de 1,6 a 8 min) segura Q22 ligado até TMR cair abaixo do limiar.
# 2026-12-10 (robustez): sem o D16 (BAT54 do TMR ao 5 V): a 85 °C a fuga dele segurava TMR em ~5 V e FAN_V nunca
# morria (17 mA da bateria para sempre). TMR vai até CHAVE/2 (≤ 17,5 V no load dump; BSS138: VGS ±20 V). D13/D15 em
# 1N4148W (75 V, fuga de nA: o BAT54 tinha 30 V e µA a quente). Q23 de AO3400 (30 V) para BSS138: levava 34 V.
# Depois: Q22 desligado, consumo < 1 µA. R105 (0 Ω) é o jumper: tirar desliga o pós-funcionamento.
comp("D13", "Device:D", "1N4148W", 0, 0, {"1": "FAN_V", "2": "CHAVE"})
comp("Q22", "Transistor_FET:AO3401A", "AO3401A", 0, 0, {"1": "POS_G", "2": "AUX", "3": "POS_D"})
r("R105", "0Ω", "POS_D", "FAN_V")
r("R98", "27k", "AUX", "POS_G")             # Vgs = −0,21 × AUX: −10,6 V no pulso 2a de 50 V (AO3401A: ±12 V); −1,9 V a 9 V
r("R99", "100k", "POS_G", "TMR_D")
comp("Q23", "Transistor_FET:BSS138", "BSS138", 0, 0, {"1": "TMR", "2": "GND", "3": "TMR_D"})
comp("D15", "Device:D", "1N4148W", 0, 0, {"1": "TMR_C", "2": "CHAVE"})
r("R102", "10M", "TMR_C", "TMR")
r("R103", "10M", "TMR", "GND")
comp("C21", "Device:C", "22µF 25V", 0, 0, {"1": "TMR", "2": "GND"})
# realimentação positiva: quando Q22 começa a desligar, FAN_V cai e puxa TMR junto (~4 % do degrau), e o fim é
# um corte seco. Sem ele (BSS138, ganho menor que o AO3400) FAN_V descia em ~10 s e o 5 V passava pela faixa de
# 1,4–2,5 V em que a entrada da ventoinha fica indefinida (testes de comportamento, 2026-12-10)
comp("C26", "Device:C", "1µF 50V", 0, 0, {"1": "FAN_V", "2": "TMR_FB"})
r("R113", "1k", "TMR_FB", "TMR")             # limita o pico de carga do C26 ao ligar a chave e nos pulsos (era > 10 A no D13/R105)
# ---------------------------------------------------------------- luz de alerta: bateria fora da faixa ou motor quente
# U8B: bateria abaixo de ~12,9 V (não carrega; acende também com a chave ligada e o motor parado = teste da lâmpada)
# U9A: acima de ~15,9 V (regulador em curto). Média de ~8 s (R53/R54/C14): quedas da marcha lenta não acendem.
# Referência: TL431 (±1 %) — pelo 78L05 (±4 %) os limites iam de 12,25 a 13,4 V e de 15,1 a 16,6 V (robustez, 2026-12-10).
lm393("U8", ("FAULT_N", "VWARN", "NTC_A"), ("FAULT_N", "VREF_LO", "VB_F"), "C12")
lm393("U9", ("FAULT_N", "VB_F", "VREF_HI"), ("MOTOR_N", "MOTOR_F", "VMOT"), "C13")   # U9B: motor parado (farol)
r("R53", "1.2M", "CHAVE", "VB_F")          # VB_F = 0,155 × CHAVE: 16,1 V = 2,495 V
r("R54", "220k", "VB_F", "GND")
comp("C14", "Device:C", "47µF 10V", 0, 0, {"1": "VB_F", "2": "GND"})
r("R55", "2.2k", "+5V", "VREF_HI")         # ~1,1 mA no TL431
comp("U15", "Reference_Voltage:TL431DBZ", "TL431", 0, 0, {"1": "VREF_HI", "2": "VREF_HI", "3": "GND"})   # 2,495 V
r("R56", "11k", "VREF_HI", "VREF_LO")       # 13,05 V na conta; ~12,9 V com a corrente de entrada típica do LM393
r("R57", "47k", "VREF_LO", "GND")
r("R58", "10k", "+5V", "FAULT_N")           # comparadores puxam para zero em falha -> Q5 solta -> Q6 acende a luz
comp("Q5", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "FAULT_N", "2": "GND", "3": "ALERTA_G"})
r("R59", "100k", "+5V", "ALERTA_G")
comp("Q6", "Transistor_FET:AO3400A", "AO3400", 0, 0, {"1": "ALERTA_G", "2": "GND", "3": "ALERTA_Q"})
comp("F2", "Device:Polyfuse", "0.5A 30V PTC", 0, 0, {"1": "ALERTA_Q", "2": "IND_ALERTA"})   # fio do painel no 12 V
# ---------------------------------------------------------------- farol só com o motor girando (leitura do estator)
# Lei: farol baixo aceso dia e noite (CTB art. 40 § 1º); UN R53: sem luz diurna, o farol acende sozinho com o motor
# funcionando. Com a chave ligada e o motor parado ficam só posição, lanterna, placa e painel (ACC), que pela norma ligam
# juntos; o farol não puxa a bateria na partida. Uma fase do estator (J2.16) só tem tensão com o motor girando: no
# regulador shunt ela vai de −0,7 a ~15 V (até ~80 V com o regulador solto). R90/R91 limitam a corrente (< 1 mA),
# D10 corta o semiciclo negativo, D11 carrega C20 (detector de pico, descarga por R92 em ~0,2 s) e D12 grampeia no 5 V.
# U9B: MOTOR_F abaixo de VMOT (~1,6 V, histerese por R95) = motor parado -> MOTOR_N solto (R96) -> Q20/Q21 seguram em
# zero as entradas do farol baixo e do alto. O farol acende ~0,1–0,3 s depois do motor pegar e apaga se ele morrer.
# 2026-12-10 (robustez): na partida o estator dá 5–10 V de pico e o detector ligava com ~4 V (o farol acendia). D18
# (8,2 V) em série sobe o limiar para ~11–12 V de pico: com o motor funcionando a fase passa da bateria + 0,7 V
# (≥ 13 V), na partida a bateria cai para 8–10 V e a fase não passa dela.
r("R90", "47k", "ESTATOR_A", "MOTOR_M")
comp("D18", "Device:D_Zener", "BZT52C8V2", 0, 0, {"1": "MOTOR_M", "2": "MOTOR_Z"})
r("R91", "47k", "MOTOR_Z", "MOTOR_A")
comp("D10", "Device:D_Schottky", "BAT54", 0, 0, {"1": "MOTOR_A", "2": "GND"})
comp("D11", "Device:D_Schottky", "BAT54", 0, 0, {"1": "MOTOR_F", "2": "MOTOR_A"})
comp("D12", "Device:D_Schottky", "BAT54", 0, 0, {"1": "+5V", "2": "MOTOR_F"})
comp("C20", "Device:C", "1µF", 0, 0, {"1": "MOTOR_F", "2": "GND"})
r("R92", "220k", "MOTOR_F", "GND")
r("R93", "100k", "+5V", "VMOT")
r("R94", "47k", "VMOT", "GND")
r("R95", "1M", "MOTOR_N", "VMOT")
r("R96", "10k", "+5V", "MOTOR_N")
comp("Q20", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "MOTOR_N", "2": "GND", "3": "BAIXO_IN"})
comp("Q21", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "MOTOR_N", "2": "GND", "3": "ALTO_IN"})
# ---------------------------------------------------------------- mostrador de combustível (escada de 8 degraus)
# Sensor: 0 Ω cheio / 190 Ω vazio (montado invertido). Mostrador: 0 Ω vazio / 190 Ω cheio. Oito comparadores leem o
# sensor (alimentado da CHAVE por 2,2 kΩ) contra uma escada de limites da mesma CHAVE e montam a resistência que o
# mostrador lê: Q(j) liga T(j) à massa abaixo do nível j+1, então o mostrador vê a soma dos degraus atingidos.
# Degraus de 23,75 Ω (190 Ω / 8) não existem em basic 1206 (só 10, 20 e 22 Ω): 3 × 20 + 3 × 22 + 2 × (22 + 10) = 190 Ω,
# cheio = 100 %; nessa ordem cada degrau fica no máximo 4,5 Ω (2,4 % da escala) fora do ideal.
r("R60", "2.2k", "CHAVE", "COMB_SENS", pacote="2010")   # 24 V por 60 s: 0,26 W (2010: 0,5 W; o 0805 era de 0,125 W)
comp("F6", "Device:Polyfuse", "0.5A 30V PTC", 0, 0, {"1": "COMB_RET", "2": "GND"})   # retorno no 12 V não vira curto
# média de ~2 s (combustível balançando). 2026-12-10 (robustez): R62 era 220k com 10 µF e a corrente de entrada das 8
# entradas do LM393 (até 250 nA cada) desviava o mostrador (cheio lido como ~170 Ω); 22k erra 10× menos (≤ 1/3 de degrau)
r("R62", "22k", "COMB_SENS", "COMB_F")
comp("C15", "Device:C", "47µF 10V", 0, 0, {"1": "COMB_F", "2": "GND"})
comp("C27", "Device:C", "47µF 10V", 0, 0, {"1": "COMB_F", "2": "GND"})   # 22k × 94 µF ≈ 2 s
comp("D17", "Device:D", "1N4148W", 0, 0, {"1": "+5V", "2": "COMB_F"})   # sensor aberto: COMB_F ≤ 5,7 V (C15 de 10 V); fuga de nA (BAT54 a quente: µA × 47k = 1 degrau)
r("R63", "91k", "CHAVE", "TH1")
for k in range(1, 8):
    r(f"R{63 + k}", "1k", f"TH{k}", f"TH{k + 1}")
r("R71", "560", "TH8", "GND")
for i, u in enumerate(("U10", "U11", "U12", "U13")):
    a, b = 2 * i + 1, 2 * i + 2
    lm393(u, (f"ESC{a - 1}", f"TH{a}", "COMB_F"), (f"ESC{b - 1}", f"TH{b}", "COMB_F"), f"C{16 + i}")
DEGRAUS, DEGRAU_10_REFS = (20, 32, 22, 20, 22, 22, 32, 20), ["R100", "R101"]
DEGRAU_10 = list(DEGRAU_10_REFS)
# 2026-12-10 (robustez): com o fio do mostrador encostado no 12 V a escada ficava direto na ACC (sem a bobina): com 1–4
# degraus ligados, 0,6–10 W em resistores de 0,25 W, abaixo do disparo do F3. U16 compara MOST_Q com a ACC: no
# funcionamento normal a bobina (~70 Ω) deixa MOST_Q ≤ ~73 % da ACC; acima de ~92 % é curto, e U16 derruba ESC_V (a
# alimentação dos pull-ups dos portões): todos os Q da escada abrem e ela fica com os 190 Ω em série (≤ 0,15 W cada).
r("R108", "100k", "MOST_Q", "MS_DIV")
r("R109", "22k", "MS_DIV", "GND")
comp("C24", "Device:C", "100nF", 0, 0, {"1": "MS_DIV", "2": "GND"})
r("R110", "100k", "ACC", "MS_REF")
r("R111", "20k", "MS_REF", "GND")
comp("U16", "Comparator:LMV331", "LMV331", 0, 0, {"1": "MS_REF", "2": "GND", "3": "MS_DIV", "4": "ESC_V", "5": "+5V"})
comp("C25", "Device:C", "100nF", 0, 0, {"1": "+5V", "2": "GND"})
r("R112", "1k", "+5V", "ESC_V")
for j in range(8):
    r(f"R{72 + j}", "100k", "ESC_V", f"ESC{j}")
    topo = "MOST_Q" if j == 0 else f"T{j}"
    baixo = "GND" if j == 7 else f"T{j + 1}"
    if DEGRAUS[j] == 32:   # 22 + 10 em série
        r(f"R{80 + j}", "22", topo, f"TM{j}", pacote="1206")
        r(DEGRAU_10.pop(0), "10", f"TM{j}", baixo, pacote="1206")
    else:
        r(f"R{80 + j}", str(DEGRAUS[j]), topo, baixo, pacote="1206")
    comp(f"Q{10 + j}", "Transistor_FET:AO3400A", "AO3400", 0, 0, {"1": f"ESC{j}", "2": "GND", "3": topo})
comp("F3", "Device:Polyfuse", "0.5A 30V PTC", 0, 0, {"1": "MOST_Q", "2": "MOST_SIG"})   # fio do mostrador no 12 V
# luz de reserva (lâmpada do painel ligada à massa): abaixo de ~19 % (mesmo comparador do 2º degrau, ESC1)
comp("Q7", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "ESC1", "2": "GND", "3": "RES_D"})
r("R88", "10k", "RES_D", "RES_G")
r("R89", "10k", "ACC", "RES_G")
comp("Q8", "Transistor_FET:Si2319CDS", "SI2319CDS", 0, 0, {"1": "RES_G", "2": "ACC", "3": "RES_Q"})   # 40 V, VGS ±20 V (AO3401A: 30 V / ±12 V)
comp("F4", "Device:Polyfuse", "0.5A 30V PTC", 0, 0, {"1": "RES_Q", "2": "RESERVA"})
ENTRADAS, ENTRADAS_EQUIVALENTES = [], {}
GRUPOS_FOLHA = [
    ("Conectores", ["J1", "J2", "J3"]),
    ("Proteção e 5 V da lógica", ["D1", "F1", "D2", "D3", "R28", "C5", "D4", "U5", "C6", "#FLG01", "#FLG02"]),
    ("Chaves PROFET+2 (BTS7008-2EPA e BTS7040-2EPA)", ["U1", "U2", "U3", "U4", "D9", "R1", "R2", "R3", "R4", "C1", "C2", "C3", "C4", "R5", "R6", "R7", "R8"]),
    ("Entradas dos comandos (15 kΩ direto no IN) e limpeza dos contatos",
     ["R10", "R11", "R12", "R13", "R14", "R15", "R16", "R17", "R18", "R19", "R20", "R21", "R22", "R23", "R24", "R25", "R26", "R27", "Q1"]),
    ("Pisca das quatro setas (NE555) e pisca-alerta", ["U6", "R30", "R31", "C7", "C8", "C9", "D5", "D6", "D7", "R32", "R33", "D8", "Q2", "R34", "Q3", "Q4"]),
    ("Ventoinha (calibração RV1), sensor solto e superaquecimento", ["U7", "C11", "RV1", "R40", "R41", "F5", "R43", "C10", "U14", "R106", "R107", "C23", "R44", "R45", "R46", "R47", "R48", "R49", "R50", "R52", "R97", "C22", "R104", "Q24"]),
    ("Pós-funcionamento da ventoinha (depois da chave)", ["D13", "D14", "Q22", "R105", "R98", "R99", "Q23", "D15", "R102", "R103", "C21", "C26", "R113"]),
    ("Luz de alerta: bateria fora da faixa ou motor quente", ["U8", "U9", "C12", "C13", "R53", "R54", "C14", "R55", "U15", "R56", "R57", "R58", "Q5", "R59", "Q6", "F2"]),
    ("Farol só com o motor girando (fase do estator)", ["R90", "D18", "R91", "D10", "D11", "D12", "C20", "R92", "R93", "R94", "R95", "R96", "Q20", "Q21"]),
    ("Mostrador de combustível (escada de 8 degraus, invertida) e luz de reserva",
     ["U10", "U11", "U12", "U13", "C15", "C16", "C17", "C18", "C19", "R60", "F6", "R62", "C27", "D17", "R63"] + [f"R{64 + k}" for k in range(7)] + ["R71"]
     + [f"R{72 + j}" for j in range(8)] + [f"R{80 + j}" for j in range(8)] + DEGRAU_10_REFS + [f"Q{10 + j}" for j in range(8)] + ["F3", "R108", "R109", "C24", "R110", "R111", "U16", "C25", "R112", "Q7", "R88", "R89", "Q8", "F4"]),
]
PENDENCIAS_PCB = [
    "Conferir no datasheet do 78L05 escolhido a tensão máxima de entrada (30 V no ST L78L05; o zener D4 de 27 V com R28 segura os picos).",
    "Calibração do sensor (RV1, ~1,5 °C por volta): sensor numa panela d'água com termômetro de cozinha; na temperatura T, girar RV1 até "
    "a ventoinha ligar e depois voltar (98 − T)/1,5 voltas no sentido contrário (ver PLACA-SIMPLES.md). "
    "Depois, travar o parafuso do RV1 com uma gota de trava-rosca fraca ou esmalte (vibração; 3224W: até ~1 % sob 20 G).",
    "Pisca-alerta: o punho atual não tem; a entrada J2.13 fica pronta para um punho com alerta (alimentar o interruptor pelo AUX).",
    "Farol: J2.16 recebe uma fase do estator (fio de 0,5 mm² emendado no amarelo que vai ao regulador). Sem esse fio o farol não acende.",
]
NOTA_PCB = (
    "Caixa única (atrás, sem microcontrolador; branch placa-simples). Quatro chaves Infineon PROFET+2 de dois canais BTS7008-2EPA na BAT+: "
    "U1 farol baixo/alto, U2 setas E/D (cada uma alimenta a dianteira e a traseira do lado), U3 luz de freio/buzina, U4 ventoinha/ACC, "
    "com RGND 47 Ω, CVS 100 nF e DEN/DSEL a 10 kΩ conforme datasheet; IS sem uso. Cada IN recebe o fio de 12 V do comando por 15 kΩ "
    "(grampo interno de ~7 V): sem lógica no caminho. Sem chave geral: com a chave desligada todos os IN ficam em zero e os chips dormem. "
    "Farol: só com o motor girando (U9B lê uma fase do estator em J2.16; parado, Q20/Q21 seguram as entradas em zero); baixo pela chave (R10), "
    "alto pelo seletor do punho (R11), que também apaga o baixo (Q1). ACC (U4, pela chave, antes da partida): posição, "
    "lanterna, placa, painel, mostrador e o comum dos punhos. Freio: manete pelo U3; o pedal traseiro liga a lâmpada direto. "
    "Pisca: NE555 (U6), parado sem seta pedida; primeira piscada imediata, ~91 por minuto, ritmo fixo; Q3/Q4 apagam as entradas de U2 na fase apagada. "
    "Pisca-alerta (SW_ALERTA, J2.13): liga as duas setas pelo mesmo pisca e alimenta a lógica por D3 (funciona com a chave desligada se o "
    "interruptor for alimentado pelo AUX). Lógica em 5 V pelo 78L05 (U5), da CHAVE por D2/R28. "
    "Ventoinha: U7A compara o termômetro (13 mA de FAN_V por R40/R41) com a escada R44/RV1/R45/R52: liga a 98 °C, desliga a 93 °C "
    "(histerese R97/R46); RV1 calibra o sensor e move os três limites juntos. U7B liga a ventoinha com o sensor solto. Pós-funcionamento: "
    "FAN_V segue viva por Q22 ~3–7,5 min depois da chave (temporizador C21/R103, Q23); R105 0 Ω tirado desliga. Luz de alerta (Q6, IND_ALERTA): bateria abaixo de ~12,9 V ou acima de ~15,9 V (média de ~8 s) ou motor acima "
    "de ~108 °C (ou sensor solto). Mostrador de combustível: oito comparadores (U10–U13) contra a escada R63–R71 montam a resistência "
    "invertida (sensor 0 Ω cheio, mostrador 0 Ω vazio) em degraus de 20–32 Ω (R80–R87, R100/R101, Q10–Q17; cheio = 190 Ω, 100 % da escala); luz de reserva (Q7/Q8) abaixo de ~19 %. "
    "Óleo e neutro: direto do sensor, sem passar pela caixa. PTC 0,5 A em AUX (F1), alerta (F2), mostrador (F3) e reserva (F4). "
    "Conectores de ângulo reto com trava na borda: J1 potência (Mini-Fit Jr. 12 vias), J2 sinais (Micro-Fit 3.0 16 vias, fios até "
    "0,5 mm²) e J3 bateria (Mega-Fit 2 vias); famílias diferentes, um plugue não entra no lugar do outro.")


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
    raiz, f_ch, f_pcb = U("raiz"), U("folha-chicote"), U("folha-pcb")
    import gerar_pcb  # footprints (também gravados nos símbolos, para "Atualizar PCB a partir do esquema")
    gerar_pcb.preparar_biblioteca()
    for c in PCB:
        c["fp"] = ("Agrale:" + gerar_pcb.footprint_de(c)) if not c["ref"].startswith("#") else ""
    ch_comps, linhas, pend = chicote()
    redes_pcb = {r for c in PCB for r in c["pinos"].values() if r}
    redes_ch = {r for c in ch_comps for r in c["pinos"].values() if r}
    globais = (redes_pcb & redes_ch) | {"GND"}
    globais_fr = set()
    # folha do chicote com fios contínuos (ver chicote_desenho.py)
    import chicote_desenho as cd
    dados = json.load(open(os.path.join(AQUI, "..", "dados", "chicote.json"), encoding="utf-8"))
    Fch, ybar_fim, larg, alt = cd.desenhar(dados, globais | globais_fr)
    erros = cd.validar(Fch)
    assert not erros, f"curto no desenho do chicote: {erros[:5]}"
    por_col = -(-len(linhas) // 3)
    extras = [(12.7, ybar_fim + 15, "Fios (rede, cor do fio = base + listra, bitola, ligações)", 1.778, True)]
    for i in range(0, len(linhas), por_col):
        extras.append((12.7 + (larg / 3) * (i // por_col), ybar_fim + 22, "\n".join(linhas[i:i + por_col]), 1.27, False))
    try:  # fios que atravessam cada divisa da moto (mesma topologia da montagem)
        import gerar_montagem
        dados_ch = json.load(open(os.path.join(AQUI, "..", "dados", "chicote.json"), encoding="utf-8"))
        awg = {float(k): v for k, v in dados_ch.get("fio", {}).get("awg", {}).items()}
        for div, fs in gerar_montagem.passagens(dados_ch).items():
            pend.append(f"{div}: {len(fs)} fios (feixe ~{gerar_montagem.diametro_feixe(fs, awg):.0f} mm) — "
                        + ", ".join(sorted(f['rede'] for f in fs)))
    except ImportError:
        pass
    extras.append((12.7, 25.4, "\n".join(pend + ["PENDÊNCIAS do projeto: notas em vermelho dentro dos blocos. P1/P2/P3 encaixam nos conectores J1/J2/J3 da caixa (folha Caixa, PCB única, sem microcontrolador). "
                                               "Montagem: chicote-montagem/chicote.html (WireViz, mesmos dados)."]), 1.524, False))
    gravar("chicote.kicad_sch", cd.emitir(Fch, raiz, f_ch, larg, alt, extras))
    import pcb_desenho as pd
    grupos = GRUPOS_FOLHA
    inter = [c["ref"] for c in PCB if c["ref"] in ("J90", "J91")]
    if inter:                             # dois andares: a barra de interligação (gerar_pcb.interligar) entra na folha
        grupos = [(t, rs + inter) if t == "Conectores" else (t, rs) for t, rs in GRUPOS_FOLHA]
    Dp, blocos_folha, altura = pd.desenhar_blocos(PCB, globais, grupos, largura=815.0, colunas=3)
    erros = cd.validar(Dp.F)
    assert not erros, f"curto no desenho da PCB: {erros[:5]}"
    gravar("caixa-traseira.kicad_sch", pd.emitir(Dp, raiz, f_pcb, NOTA_PCB, titulo="Caixa — PCB", blocos=blocos_folha,
                                                 pendencias=PENDENCIAS_PCB, pend_xy=(25.4, altura + 10, 200), nota_y=altura + 40, papel="A1"))
    folhas = []
    for i, (fu, nome, arq) in enumerate([(f_ch, "Chicote", "chicote.kicad_sch"),
                                         (f_pcb, "Caixa traseira (PCB)", "caixa-traseira.kicad_sch")]):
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
           [["text", q("Abra cada folha: Chicote (visão completa do chicote) e Caixa (PCB única, atrás, sem microcontrolador).\n"
                       "As redes dos conectores da caixa (J1–J3) e o GND são globais: a verificação elétrica cobre as duas folhas.\n"
                       "Placa: agrale-baixo.kicad_pcb."),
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
    print(f"Chicote: {len(ch_comps)} conectores | caixa: {len(PCB)} componentes | redes globais: {len(globais)}")


if __name__ == "__main__":
    gerar()
