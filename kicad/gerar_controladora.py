"""Controladora genérica (ver CONTROLADORA.md): a mesma placa nas duas caixas, em dois andares; o que cada fio faz é
configuração do firmware. Projeto KiCad à parte, em kicad/controladora/ (o projeto da moto não muda).

  ./ferramentas.sh python3 kicad/gerar_controladora.py

Etapas: tabela de componentes -> esquema (cada bloco numa área, nome da rede em todos os pinos) -> ERC -> conferência da
netlist -> placas (dois andares, 4 camadas) com trilhas -> DRC -> arquivos de fabricação.
"""
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import gerar_kicad as g  # noqa: E402
import pcb_desenho as pd  # noqa: E402
import chicote_desenho as cd  # noqa: E402

PROJETO = "controladora"
PASTA = os.path.join(AQUI, "controladora")
ARQ = "controladora-folha.kicad_sch"
FOLHA = "Controladora"
RAIZ, F_PCB = g.U("ctrl-raiz"), g.U("ctrl-folha")
N_POT, N_SIN = 8, 10


# ------------------------------------------------------------------ símbolos do projeto
def simbolo(nome, ref, largura, esquerda, direita):
    """Retângulo com pinos passivos numerados como no encapsulamento: esquerda/direita = [(número, nome)]."""
    n = max(len(esquerda), len(direita))
    topo = round((n + 1) * 2.54 / 2 / 2.54) * 2.54
    w = largura / 2
    pinos = []
    for lado, lista in ((-1, esquerda), (1, direita)):
        for i, (num, pn) in enumerate(lista):
            pinos.append(["pin", "passive", "line", ["at", g.f2(lado * (w + 5.08)), g.f2(topo - 2.54 * (i + 1)), "0" if lado < 0 else "180"],
                          ["length", "5.08"], ["name", g.q(pn), g.FONTE], ["number", g.q(num), g.FONTE]])
    return ["symbol", g.q("Agrale:" + nome), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            ["property", '"Reference"', g.q(ref), ["at", "0", g.f2(topo + 1.27), "0"], g.FONTE],
            ["property", '"Value"', g.q(nome), ["at", "0", g.f2(-topo - 1.27), "0"], g.FONTE],
            ["property", '"Footprint"', '""', ["at", "0", "0", "0"], g.FONTE + ["hide"]],
            ["property", '"Datasheet"', '""', ["at", "0", "0", "0"], g.FONTE + ["hide"]],
            ["symbol", g.q(f"{nome}_0_1"), ["rectangle", ["start", g.f2(-w), g.f2(topo)], ["end", g.f2(w), g.f2(-topo)],
                                           ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]],
            ["symbol", g.q(f"{nome}_1_1")] + pinos]


# BTS7008-2EPA (folha de dados rev. 1.20): 1 GND, 2 IN0, 3 DEN, 4 IS, 5 DSEL, 6 IN1, 7/11 n.c., 12-14 OUT0, 8-10 OUT1,
# pad exposto = VS. Os pinos de cada saída são desenhados todos (o KiCad exige) e ligados à mesma rede. O 11 (sem ligação
# interna) fica de fora: no footprint ele ficaria a 0,2 mm das saídas, menos que a folga das trilhas de potência.
g.CUSTOM["BTS7008-2EPA"] = simbolo("BTS7008-2EPA", "U", 15.24,
                                   [("2", "IN0"), ("6", "IN1"), ("3", "DEN"), ("5", "DSEL"), ("4", "IS"), ("1", "GND"), ("7", "NC")],
                                   [("15", "VS"), ("12", "OUT0"), ("13", "OUT0"), ("14", "OUT0"), ("8", "OUT1"), ("9", "OUT1"), ("10", "OUT1")])
# supervisor com cão de guarda TPS3823-33 (SOT-23-5): 1 RESET, 2 GND, 3 MR, 4 WDI, 5 VDD
g.CUSTOM["TPS3823-33"] = simbolo("TPS3823-33", "U", 10.16, [("4", "WDI"), ("3", "MR"), ("2", "GND")], [("5", "VDD"), ("1", "RESET")])


# ------------------------------------------------------------------ tabela
T = g.Tabela()
BLOCOS = []          # (título, [refs]) na ordem do desenho
_bloco = None


def bloco(titulo):
    global _bloco
    _bloco = (titulo, [])
    BLOCOS.append(_bloco)


