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
PCB = Tabela()        # caixa traseira
comp, profet = PCB.comp, PCB.profet

comp("J1", "Connector_Generic:Conn_01x12", "Mini-Fit Jr. 12 vias: sensores, luzes da rabeta e ignição", 40.64, 81.28, {
    "1": "NTC_RET", "2": "NTC", "3": "NEUTRO", "4": "OLEO", "5": "LUZ_FREIO", "6": "ACC",
    "7": "SETA_E", "8": "CHAVE", "9": "COMB_SENS", "10": "COMB_RET", "11": "SETA_D", "12": "COOLER"})   # setas: mesma rede das dianteiras
comp("J2", "Connector_Generic:Conn_01x06", "Mini-Fit Jr. 6 vias: caixa da frente, mostrador, buzina, estator e AUX", 0, 0,
     {"1": "FRENTE_12V", "2": "MOST_SIG", "3": "BUZINA", "4": "AUX", "5": "ESTATOR_SENS", "6": None})
# frente simples (sem rede): a traseira alimenta as setas dianteiras (SETA_E/D, saída), lê o comando das setas, o freio
# dianteiro e o botão da buzina e comanda as luzes do painel (reserva, óleo, neutro, alerta) direto pelo chicote
comp("J15", "Connector_Generic:Conn_01x10", "Mini-Fit Jr. 10 vias: setas e sinais da frente, luzes do painel", 0, 0,
     {"1": "SETA_E", "2": "SETA_D", "3": "FREIO_D", "4": "SW_BUZINA", "5": "RESERVA", "6": "IND_OLEO", "7": "IND_NEUTRO",
      "8": "IND_ALERTA", "9": "SW_SETA_E", "10": "SW_SETA_D"})