def c(ref, lib, valor, pinos, **extra):
    T.comp(ref, lib, valor, 0, 0, pinos)
    T[-1].update(extra)
    _bloco[1].append(ref)


R = lambda ref, val, a, b, **k: c(ref, "Device:R", val, {"1": a, "2": b}, **k)      # noqa: E731
C = lambda ref, val, a, b, **k: c(ref, "Device:C", val, {"1": a, "2": b}, **k)      # noqa: E731

# pinos do ESP32-S3 (ver CONTROLADORA.md)
ESP = {f"GPIO{n}": f"SIN{n}_A" for n in range(1, 11)}                      # ADC1: leitura de cada fio de sinal
ESP.update({"GPIO11": "IS_ADC", "GPIO12": "VBAT_ADC", "GPIO13": "TEMP_CAIXA"})   # ADC2
ESP.update({g_: f"POT{k}_CMD" for k, g_ in enumerate(("GPIO14", "GPIO15", "GPIO16", "GPIO17", "GPIO18", "GPIO21", "GPIO47", "GPIO48"), 1)})
ESP.update({"GPIO39": "FREQ1", "GPIO40": "FREQ2", "GPIO41": "CAN_TX", "GPIO42": "CAN_RX", "GPIO35": "I2C_SDA",
            "GPIO36": "I2C_SCL", "GPIO37": "IGN_SENSE", "GPIO45": "MANTER", "GPIO46": "WDI"})

# --- conectores (andar de baixo)
bloco("CHICOTE")
c("J1", "Connector_Generic:Conn_02x03_Odd_Even", "Mini-Fit Jr. 2×3: alimentação (bateria, terra, chave)",
  {"1": "VBAT", "2": "VBAT", "3": "GND", "4": "GND", "5": "IGN", "6": None}, pegada="MiniFit_6v")
c("J2", "Connector_Generic:Conn_01x05", "Micro-Fit 3.0 6 vias (5 usadas): rabicho do M12 da rede CAN",
  {"1": "CAN_MALHA", "2": None, "3": "CAN_GND", "4": "CAN_H", "5": "CAN_L"}, pegada="MicroFit_5v")
c("J3", "Connector_Generic:Conn_02x04_Odd_Even", "Mini-Fit Jr. 2×4: 8 saídas de potência",
  {str(k): f"POT{k}" for k in range(1, 9)}, pegada="MiniFit_8v")
c("J4", "Connector_Generic:Conn_02x07_Odd_Even", "Mini-Fit Jr. 2×7: 10 sinais universais, retornos, +5 V e +12 V",
  {**{str(k): f"SIN{k}" for k in range(1, 11)}, "11": "GND", "12": "GND", "13": "+5V_SENS", "14": "+12V_SAIDA"}, pegada="MiniFit_14v")

# --- entrada da bateria (andar de baixo)
bloco("ENTRADA")
c("D1", "Device:D_TVS", "SMBJ33A", {"1": "VBAT", "2": "GND"})                    # picos da linha (load dump)
c("D2", "Device:D", "1N4007", {"1": "+12F", "2": "VBAT"})                        # bateria invertida: lógica não recebe
c("D3", "Device:D_TVS", "SMBJ18A", {"1": "+12F", "2": "GND"})
C("C1", "220µF 50V SMD automotivo", "+12F", "GND")
C("C2", "220µF 50V SMD automotivo", "+12F", "GND")
c("FB1", "Device:FerriteBead", "Ferrite 2A", {"1": "+12F", "2": "BUCK_IN"})
c("F1", "Device:Polyfuse", "0.1A 16V PTC", {"1": "+5V", "2": "+5V_SENS"}, pegada="Fuse_1812_4532Metric")
c("F2", "Device:Polyfuse", "0.5A 30V PTC", {"1": "+12F", "2": "+12V_SAIDA"}, pegada="Fuse_1812_4532Metric")
R("R1", "100k", "VBAT", "VBAT_ADC")                                              # tensão da bateria: 0–36 V
R("R2", "10k", "VBAT_ADC", "GND")
C("C3", "100nF", "VBAT_ADC", "GND")
c("#FLG1", "power:PWR_FLAG", "PWR_FLAG", {"1": "VBAT"})
c("#FLG2", "power:PWR_FLAG", "PWR_FLAG", {"1": "GND"})
c("#FLG3", "power:PWR_FLAG", "PWR_FLAG", {"1": "+12F"})
c("#FLG4", "power:PWR_FLAG", "PWR_FLAG", {"1": "BUCK_IN"})