comp("J3", "Connector_Generic:Conn_01x02", "Bornes M4 (cabo da bateria: terminal olhal, arruela de pressão, porca autotravante)", 0, 0, {"1": "BAT+", "2": "GND"})
# sem porta-fusíveis na placa: chaves PROFET+2 no ACC e na alimentação da frente (limite de corrente e desligamento
# por temperatura protegem o fio); AUX por fusível rearmável. O fusível principal de 25 A, junto da bateria, continua
# (protege o cabo e cobre a falha em curto de um desses chips).
# Até 2026-12-06 eram Wire Guard BTG7007A-1EPW (proteção I²t do fio por resistor), mas a JLCPCB está sem estoque.
# ACC: BTS7008 (só lâmpadas, 0,9 A; nenhuma chave abaixo dela). Frente: BTS7004, com limite de corrente acima do da
# BTS7008 dos faróis na caixa da frente: um curto num farol fica só nele (seletividade, simulacao/ltspice curto_FAROL_BAIXO)
profet("U22", "BTS7008-1EPP", "IGN", "ACC", "U22_IN", "U22_DEN", None, "R82", "C66")
comp("R80", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U22_DEN"})
profet("U23", "BTS7004-1EPP", "IGN", "FRENTE_12V", "U23_IN", "U23_DEN", None, "R85", "C67")
comp("R83", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U23_DEN"})
comp("R86", "Device:R", "22k", 0, 0, {"1": "IGN", "2": "WG_IN"})        # IN alto com a ignição (~4 V com 14 V)
comp("R87", "Device:R", "10k", 0, 0, {"1": "WG_IN", "2": "GND"})        # e baixo (< 0,8 V) sem ela: rearma a proteção
comp("R89", "Device:R", "4.7k", 0, 0, {"1": "WG_IN", "2": "U22_IN"})
comp("R79", "Device:R", "4.7k", 0, 0, {"1": "WG_IN", "2": "U23_IN"})
comp("F7", "Device:Polyfuse", "0.5A 30V PTC", 0, 0, {"1": "BAT+", "2": "AUX"})   # AUX (presença, botão de ignição)
comp("D1", "Device:D", "1N4007", 218.44, 50.8, {"1": "+12F", "2": "IGN"})   # lógica no IGN: um curto no ACC não derruba o ESP32
comp("D3", "Device:D_TVS", "SMBJ18A", 218.44, 76.2, {"1": "+12F", "2": "GND"})
comp("C1", "Device:C_Polarized", "220µF 50V SMD automotivo", 248.92, 76.2, {"1": "+12F", "2": "GND"})
comp("C2", "Device:C_Polarized", "220µF 50V SMD automotivo", 0, 0, {"1": "+12F", "2": "GND"})   # 2 × 220 µF em paralelo (SMD 10 mm, menos massa por peça)
PCB.fonte5v()
# filtro de entrada do buck (segura picos da linha e o ruído de chaveamento do próprio buck) e reserva nos 5 V da placa ESP32
comp("FB1", "Device:FerriteBead", "Ferrite 2A", 0, 0, {"1": "+12F", "2": "BUCK_IN"})
comp("C88", "Device:C", "10µF 50V", 0, 0, {"1": "BUCK_IN", "2": "GND"})
comp("C87", "Device:C", "47µF 10V", 0, 0, {"1": "+5V", "2": "GND"})
# ---------------- chaves automotivas (PROFET+2)
# principal: o botão de ignição liga direto (divisor 10k/4,7k: entrada ≤ 5 V); desarma em curto e rearma desligando o botão
profet("U3", "BTS7004-1EPP", "BAT+", "IGN", "U3_IN", "U3_DEN", None, "R100", "C80")
comp("R105", "Device:R", "10k", 0, 0, {"1": "CHAVE", "2": "U3_IN"})
comp("R106", "Device:R", "4.7k", 0, 0, {"1": "U3_IN", "2": "GND"})
comp("R110", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U3_DEN"})
# setas: U4 alimenta as duas do lado esquerdo (traseira pelo J1 e dianteira pelo J15 -> caixa da frente), U7 as do
# direito; o comando do punho (SW_SETA_E/D, pelo J15) liga o IN pelo divisor 22k/10k e o pisca U25 (abaixo) apaga as
# duas entradas ao mesmo tempo pelo Q58/Q59. Pisca por hardware: funciona com o ESP32 desligado; as quatro piscam
# juntas. Com duas lâmpadas por chave, uma queimada derruba a corrente do IS pela metade (o firmware percebe e liga
# o pisca rápido, que o painel mostra, como pede a Res. CONTRAN 970/2022, Anexo XVII, 2.3.10).
# DEN ligado com o IN: só a seta acesa responde no IS, então as duas dividem o mesmo resistor de leitura.
# Alimentadas pelo IGN (U3), não pelo ACC: o pico de curto de uma BTS7008 (~90 A) passa do limite da Wire Guard do
# ACC (61–84 A) e a travaria, apagando luz de freio, lanterna e o ESP32 (simulacao/ltspice, cenário curto_SETA_TE).
profet("U4", "BTS7008-1EPP", "IGN", "SETA_E", "U4_IN", "U4_DEN", "SETA_IS", "R101", "C81")
comp("R107", "Device:R", "22k", 0, 0, {"1": "SW_SETA_E", "2": "U4_IN"})
comp("R108", "Device:R", "10k", 0, 0, {"1": "U4_IN", "2": "GND"})        # 12–14,4 V -> 3,8–4,5 V no IN
comp("R111", "Device:R", "1k", 0, 0, {"1": "U4_IN", "2": "U4_DEN"})
profet("U7", "BTS7008-1EPP", "IGN", "SETA_D", "U7_IN", "U7_DEN", "SETA_IS", "R104", "C84")
comp("R115", "Device:R", "22k", 0, 0, {"1": "SW_SETA_D", "2": "U7_IN"})
comp("R119", "Device:R", "10k", 0, 0, {"1": "U7_IN", "2": "GND"})
comp("R116", "Device:R", "1k", 0, 0, {"1": "U7_IN", "2": "U7_DEN"})
comp("R117", "Device:R", "10k", 0, 0, {"1": "SETA_IS", "2": "GND"})               # RSENSE
comp("R118", "Device:R", "4.7k", 0, 0, {"1": "SETA_IS", "2": "SETA_SENSE"})       # RIS_PROT
comp("D8", "Device:D_Schottky", "BAT54", 0, 0, {"1": "+3V3", "2": "SETA_SENSE"})  # grampo do ADC
# pisca das quatro setas: TLC555 (CMOS: corrente de RESET desprezível) astável no +5 V, parado (RESET em zero, saída
# baixa, capacitor descarregado) enquanto nenhuma seta é pedida. Pedir uma seta solta o RESET e a saída sobe na hora:
# a primeira piscada acende imediatamente (a norma pede < 1 s) e dura ~0,53 s; depois ~0,33 s acesa e ~0,33 s apagada,
# 90 por minuto (norma: 90 ± 30). Saída alta = setas acesas: Q57 inverte e Q58/Q59 apagam as entradas de U4/U7.
comp("U25", "Timer:TLC555xD", "TLC555", 0, 0, {"1": "GND", "2": "PISCA_C", "3": "PISCA_OUT", "4": "PISCA_RST",
                                             "5": "PISCA_CV", "6": "PISCA_C", "7": "PISCA_DIS", "8": "+5V"})
comp("R164", "Device:R", "10k", 0, 0, {"1": "+5V", "2": "PISCA_DIS"})
comp("R165", "Device:R", "470k", 0, 0, {"1": "PISCA_DIS", "2": "PISCA_C"})
comp("C95", "Device:C", "470nF", 0, 0, {"1": "PISCA_C", "2": "GND"})
# pisca rápido (lâmpada queimada): o ESP32 põe PISCA_NORMAL em zero, Q60 solta C96 e o ritmo dobra (~180 por minuto;
# a norma permite outra frequência com uma lanterna em falha). Sem ESP32, o pull-up mantém o ritmo normal.
comp("C96", "Device:C", "470nF", 0, 0, {"1": "PISCA_C", "2": "PISCA_CX"})
comp("Q60", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "PISCA_NORMAL", "2": "GND", "3": "PISCA_CX"})
comp("R166", "Device:R", "100k", 0, 0, {"1": "+3V3", "2": "PISCA_NORMAL"})
comp("C97", "Device:C", "10nF", 0, 0, {"1": "PISCA_CV", "2": "GND"})
comp("C98", "Device:C", "100nF", 0, 0, {"1": "+5V", "2": "GND"})
# RESET solto com qualquer seta pedida (12 V do punho: 22k/10k -> 3,5–4,3 V) ou com o pisca-alerta do ESP32
comp("D4", "Device:D_Schottky", "BAT54", 0, 0, {"1": "PISCA_EN", "2": "SW_SETA_E"})
comp("D5", "Device:D_Schottky", "BAT54", 0, 0, {"1": "PISCA_EN", "2": "SW_SETA_D"})
comp("R167", "Device:R", "22k", 0, 0, {"1": "PISCA_EN", "2": "PISCA_RST"})
comp("R168", "Device:R", "10k", 0, 0, {"1": "PISCA_RST", "2": "GND"})
comp("D13", "Device:D_Schottky", "BAT54", 0, 0, {"1": "+5V", "2": "PISCA_RST"})     # grampo (transiente na linha do punho)
# pisca-alerta: o ESP32 liga as duas entradas (e solta o RESET) pelo mesmo pisca, então tudo continua sincronizado
comp("R169", "Device:R", "470", 0, 0, {"1": "PISCA_ALERTA", "2": "ALERTA_F"})
comp("D6", "Device:D_Schottky", "BAT54", 0, 0, {"1": "PISCA_RST", "2": "PISCA_ALERTA"})   # direto do GPIO: ALERTA_F fica
# preso em ~0,3 V pelas entradas apagadas (Q58/Q59) enquanto o pisca está parado, e não soltaria o RESET
comp("D7", "Device:D_Schottky", "BAT54", 0, 0, {"1": "U4_IN", "2": "ALERTA_F"})
comp("D11", "Device:D_Schottky", "BAT54", 0, 0, {"1": "U7_IN", "2": "ALERTA_F"})
# saída alta = acesas: Q57 inverte; Q58/Q59 puxam IN de U4/U7 para zero na fase apagada (e com o pisca parado)
comp("Q57", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "PISCA_OUT", "2": "GND", "3": "PISCA_N"})
comp("R170", "Device:R", "10k", 0, 0, {"1": "+5V", "2": "PISCA_N"})
comp("Q58", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "PISCA_N", "2": "GND", "3": "U4_IN"})
comp("Q59", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "PISCA_N", "2": "GND", "3": "U7_IN"})
# luz de freio pelo manete (entrada Q54, pelo J15); o pedal traseiro liga a lâmpada direto, sem eletrônica
profet("U5", "BTS7008-1EPP", "IGN", "LUZ_FREIO", "U5_IN", "U5_DEN", None, "R102", "C82")
comp("R109", "Device:R", "4.7k", 0, 0, {"1": "FREIO_CTL", "2": "U5_IN"})
comp("R112", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U5_DEN"})
# ventoinha (PWM do ESP32)
profet("U6", "BTS7008-1EPP", "BAT+", "COOLER", "U6_IN", "U6_DEN", None, "R103", "C83")   # ventoinha: PWM (era Wire Guard)
comp("R113", "Device:R", "4.7k", 0, 0, {"1": "FAN_CTL", "2": "U6_IN"})
comp("R114", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U6_DEN"})
# reserva da ventoinha sem ESP32: comparador lê o mesmo NTC e liga U6 acima de ~99 °C (limite fixo; 2 tempos trabalha a 60–75 °C)
comp("U8", "Comparator:LMV331", "LMV331", 0, 0, {"1": "TERMO_REF", "3": "ADC_NTC", "5": "+5V", "2": "GND", "4": "TERMO_OUT"})
comp("R120", "Device:R", "100k", 0, 0, {"1": "+3V3", "2": "TERMO_REF"})     # 0,55 V na saída do amplificador ≈ 99 °C
comp("R121", "Device:R", "20k", 0, 0, {"1": "TERMO_REF", "2": "GND"})
comp("R122", "Device:R", "1M", 0, 0, {"1": "TERMO_OUT", "2": "TERMO_REF"})      # histerese
comp("R123", "Device:R", "1k", 0, 0, {"1": "+5V", "2": "TERMO_OUT"})            # pull-up da saída (vence o FAN_CTL em zero)
comp("D10", "Device:D_Schottky", "BAT54", 0, 0, {"1": "U6_IN", "2": "TERMO_OUT"})
comp("C85", "Device:C", "100nF", 0, 0, {"1": "+5V", "2": "GND"})
# U8 tem pinos de alimentação: marca +5V (buck U1) e GND (J3) como fontes para o ERC
comp("#FLG01", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "+5V"})
comp("#FLG02", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "GND"})
comp("#FLG03", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "BUCK_IN"})   # entrada da fonte (vem pela ferrite)
comp("D9", "Device:D_TVS", "SMBJ33A", 0, 0, {"1": "BAT+", "2": "GND"})            # DZ2 (datasheet): transientes da bateria
# termômetro de baixa resistência (medido: ~127 Ω a 13 °C, ~2,2 Ω a 100 °C; B ≈ 5000): R1 alimenta o sensor com ~15 mA
# e U9 amplifica 16× a tensão entre o sinal e o retorno próprio do sensor (60–110 °C -> 2,5–0,4 V no ADC)
comp("R1", "Device:R", "220", 203.2, 152.4, {"1": "+3V3", "2": "NTC"})
comp("U9", "Amplifier_Operational:MCP6001-OT", "MCP6001", 0, 0, {"1": "NTC_AMP", "2": "GND", "3": "NTC_IN", "4": "NTC_FB", "5": "+3V3"})
# fio do sensor encostado no 12 V: 10k limita a corrente no diodo de entrada do U9 a < 1 mA (a entrada não puxa
# corrente: a leitura não muda) (PROTECOES.md, cenário 4)
comp("R127", "Device:R", "10k", 0, 0, {"1": "NTC", "2": "NTC_IN"})
comp("R124", "Device:R", "15k", 0, 0, {"1": "NTC_AMP", "2": "NTC_FB"})     # ganho = 1 + 15k/1k = 16
comp("R125", "Device:R", "1k", 0, 0, {"1": "NTC_FB", "2": "NTC_RET"})
comp("C86", "Device:C", "100nF", 0, 0, {"1": "+3V3", "2": "GND"})
comp("R126", "Device:R", "10k", 0, 0, {"1": "NTC", "2": "NTC_RAW"})       # leitura direta: separa sensor aberto de motor frio
comp("R2", "Device:R", "1k", 223.52, 152.4, {"1": "NTC_AMP", "2": "ADC_NTC"})
comp("C3", "Device:C", "100nF", 243.84, 152.4, {"1": "ADC_NTC", "2": "NTC_RET"})
# sinal do estator (fase A, por um ramal com resistor de proteção de 10 kΩ na emenda): pulsos com o motor girando, mesmo
# sem carga. Divisor 100k/100k, zener de 12 V na porta (a fase vai a −0,7 V e a dezenas de volts) e 2N7002 -> GPIO8.
# Motor girando = há pulsos; a frequência é proporcional à rotação (conta-giros). Substitui o trimpot de ajuste
# (a temperatura da ventoinha passa a ser parâmetro do firmware).
comp("R200", "Device:R", "100k", 0, 0, {"1": "ESTATOR_SENS", "2": "EST_G"})
comp("R201", "Device:R", "100k", 0, 0, {"1": "EST_G", "2": "GND"})
comp("D12", "Device:D_Zener", "BZT52C12 (12 V)", 0, 0, {"1": "EST_G", "2": "GND"})
comp("C200", "Device:C", "1nF", 0, 0, {"1": "EST_G", "2": "GND"})
comp("Q56", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "EST_G", "2": "GND", "3": "ENT_ESTATOR"})
comp("R202", "Device:R", "10k", 0, 0, {"1": "+3V3", "2": "ENT_ESTATOR"})
comp("R20", "Device:R", "470", 203.2, 213.36, {"1": "+3V3", "2": "COMB_N"})
comp("R22", "Device:R", "33", 223.52, 213.36, {"1": "COMB_N", "2": "COMB_SENS"})
comp("R21", "Device:R", "10k", 243.84, 213.36, {"1": "COMB_N", "2": "ADC_COMB"})
comp("C20", "Device:C", "1µF", 264.16, 213.36, {"1": "ADC_COMB", "2": "COMB_RET"})
# retornos dos sensores: cada um encontra o GND num ponto só, junto do ESP32
comp("R70", "Device:R", "0Ω", 0, 0, {"1": "NTC_RET", "2": "GND"})
comp("R73", "Device:R", "0Ω", 0, 0, {"1": "COMB_RET", "2": "GND"})
# tensão da bateria (pelo ACC: não consome nada com a chave desligada)
comp("R71", "Device:R", "100k", 0, 0, {"1": "ACC", "2": "ADC_VBAT"})
comp("R72", "Device:R", "18k", 0, 0, {"1": "ADC_VBAT", "2": "GND"})   # 14,5 V -> 2,2 V: linear até ~16 V
comp("C71", "Device:C", "100nF", 0, 0, {"1": "ADC_VBAT", "2": "GND"})
# temperatura da caixa (só monitoramento): NTC 10k junto da chave principal; ~2,2 V a 25 °C, ~0,7 V a 80 °C (ADC2, sem Wi-Fi)
comp("R130", "Device:Thermistor_NTC", "NTC 10k B3950", 0, 0, {"1": "TEMP_CAIXA", "2": "GND"})
comp("R131", "Device:R", "4.7k", 0, 0, {"1": "+3V3", "2": "TEMP_CAIXA"})
comp("C92", "Device:C", "100nF", 0, 0, {"1": "TEMP_CAIXA", "2": "GND"})
# sensores de neutro e de óleo (fecham para a massa): agora são entradas do ESP32; as luzes do painel ficam na caixa da frente
PCB.entrada(("R140", "R141", "R142", "R143", "Q50"), "NEUTRO", "ENT_NEUTRO", "ACC", True)
PCB.entrada(("R144", "R145", "R146", "R147", "Q51"), "OLEO", "ENT_OLEO", "ACC", True)
# da frente (o contato liga 12 V na entrada): comando das setas, freio dianteiro, buzina
PCB.entrada(("R148", "R149", "R150", "R151", "Q52"), "SW_SETA_E", "ENT_SETA_E", "ACC", False)
PCB.entrada(("R152", "R153", "R154", "R155", "Q53"), "SW_SETA_D", "ENT_SETA_D", "ACC", False)
PCB.entrada(("R156", "R157", "R158", "R159", "Q54"), "FREIO_D", "ENT_FREIO_D", "ACC", False)
PCB.entrada(("R160", "R161", "R162", "R163", "Q55"), "SW_BUZINA", "ENT_BUZINA", "ACC", False)
ENTRADAS, ENTRADAS_EQUIVALENTES = PCB.agrupar_entradas((140, 144, 148, 152, 156, 160))
# buzina (no quadro, junto do mostrador): o botão do punho chega pelo J15 (Q55); chave automotiva no ACC
profet("U14", "BTS7008-1EPP", "IGN", "BUZINA", "U14_IN", "U14_DEN", None, "R190", "C190")
comp("R191", "Device:R", "4.7k", 0, 0, {"1": "BUZ_CTL", "2": "U14_IN"})
comp("R192", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U14_DEN"})
# mostrador de combustível (na aba do tanque): sensor virtual 0–190 Ω, escada de 8 degraus; dois 74HC595 em cadeia (3 pinos):
# U12 comanda a escada, U13 a buzina (saídas livres para o futuro)
for u, ser, qh2 in (("U12", "SR_DADOS", "SR_CADEIA"), ("U13", "SR_CADEIA", None)):
    comp(u, "74xx:74HC595", "74HC595", 0, 0, {"16": "+3V3", "8": "GND", "14": ser, "11": "SR_CLK", "12": "SR_LATCH",
                                             "13": "GND", "10": "+3V3", "9": qh2,
                                             **({"15": "ESC0", "1": "ESC1", "2": "ESC2", "3": "ESC3", "4": "ESC4", "5": "ESC5",
                                                 "6": "ESC6", "7": "ESC7"} if u == "U12" else
                                                {"15": "BUZ_CTL", "1": "OLEO_G", "2": "NEUTRO_G", "3": "ALERTA_G", "4": "RES_CTL",
                                                 "5": None, "6": None, "7": None})})
comp("C93", "Device:C", "100nF", 0, 0, {"1": "+3V3", "2": "GND"})
comp("C94", "Device:C", "100nF", 0, 0, {"1": "+3V3", "2": "GND"})
comp("R193", "Device:R", "100k", 0, 0, {"1": "BUZ_CTL", "2": "GND"})
for k in range(8):
    topo = "MOST_Q" if k == 0 else f"T{k}"
    base = "GND" if k == 7 else f"T{k + 1}"
    comp(f"R{30 + k}", "Device:R", "23.7 1% 0.5W", 0, 0, {"1": topo, "2": base})
    comp(f"Q{20 + k}", "Transistor_FET:AO3400A", "AO3400", 0, 0, {"1": f"ESC{k}", "2": "GND", "3": topo})
# fio do mostrador encostado no 12 V: o PTC desarma antes de queimar a escada (0,25–1,5 Ω: < 7 % de um degrau)
comp("F30", "Device:Polyfuse", "0.35A 48V PTC 1206", 0, 0, {"1": "MOST_Q", "2": "MOST_SIG"})
# luzes do painel (U13): reserva pelo lado positivo (Q41/Q42, lâmpada ligada à massa); óleo, neutro e alerta pelo
# lado negativo (o + vem do ACC_F da frente)
comp("R41", "Device:R", "1k", 0, 0, {"1": "RES_CTL", "2": "RES_G"})
comp("R45", "Device:R", "100k", 0, 0, {"1": "RES_G", "2": "GND"})
comp("Q41", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "RES_G", "2": "GND", "3": "RES_B"})
comp("R44", "Device:R", "2k2", 0, 0, {"1": "RES_B", "2": "Q42_B"})
comp("R42", "Device:R", "10k", 0, 0, {"1": "Q42_B", "2": "+12F"})
comp("Q42", "Transistor_FET:DMP3099L", "DMP3099L", 0, 0, {"1": "Q42_B", "2": "+12F", "3": "RESERVA_Q"})
comp("Q31", "Transistor_FET:AO3400A", "AO3400", 0, 0, {"1": "OLEO_G", "2": "GND", "3": "IND_OLEO_Q"})
comp("Q32", "Transistor_FET:AO3400A", "AO3400", 0, 0, {"1": "NEUTRO_G", "2": "GND", "3": "IND_NEUTRO_Q"})
comp("Q33", "Transistor_FET:AO3400A", "AO3400", 0, 0, {"1": "ALERTA_G", "2": "GND", "3": "IND_ALERTA_Q"})
# PTC em cada luz: fio do painel encostado no 12 V (ou, na reserva, na massa) desarma o PTC em vez de queimar o
# transistor ou derrubar o +12F da lógica (PROTECOES.md, cenário 2)
for f_, net in (("F31", "IND_OLEO"), ("F32", "IND_NEUTRO"), ("F33", "IND_ALERTA"), ("F34", "RESERVA")):
    comp(f_, "Device:Polyfuse", "0.35A 48V PTC 1206", 0, 0, {"1": f"{net}_Q", "2": net})
comp("R48", "Device:R", "100k", 0, 0, {"1": "OLEO_G", "2": "GND"})
comp("R49", "Device:R", "100k", 0, 0, {"1": "NEUTRO_G", "2": "GND"})
comp("R50", "Device:R", "100k", 0, 0, {"1": "ALERTA_G", "2": "GND"})
# ESP32-S3: leituras analógicas no ADC1 (GPIO1–10); GPIO3/45/46 (configuração da partida) e 19/20 (USB) livres;
# GPIO11/12: pisca-alerta e pisca rápido (o ritmo das setas é do TLC555, por hardware)
_ESP = {"GPIO1": "ADC_NTC", "GPIO2": "ADC_COMB", "GPIO4": "NTC_RAW", "GPIO5": "ADC_VBAT", "GPIO6": "SETA_SENSE",
        "GPIO7": "TEMP_CAIXA", "GPIO8": "ENT_ESTATOR", "GPIO9": "ENT_NEUTRO", "GPIO10": "ENT_OLEO", "GPIO11": "PISCA_ALERTA",
        "GPIO12": "PISCA_NORMAL", "GPIO13": "FREIO_CTL", "GPIO14": "FAN_CTL", "GPIO15": "ENT_SETA_E", "GPIO16": "ENT_SETA_D",
        "GPIO17": "SR_DADOS", "GPIO18": "SR_CLK", "GPIO21": "SR_LATCH", "GPIO39": "ENT_FREIO_D", "GPIO40": "ENT_BUZINA"}