# --- fonte de 5 V (andar de cima), liga pela chave ou pelo "manter ligado" do firmware
bloco("FONTE 5 V")
T.fonte5v()
_bloco[1].extend(["U1", "R66", "C65", "L1", "D21"])
next(x for x in T if x["ref"] == "R66")["pinos"] = {"1": "BUCK_EN", "2": "GND"}  # sem chave nem firmware: desligada
C("C87", "47µF 10V", "+5V", "GND")
C("C88", "10µF 50V", "BUCK_IN", "GND")
R("R67", "47k", "IGN", "BUCK_EN")                                                # chave de ignição liga a fonte
c("D23", "Device:D_Schottky", "BAT54", {"1": "BUCK_EN", "2": "MANTER"})          # firmware segura ligada (3,3 V > 1,2 V)
R("R68", "47k", "IGN", "IGN_SENSE")                                              # o firmware vê a chave
R("R69", "10k", "IGN_SENSE", "GND")
c("#FLG5", "power:PWR_FLAG", "PWR_FLAG", {"1": "+5V"})

# --- ESP32-S3 com USB-C, LED, cão de guarda e temperatura da caixa (andar de cima)
bloco("ESP32")
n0 = len(T)
T.esp32(ESP)
_bloco[1].extend([x["ref"] for x in T[n0:]])
c("U3", "Agrale:TPS3823-33", "TPS3823-33DBVR", {"4": "WDI", "3": "+3V3", "2": "GND", "5": "+3V3", "1": "ESP_EN"}, pegada="SOT-23-5")
C("C4", "100nF", "+3V3", "GND")
R("R3", "100k", "MANTER", "GND")                                                 # na partida, "manter" desligado
c("TH1", "Device:Thermistor_NTC", "NTC 10k B3950", {"1": "+3V3", "2": "TEMP_CAIXA"})
R("R4", "10k", "TEMP_CAIXA", "GND")
C("C5", "100nF", "TEMP_CAIXA", "GND")

# --- rede CAN (andar de baixo, junto do conector)
bloco("REDE CAN")
T.can("U4", "C6", "C7", "R5", "R6", "C8", "D4")
_bloco[1].extend(["U4", "C6", "C7", "R5", "R6", "C8", "D4"])
next(x for x in T if x["ref"] == "R6")["pinos"] = {"1": "CAN_TERM_J", "2": "CAN_L"}
R("R7", "0Ω", "CAN_TERM", "CAN_TERM_J")       # terminação: não montar R7 quando a placa não estiver numa ponta da rede
R("R8", "0Ω", "CAN_GND", "GND")
R("R9", "1M", "CAN_MALHA", "GND")
C("C9", "4.7nF", "CAN_MALHA", "GND")

# --- expansores pelo I²C (andar de cima, junto dos canais de sinal)
bloco("EXPANSORES")
PCA = {"1": "GND", "2": "GND", "3": "GND", "4": "GND", "5": "GND", "24": "GND", "14": "GND", "23": "GND", "25": "GND",
       "26": "I2C_SCL", "27": "I2C_SDA", "28": "+3V3"}
saidas = [f"BX{k}_PWM" for k in range(1, N_SIN + 1)] + ["RV3_PWM", "RV4_PWM", None, None, None, None]
for led, rede in zip(("6", "7", "8", "9", "10", "11", "12", "13", "15", "16", "17", "18", "19", "20", "21", "22"), saidas):
    PCA[led] = rede
c("U5", "Driver_LED:PCA9685PW", "PCA9685PW", PCA)
C("C10", "100nF", "+3V3", "GND")
P_TCA = ("4", "5", "6", "7", "8", "9", "10", "11", "13", "14", "15", "16", "17", "18", "19", "20")   # P00–P07, P10–P17
for u, a0, nomes, cap in (("U6", "GND", [f"PU{k}_CMD" for k in range(1, 11)] + [f"U{10 + k}_DEN_CMD" for k in range(4)] + [None, None], "C11"),
                          ("U7", "+3V3", [f"PD{k}_CMD" for k in range(1, 11)] + ["DSEL_CMD"] + [None] * 5, "C12")):
    pinos = {"1": None, "2": "GND", "3": "GND", "21": a0, "12": "GND", "22": "I2C_SCL", "23": "I2C_SDA", "24": "+3V3"}
    pinos.update(dict(zip(P_TCA, nomes)))
    c(u, "Interface_Expansion:TCA9555PWR", "TCA9555PWR", pinos)
    C(cap, "100nF", "+3V3", "GND")
R("R10", "4.7k", "+3V3", "I2C_SDA")
R("R11", "4.7k", "+3V3", "I2C_SCL")

# --- saídas de potência: 4 × BTS7008-2EPA (andar de baixo)
for k in range(4):
    bloco(f"POTÊNCIA {2 * k + 1}-{2 * k + 2}")
    u, a, b = f"U{10 + k}", 2 * k + 1, 2 * k + 2
    base = 20 + 10 * k
    pinos = {"1": f"{u}_GND", "2": f"POT{a}_IN", "6": f"POT{b}_IN", "3": f"{u}_DEN", "5": f"{u}_DSEL", "4": f"{u}_IS",
             "7": None, "15": "VBAT"}
    pinos.update({n: f"POT{a}" for n in ("12", "13", "14")})
    pinos.update({n: f"POT{b}" for n in ("8", "9", "10")})
    c(u, "Agrale:BTS7008-2EPA", "BTS7008-2EPA", pinos, pegada="Infineon_PG-TSDSO-14-22_DuasSaidas")
    R(f"R{base}", "47", f"{u}_GND", "GND")                               # RGND (folha de dados)
    C(f"C{base}", "100nF", "VBAT", "GND")                                # CVS
    C(f"C{base + 1}", "47nF", "VBAT", f"{u}_GND")                        # CVSGND
    R(f"R{base + 1}", "4.7k", f"POT{a}_CMD", f"POT{a}_IN")              # RIN
    R(f"R{base + 2}", "4.7k", f"POT{b}_CMD", f"POT{b}_IN")
    R(f"R{base + 3}", "4.7k", f"{u}_DEN_CMD", f"{u}_DEN")               # RDEN
    R(f"R{base + 4}", "4.7k", "DSEL_CMD", f"{u}_DSEL")                  # RDSEL (um comando para as 4: só uma tem DEN ligado)
    R(f"R{base + 5}", "4.7k", f"{u}_IS", "IS_BUS")                       # RIS_PROT
    C(f"C{base + 2}", "10nF", f"POT{a}", "GND")                          # COUT
    C(f"C{base + 3}", "10nF", f"POT{b}", "GND")
    # estado sem o ESP32 comandando (partida, reinício, queda): desligado; para "seguro ligado", montar o de cima
    R(f"R{base + 6}", "47k", f"POT{a}_IN", "GND")
    R(f"R{base + 7}", "47k", "+3V3", f"POT{a}_IN", dnp=True)
    R(f"R{base + 8}", "47k", f"POT{b}_IN", "GND")
    R(f"R{base + 9}", "47k", "+3V3", f"POT{b}_IN", dnp=True)

bloco("MEDIÇÃO DE CORRENTE")
R("R12", "1.2k", "IS_BUS", "GND")                                        # RSENSE comum aos 4 chips
R("R13", "4.7k", "IS_BUS", "IS_ADC")                                     # RADC
C("C13", "220pF", "IS_ADC", "GND")                                       # CSENSE
c("D5", "Device:D_Zener", "BZT52C3V3", {"1": "IS_ADC", "2": "GND"})      # limita a falha (IS alto) para o ADC

# --- 10 sinais universais
bloco("PROTEÇÃO DOS SINAIS")           # supressores de surto junto do conector (andar de baixo)
for n in range(1, N_SIN + 1):
    c(f"D{100 + 20 * n}", "Device:D_TVS", "SMF24A", {"1": f"SIN{n}", "2": "GND"}, pegada="D_SOD-123F")