PCB.esp32(_ESP)
NOTA_PCB = ("Caixa traseira (com a caixa da frente simples, sem rede). ESP32 alimentado pela ignição (IGN, por D1) para não descarregar a bateria com a moto desligada. "
            "Chaves automotivas Infineon PROFET+2: U3 BTS7004-1EPP principal; U4/U7 setas traseiras, U5 luz de freio, U6 ventoinha (BTS7008-1EPP), "
            "com RGND 47 Ω e CVS 100 nF conforme datasheet. Cada chave desarma sozinha em curto e rearma quando a entrada vai a zero. "
            "U3: o botão de ignição liga direto, alimentado do BAT+ (protegido pelo fusível principal de 25 A junto da bateria); rearmar = desligar e ligar o botão. "
            "Fusíveis F2 (ACC 10 A), F3 (caixa da frente 15 A), F6 (ventoinha 10 A) e F7 (AUX 5 A: sensor de presença e botão de ignição, pelo J2): mini (ATM) em porta-fusíveis Keystone 3568 na borda da placa, sob uma tampa vedada separada da eletrônica. "
            "Sinais da frente pelo J15: comando das setas, freio dianteiro e botão da buzina como entradas (Q52–Q55); luzes do painel por U13: reserva (Q41/Q42), óleo (Q31), neutro (Q32) e alerta (Q33). Alimentação da frente pelo J2 (F3), que leva também o mostrador e a buzina (no quadro, na aba do tanque) e o sinal do estator. "
            "Carga da bateria: pulsos da fase do estator (Q56, GPIO8: motor girando e rotação) + tensão da bateria (GPIO5): sem carga, sobrecarga e motor girando "
            "acendem a luz de alerta do painel (Q33). A temperatura de ligar a ventoinha é parâmetro do firmware (sem trimpot). "
            "Mostrador: escada de 8 degraus (sensor virtual 0–190 Ω) por dois 74HC595 em cadeia (U12 escada, U13 buzina); buzina por U14, com o botão do punho chegando pelo J15. "
            "Setas: U4 alimenta as duas da esquerda e U7 as da direita (as dianteiras pelo J15 e a caixa da frente); o comando do punho chega pelo J15 e o pisca U25 (TLC555, 90 por minuto, primeira piscada imediata) apaga as entradas pelo Q58/Q59, sem firmware. O ESP32 liga o pisca-alerta (GPIO11) e o pisca rápido de lâmpada queimada (GPIO12, Q60); DEN ligado ao IN, então o IS das duas divide R117. "
            "Setas, freio e buzina (U4/U7/U5/U14) e a lógica (D1) saem do IGN, não do ACC: um curto numa delas não trava a Wire Guard do ACC. "
            "Luz de freio: o pedal traseiro liga a lâmpada direto; o manete dianteiro chega pelo J15 e acende pelo U5. "
            "Sensores de neutro e óleo: entradas do ESP32 (Q50 duplo), que acendem as luzes do painel (Q31/Q32). "
            "Ventoinha: U6 por PWM (FAN_CTL). Reserva sem ESP32: U8 (LMV331) compara a saída do amplificador do NTC (ADC_NTC) com R120/R121 e força U6 ligado acima de ~99 °C (desliga ~96 °C). Firmware liga a ventoinha se o NTC sair da faixa (NTC_RAW perto de 3,3 V = sensor aberto). "
            "NTC_RET e COMB_RET: retorno próprio de cada sensor, ligado ao GND só em R70/R73. "
            "Conectores: Molex Mini-Fit Jr. de ângulo reto com trava na borda da placa (J1 12 vias, J2 6 vias, J15 10 vias com os sinais da frente); o chicote entra na caixa por prensa-cabo com inserto de vários furos. J3 (cabo da bateria, 2,5 mm²): terminais olhal M4 parafusados na placa (arruela de pressão e porca autotravante), cabo ancorado no prensa-cabo da caixa. ESP32: módulo ESP32-S3-WROOM-1U (antena externa: cabinho U.FL até um conector SMA na parede da caixa de alumínio) na borda de cima; 3,3 V por U20 (AP2112K); gravação pelo J20 (4 pinos: 5 V, D−, D+, GND) com cabo adaptador USB-A, que também alimenta, sem botão. "
            "Temperatura da caixa: R130 (NTC) junto de U3, lida pelo GPIO7; aviso pela luz de alerta.")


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
    import gerar_frente as gf
    redes_pcb = {r for c in PCB for r in c["pinos"].values() if r}
    redes_fr = {r for c in gf.FRENTE for r in c["pinos"].values() if r}
    redes_ch = {r for c in ch_comps for r in c["pinos"].values() if r}
    globais = (redes_pcb & redes_ch) | {"GND"}
    globais_fr = (redes_fr & redes_ch) | {"GND"}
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
    extras.append((12.7, 25.4, "\n".join(pend + ["PENDÊNCIAS do projeto: notas em vermelho dentro dos blocos. P1/P2/P3 encaixam nos conectores J1/J2/J3 da caixa traseira (folha Caixa traseira); "
                                               "P4/P5 nos conectores J4/J5 da caixa da frente (folha Caixa da frente). A caixa da frente é simples (sem microcontrolador): sinais por fios no tronco. "
                                               "Montagem: chicote-montagem/chicote.html (WireViz, mesmos dados)."]), 1.524, False))
    gravar("chicote.kicad_sch", cd.emitir(Fch, raiz, f_ch, larg, alt, extras))
    import pcb_desenho as pd
    Dp = pd.desenhar(PCB, globais)
    erros = cd.validar(Dp.F)
    assert not erros, f"curto no desenho da PCB: {erros[:5]}"
    gravar("caixa-traseira.kicad_sch", pd.emitir(Dp, raiz, f_pcb, NOTA_PCB))
    n_fr = gf.gerar_folha(globais_fr)
    folhas = []
    for i, (fu, nome, arq) in enumerate([(f_ch, "Chicote", "chicote.kicad_sch"),
                                         (f_pcb, "Caixa traseira (PCB)", "caixa-traseira.kicad_sch"),
                                         (gf.F_PCB, gf.FOLHA, gf.ARQ)]):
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
           [["text", q("Abra cada folha: Chicote (visão completa do chicote), Caixa traseira (PCB) e Caixa da frente (PCB).\n"
                       "As redes dos conectores das caixas (J1–J5) e o GND são globais: a verificação elétrica cobre as três folhas.\n"
                       "Placas: agrale.kicad_pcb (caixa traseira) e frente/frente.kicad_pcb (caixa da frente, peças na série 200).\n"
                       "A caixa da frente é simples (sem microcontrolador): sinais por fios no tronco."),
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
    print(f"Chicote: {len(ch_comps)} conectores | caixa traseira: {len(PCB)} componentes | caixa da frente: {n_fr} componentes | "
          f"redes globais: {len(globais | globais_fr)}")


if __name__ == "__main__":
    gerar()