for n in range(1, N_SIN + 1):            # o resto de cada canal fica no andar de cima, junto do ESP32 e dos expansores
    if n in (1, 6):
        bloco(f"SINAIS {n}-{n + 4}")
    s = f"SIN{n}"
    b = 100 + 20 * n                     # 20 números por canal: nenhum se repete
    # saída para o negativo (PWM pelo PCA9685)
    # (o PCA9685 liga com as saídas em nível baixo e aciona o gate direto: sem resistores)
    c(f"Q{b}", "Transistor_FET:AO3400A", "AO3400A", {"1": f"BX{n}_PWM", "2": "GND", "3": s})
    # pull-up para 3,3 V (sensores contra o chassi: NTC, boia, chaves); o diodo protege o 3,3 V dos 12 V do fio
    c(f"Q{b + 1}", "Transistor_FET:AO3401A", "AO3401A", {"1": f"PU{n}_CMD", "2": "+3V3", "3": f"PU{n}_D"})
    R(f"R{b + 2}", "100k", "+3V3", f"PU{n}_CMD")
    R(f"R{b + 3}", "1k", f"PU{n}_D", f"PU{n}_R")
    c(f"D{b + 1}", "Device:D_Schottky", "BAT54", {"1": s, "2": f"PU{n}_R"})
    # pull-down (chaves que ligam o +12 V: corrente de limpeza do contato)
    c(f"Q{b + 2}", "Transistor_FET:2N7002", "2N7002", {"1": f"PD{n}_CMD", "2": "GND", "3": f"PD{n}_R"})
    R(f"R{b + 4}", "100k", f"PD{n}_CMD", "GND")
    R(f"R{b + 5}", "2.2k", s, f"PD{n}_R")
    # leitura: 0–20 V para o ADC
    R(f"R{b + 6}", "47k", s, f"{s}_A")
    R(f"R{b + 7}", "8.2k", f"{s}_A", "GND")
    C(f"C{b}", "100nF", f"{s}_A", "GND")
    if n in (1, 2):                      # frequência (fase do estator, velocidade)
        q = f"Q{b + 3}"
        R(f"R{b + 8}", "100k", s, f"FQ{n}_G")
        R(f"R{b + 9}", "22k", f"FQ{n}_G", "GND")
        c(q, "Transistor_FET:2N7002", "2N7002", {"1": f"FQ{n}_G", "2": "GND", "3": f"FREQ{n}"})
        R(f"R{b + 10}", "10k", "+3V3", f"FREQ{n}")
    if n in (3, 4):                      # resistência virtual (mostrador de boia/temperatura)
        c(f"U{b}", "Amplifier_Operational:MCP6001-OT", "MCP6001", {"1": f"RV{n}_B", "2": "GND", "3": f"RV{n}_SET", "4": f"RV{n}_E", "5": "+5V"})
        R(f"R{b + 8}", "1k", f"RV{n}_B", f"RV{n}_BB")
        c(f"Q{b + 3}", "Transistor_BJT:BCP56", "BCP56", {"1": f"RV{n}_BB", "2": s, "3": f"RV{n}_E", "4": s}, pegada="SOT-223-3_TabPin4")
        R(f"R{b + 9}", "2.2 1% 0.5W", f"RV{n}_E", "GND")                 # corrente = ajuste / 2,2 Ω (até ~0,2 A)
        R(f"R{b + 10}", "10k", f"RV{n}_PWM", f"RV{n}_F")                  # PWM do PCA9685 filtrado
        C(f"C{b + 1}", "1µF", f"RV{n}_F", "GND")
        R(f"R{b + 11}", "56k", f"RV{n}_F", f"RV{n}_SET")                  # 0–3,3 V -> 0–0,5 V
        R(f"R{b + 12}", "10k", f"RV{n}_SET", "GND")
        C(f"C{b + 2}", "100nF", f"RV{n}_SET", "GND")
        C(f"C{b + 3}", "100nF", "+5V", "GND")

ANDAR_CIMA = {"ESP32", "FONTE 5 V", "EXPANSORES", "SINAIS 1-5", "SINAIS 6-10"}


def blocos_pcb():
    """Blocos para a disposição das placas (formato de gerar_pcb.blocos)."""
    col = [[(t, 30, [r for r in rs if not r.startswith("#")])] for t, rs in BLOCOS]
    return [(0, col)]


T.sobem = {r for t, rs in BLOCOS if t in ANDAR_CIMA for r in rs if not r.startswith("#")}


# ------------------------------------------------------------------ esquema: desenho automático por blocos
def desenhar():
    import gerar_pcb as gp
    gp.interligar(T, blocos_pcb)                       # interligação entre os andares (J90/J91)
    blocos = list(BLOCOS)
    if not any(t == "INTERLIGAÇÃO" for t, _ in blocos):
        blocos.append(("INTERLIGAÇÃO", ["J90", "J91"]))
    D = pd.Desenho(T, set())

    def caixa(ref):
        """Extensão do símbolo com os tocos e os nomes das redes, relativa à origem (mm)."""
        xs, ys = [0.0], [0.0]
        for p, rede in D.c[ref]["pinos"].items():
            vx, vy, ox, oy = D.pino_rel(ref, p)
            comp = 2.54 + 1.3 * len(rede or "x") * 0.75 + 1.27
            xs += [vx, vx + ox * comp]
            ys += [vy, vy + oy * comp]
        texto = 1.27 + 0.85 * max(len(ref), len(D.c[ref]["valor"]))    # referência e valor à direita do símbolo
        return min(xs) - 2.54, min(ys) - 2.54, max(max(xs), max(vx_ for vx_ in xs) + texto) + 2.54, max(ys) + 2.54
    retangulos, x_col, y, larg_col, LIM = [], 25.4, 30.48, 0.0, 780.0
    for titulo, refs in blocos:
        caixas = {r: caixa(r) for r in refs}
        # prateleiras dentro do bloco, até ~180 mm de largura
        x, yb, alt, w_max, itens = 0.0, 0.0, 0.0, 0.0, []
        for r in refs:
            a, b, c_, d = caixas[r]
            w, h = c_ - a, d - b
            if x > 0 and x + w > 180:
                x, yb, alt = 0.0, yb + alt + 2.54, 0.0
            itens.append((r, x - a, yb - b))
            x += w + 2.54
            alt = max(alt, h)
            w_max = max(w_max, x)
        h_bloco = yb + alt
        if y + h_bloco + 10 > LIM:                     # próxima coluna de blocos
            x_col += larg_col + 12.7
            y, larg_col = 30.48, 0.0
        for r, dx, dy in itens:
            ox, oy = cd.r127(x_col + 2.54 + dx), cd.r127(y + 5.08 + dy)
            ox, oy = round(ox / 2.54) * 2.54, round(oy / 2.54) * 2.54
            D.pos[r] = (ox, oy, 0, False, False)
            for p, rede in D.c[r]["pinos"].items():
                if rede:
                    D.etiqueta(f"{r}.{p}", 2.54)
                else:
                    D.nc(f"{r}.{p}")
        retangulos.append((x_col, y, x_col + w_max + 5.08, y + h_bloco + 7.62, titulo))
        larg_col = max(larg_col, w_max + 5.08)
        y += h_bloco + 17.78
    for x_ in T:
        for p, rede in x_["pinos"].items():
            px, py, *_ = D.ponta(f"{x_['ref']}.{p}")
            D.F.pontas.append((px, py, rede))
    for x_ in T:                                       # footprint gravado no símbolo (conferência placa × esquema)
        if not x_["ref"].startswith("#"):
            x_["fp"] = "Agrale:" + (gp.footprint_interligacao(x_) if x_.get("andar") else gp.footprint_de(x_))
    erros = cd.validar(D.F)
    assert not erros, f"curto no desenho da controladora: {erros[:5]}"
    largura = max(r[2] for r in retangulos) + 25
    papel = "A0" if largura > 800 else "A1"
    nota = ("Controladora genérica (CONTROLADORA.md): a mesma placa nas duas caixas, em dois andares; o firmware define o que "
            "cada fio faz. Potência: 4 × BTS7008-2EPA (8 canais de 7,5 A). Sinais: 10 fios universais (entrada analógica, "
            "pull-up, pull-down, frequência nos fios 1–2, saída para o negativo com PWM, resistência virtual nos fios 3–4). "
            "Liga pela chave (IGN) ou pelo 'manter ligado' do firmware. Cão de guarda TPS3823 reinicia o ESP32. "
            "Estado sem o ESP32 comandando: resistor de 47 k em cada entrada de potência (montar o de cima = seguro ligado).")
    doc = pd.emitir(D, RAIZ, F_PCB, nota, projeto=PROJETO, titulo="Controladora genérica", blocos=retangulos,
                    pendencias=["Resistência virtual: testar com o mostrador de combustível (curva 0–190 Ω).",
                                "Terminação CAN: R7 montado só nas placas das pontas da rede."],
                    pend_xy=(25.4, 790.0 if papel == "A0" else 560.0, 300.0), nota_y=(810.0 if papel == "A0" else 575.0), papel=papel)
    return doc


def gravar_projeto(doc):
    os.makedirs(PASTA, exist_ok=True)
    with open(os.path.join(PASTA, ARQ), "w", encoding="utf-8") as f:
        f.write(g.escrever(doc) + "\n")
    q, f2 = g.q, g.f2
    raiz = ["kicad_sch", ["version", "20231120"], ["generator", '"eeschema"'], ["generator_version", '"8.0"'],
            ["uuid", RAIZ], ["paper", '"A4"'], ["title_block", ["title", '"Controladora genérica"'], ["company", '"Agrale"']],
            ["lib_symbols"],
            ["sheet", ["at", "30", "50"], ["size", "80", "40"], ["fields_autoplaced", "yes"],
             ["stroke", ["width", "0.1524"], ["type", "solid"]], ["fill", ["color", "0", "0", "0", "0.0000"]], ["uuid", F_PCB],
             ["property", '"Sheetname"', q(FOLHA), ["at", "30", "49.3", "0"], g.FONTE + [["justify", "left", "bottom"]]],
             ["property", '"Sheetfile"', q(ARQ), ["at", "30", "90.6", "0"], g.FONTE + [["justify", "left", "top"]]],
             ["instances", ["project", q(PROJETO), ["path", q("/" + RAIZ), ["page", '"2"']]]]],
            ["sheet_instances", ["path", '"/"', ["page", '"1"']]]]
    with open(os.path.join(PASTA, PROJETO + ".kicad_sch"), "w", encoding="utf-8") as f:
        f.write(g.escrever(raiz) + "\n")
    lib = ["kicad_symbol_lib", ["version", "20231120"], ["generator", '"gerar_controladora"'], ["generator_version", '"8.0"']]
    for s in g.CUSTOM.values():
        s2 = list(s)
        s2[1] = q(s[1].strip('"').split(":")[1])
        lib.append(s2)
    with open(os.path.join(PASTA, "Agrale.kicad_sym"), "w", encoding="utf-8") as f:
        f.write(g.escrever(lib) + "\n")
    with open(os.path.join(PASTA, "sym-lib-table"), "w", encoding="utf-8") as f:
        f.write('(sym_lib_table\n  (version 7)\n  (lib (name "Agrale")(type "KiCad")(uri "${KIPRJMOD}/Agrale.kicad_sym")(options "")(descr "Símbolos do projeto"))\n)\n')
    with open(os.path.join(PASTA, "fp-lib-table"), "w", encoding="utf-8") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "Agrale")(type "KiCad")(uri "${KIPRJMOD}/../Agrale.pretty")(options "")(descr "Footprints do projeto"))\n)\n')
    pro = os.path.join(PASTA, PROJETO + ".kicad_pro")
    if not os.path.exists(pro):
        with open(pro, "w", encoding="utf-8") as f:
            f.write('{\n  "meta": {\n    "filename": "%s.kicad_pro",\n    "version": 1\n  }\n}\n' % PROJETO)


def conferir():
    """ERC e conferência da netlist do KiCad contra a tabela (cada rede é uma rede só, sem curto)."""
    rpt = os.path.join(PASTA, "erc.rpt")
    r = subprocess.run(["kicad-cli", "sch", "erc", "--severity-error", "--exit-code-violations", "-o", rpt,
                        os.path.join(PASTA, PROJETO + ".kicad_sch")], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"ERC da controladora falhou: confira {rpt}")
    import verificar
    redes, _ = verificar.netlist(PASTA, PROJETO)
    rede_de = {p: k for k, pinos in redes.items() for p in pinos}
    erros = []
    verificar.conferir_placa(T, rede_de, erros, "controladora")
    if erros:
        raise SystemExit("Netlist da controladora diverge da tabela: " + "; ".join(erros[:8]))
    print(f"ERC: sem erros | netlist confere: {len(redes)} redes, {sum(1 for x in T if not x['ref'].startswith('#'))} componentes")


def footprint_duas_saidas():
    """PG-TSDSO-14 da chave dupla com cada saída numa barra: o pad do meio (9 e 13) cresce até cobrir os vizinhos da
    mesma saída (8–10 e 12–14), para a trilha larga de potência entrar; o 11 (sem ligação) fica como está."""
    import re
    import gerar_pcb as gp
    conectores()
    gp.preparar_biblioteca()
    orig = open(os.path.join(gp.LIB, "Infineon_PG-TSDSO-14-22.kicad_mod"), encoding="utf-8").read()
    var = orig.replace('(footprint "Infineon_PG-TSDSO-14-22"', '(footprint "Infineon_PG-TSDSO-14-22_DuasSaidas"', 1)
    for n in ("9", "13"):
        var, k = re.subn(r'(\(pad "%s" smd rect\s*\(at [^)]*\)\s*\(size [\d.]+ )0\.45\)' % n, r'\g<1>1.75)', var)
        assert k == 1, f"pad {n} do TSDSO não encontrado"
    var, k = re.subn(r'\t\(pad "11" smd .*?\n\t\)\n', '', var, count=1, flags=re.S)   # 11: sem ligação interna
    assert k == 1, "pad 11 do TSDSO não encontrado"
    open(os.path.join(gp.LIB, "Infineon_PG-TSDSO-14-22_DuasSaidas.kicad_mod"), "w", encoding="utf-8").write(var)
    # SOT-223 com a aba numerada como pino 4 (o símbolo do BCP56 tem o coletor no 2 e na aba, 4)
    orig = open(os.path.join(gp.LIB, "SOT-223-3_TabPin2.kicad_mod"), encoding="utf-8").read()
    var = orig.replace('(footprint "SOT-223-3_TabPin2"', '(footprint "SOT-223-3_TabPin4"', 1)
    pads = list(re.finditer(r'\(pad "2" smd \w+\s*\(at [^)]*\)\s*\(size ([\d.]+) ([\d.]+)\)', var))
    aba = max(pads, key=lambda m: float(m.group(1)) * float(m.group(2)))     # o pad "2" maior é a aba
    var = var[:aba.start()] + aba.group(0).replace('(pad "2"', '(pad "4"', 1) + var[aba.end():]
    open(os.path.join(gp.LIB, "SOT-223-3_TabPin4.kicad_mod"), "w", encoding="utf-8").write(var)


def conectores():
    """Conectores do chicote gerados a partir da carcaça oficial (antes de preparar a biblioteca, que os grava)."""
    import gerar_pcb as gp
    for n, nome in ((6, "MiniFit_6v"), (8, "MiniFit_8v"), (14, "MiniFit_14v"), (5, "MicroFit_5v")):
        gp.FIOS_N.setdefault(f"_ctrl{n}", n)
        gp.FIOS.setdefault(f"_ctrl{n}", nome)


def placa():
    import gerar_pcb as gp
    gp.interligar(T, blocos_pcb)
    footprint_duas_saidas()
    P = gp.Placa(PROJETO, PASTA, T, RAIZ, F_PCB, blocos_pcb, ("J1", "3"), "Controladora",
                 principal=["VBAT"], potencia=[f"POT{k}" for k in range(1, 9)] + ["+12F"],   # saídas: 1 mm (~3 A); BUCK_IN fina (< 0,3 A, pino SOT-23)
                 folha_nome=FOLHA, sch=os.path.join(PASTA, PROJETO + ".kicad_sch"), radio=True, folha_arq=ARQ)
    P.dir_projeto, P.projeto = PASTA, PROJETO
    P.camadas = 4                      # plano de terra interno: leituras analógicas, ruído, calor (CONTROLADORA.md)
    return P


def gerar():
    conectores()                       # antes de qualquer preparação da biblioteca de footprints
    doc = desenhar()
    gravar_projeto(doc)
    conferir()
    import gerar_pcb as gp
    import rotear_pcb
    import gerar_fabricacao
    P = placa()
    # variações finas em torno de 1,2 mm: as maiores não cabem em 100 × 100 mm
    nota = rotear_pcb.rotear(P, folgas=(1.2, 1.25, 1.15, 1.3, 1.1, 1.05, 1.35, 1.5, 1.8))
    aprovado = nota == (0, 0)
    for andar in P.andares():
        ok, rel = rotear_pcb.drc(andar)
        print(f"DRC ({andar.titulo}):", rel)
        if ok and aprovado:
            gerar_fabricacao.gerar(andar)
        aprovado = aprovado and ok
    if not aprovado:
        raise SystemExit("Controladora: roteamento ou DRC pendente.")


if __name__ == "__main__":
    gerar()
