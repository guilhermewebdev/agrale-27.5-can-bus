#!/usr/bin/env python3
"""Gera o projeto KiCad da caixa da frente (kicad/frente): folha raiz + folha Caixa da frente (PCB).

Versão com rede CAN (ver REDE-CAN.md): a caixa da frente fica atrás do farol e cuida do farol, posição,
setas dianteiras, painel, mostrador de combustível e da leitura dos punhos; conversa com a caixa traseira pela rede CAN.
Os conectores J4/J5 levam exatamente as redes de dados/chicote.json (conferido aqui e em verificar.py).
"""
import json
import os

import gerar_kicad as g
import pcb_desenho as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
PASTA = os.path.join(AQUI, "frente")
PROJETO = "frente"
FOLHA = "Caixa da frente (PCB)"
RAIZ, F_PCB = g.U("raiz-frente"), g.U("folha-frente")

FRENTE = g.Tabela()
comp, profet = FRENTE.comp, FRENTE.profet

# ------------------------------------------------------------------ conectores (rabichos soldados na placa)
comp("J4", "Connector_Generic:Conn_01x12", "Fios soldados com ancoragem (rabicho do DT04-12PA)", 0, 0, {
    "1": "FAROL_ALTO", "2": "FAROL_BAIXO", "3": "POSICAO", "4": "SETA_E", "5": "SETA_D", "6": "ACC_F",
    "7": "RESERVA", "8": "IND_OLEO", "9": "IND_NEUTRO", "10": "MOST_SIG", "11": "SEL_ALTO", "12": "FREIO_D"})
comp("J5", "Connector_Generic:Conn_01x06", "Fios soldados com ancoragem (rabicho do DT04-6P)", 0, 0, {
    "1": "FRENTE_12V", "2": "GND", "3": "CAN_H", "4": "CAN_L", "5": "SW_SETA_E", "6": "SW_SETA_D"})
# ------------------------------------------------------------------ alimentação (FRENTE_12V vem do fusível F3 da caixa traseira, depois da ignição)
comp("D9", "Device:D_TVS", "SMBJ33A", 0, 0, {"1": "FRENTE_12V", "2": "GND"})            # transientes da linha
comp("D1", "Device:D", "1N4007", 0, 0, {"1": "+12F", "2": "FRENTE_12V"})
comp("D3", "Device:D_TVS", "SMBJ18A", 0, 0, {"1": "+12F", "2": "GND"})
comp("C1", "Device:C_Polarized", "470µF 50V 105°C low-ESR", 0, 0, {"1": "+12F", "2": "GND"})
comp("FB1", "Device:FerriteBead", "Ferrite 2A", 0, 0, {"1": "+12F", "2": "BUCK_IN"})
comp("C88", "Device:C", "10µF 50V", 0, 0, {"1": "BUCK_IN", "2": "GND"})
comp("U1", "Agrale:Buck_5V", "Módulo buck 5V, entrada ≥ 40V (ex.: LM2596HV)", 0, 0, {"1": "BUCK_IN", "2": "GND", "3": "+5V"})
comp("C87", "Device:C", "47µF 10V", 0, 0, {"1": "+5V", "2": "GND"})
comp("C21", "Device:C", "100nF", 0, 0, {"1": "+3V3", "2": "GND"})
comp("#FLG01", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "+5V"})
comp("#FLG02", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "GND"})
comp("#FLG03", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "+3V3"})
# ------------------------------------------------------------------ chaves automotivas (PROFET+2 BTS7008-1EPP, VS = FRENTE_12V)
# farol baixo à prova de falha: entrada puxada para ligado pelo 12 V da placa (+12F, divisor 10k/4,7k);
# o ESP32 (BAIXO_CTL -> Q43) desliga para a luz de posição (motor parado) ou quando o seletor está no alto
profet("U3", "BTS7008-1EPP", "FRENTE_12V", "FAROL_BAIXO", "BAIXO_IN", "U3_DEN", None, "R100", "C80")
comp("R105", "Device:R", "10k", 0, 0, {"1": "+12F", "2": "BAIXO_IN"})
comp("R106", "Device:R", "4.7k", 0, 0, {"1": "BAIXO_IN", "2": "GND"})
comp("R110", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U3_DEN"})
comp("R46", "Device:R", "1k", 0, 0, {"1": "BAIXO_CTL", "2": "BAIXO_G"})
comp("R47", "Device:R", "100k", 0, 0, {"1": "BAIXO_G", "2": "GND"})
comp("Q43", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "BAIXO_G", "2": "GND", "3": "BAIXO_IN"})
# farol alto (o seletor do punho é só uma entrada) e luz de posição
profet("U4", "BTS7008-1EPP", "FRENTE_12V", "FAROL_ALTO", "U4_IN", "U4_DEN", None, "R101", "C81")
comp("R107", "Device:R", "4.7k", 0, 0, {"1": "ALTO_CTL", "2": "U4_IN"})
comp("R111", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U4_DEN"})
profet("U5", "BTS7008-1EPP", "FRENTE_12V", "POSICAO", "U5_IN", "U5_DEN", None, "R102", "C82")
comp("R109", "Device:R", "4.7k", 0, 0, {"1": "POSICAO_CTL", "2": "U5_IN"})
comp("R112", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U5_DEN"})
# setas dianteiras: o ESP32 da frente faz o pisca e manda cada troca pela rede (a traseira pisca junto).
# DEN ligado com o IN: só a seta acesa responde no IS; as duas dividem o resistor de leitura (lâmpada queimada)
profet("U6", "BTS7008-1EPP", "FRENTE_12V", "SETA_E", "U6_IN", "U6_DEN", "SETA_IS", "R103", "C83")
comp("R113", "Device:R", "4.7k", 0, 0, {"1": "SETA_E_CTL", "2": "U6_IN"})
comp("R114", "Device:R", "4.7k", 0, 0, {"1": "SETA_E_CTL", "2": "U6_DEN"})
profet("U7", "BTS7008-1EPP", "FRENTE_12V", "SETA_D", "U7_IN", "U7_DEN", "SETA_IS", "R104", "C84")
comp("R115", "Device:R", "4.7k", 0, 0, {"1": "SETA_D_CTL", "2": "U7_IN"})
comp("R116", "Device:R", "4.7k", 0, 0, {"1": "SETA_D_CTL", "2": "U7_DEN"})
comp("R117", "Device:R", "10k", 0, 0, {"1": "SETA_IS", "2": "GND"})               # RSENSE
comp("R118", "Device:R", "4.7k", 0, 0, {"1": "SETA_IS", "2": "SETA_SENSE"})       # RIS_PROT
comp("D8", "Device:D_Schottky", "BAT54", 0, 0, {"1": "+3V3", "2": "SETA_SENSE"})  # grampo do ADC
# ACC_F: alimentação dos punhos, buzina, painel e mostrador; sempre ligada (divisor no +12F), funciona como fusível eletrônico
profet("U8", "BTS7008-1EPP", "FRENTE_12V", "ACC_F", "U8_IN", "U8_DEN", None, "R119", "C85")
comp("R120", "Device:R", "10k", 0, 0, {"1": "+12F", "2": "U8_IN"})
comp("R121", "Device:R", "4.7k", 0, 0, {"1": "U8_IN", "2": "GND"})
comp("R122", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U8_DEN"})
# ------------------------------------------------------------------ comandos dos punhos (o contato liga o ACC_F na entrada)
FRENTE.entrada(("R140", "R141", "R142", "R143", "Q50"), "SEL_ALTO", "ENT_ALTO", "ACC_F", False)
FRENTE.entrada(("R144", "R145", "R146", "R147", "Q51"), "FREIO_D", "ENT_FREIO_D", "ACC_F", False)
FRENTE.entrada(("R148", "R149", "R150", "R151", "Q52"), "SW_SETA_E", "ENT_SETA_E", "ACC_F", False)
FRENTE.entrada(("R152", "R153", "R154", "R155", "Q53"), "SW_SETA_D", "ENT_SETA_D", "ACC_F", False)
# ------------------------------------------------------------------ painel e mostrador: dois 74HC595 em cadeia (3 pinos do ESP32)
for u, ser, qh2 in (("U9", "SR_DADOS", "SR_CADEIA"), ("U10", "SR_CADEIA", None)):
    comp(u, "74xx:74HC595", "74HC595", 0, 0, {"16": "+3V3", "8": "GND", "14": ser, "11": "SR_CLK", "12": "SR_LATCH",
                                             "13": "GND", "10": "+3V3", "9": qh2,
                                             **({"15": "ESC0", "1": "ESC1", "2": "ESC2", "3": "ESC3", "4": "ESC4", "5": "ESC5",
                                                 "6": "ESC6", "7": "ESC7"} if u == "U9" else
                                                {"15": "RES_CTL", "1": "OLEO_G", "2": "NEUTRO_G", "3": None, "4": None, "5": None,
                                                 "6": None, "7": None})})
comp("C90", "Device:C", "100nF", 0, 0, {"1": "+3V3", "2": "GND"})
comp("C91", "Device:C", "100nF", 0, 0, {"1": "+3V3", "2": "GND"})
# mostrador: sensor virtual 0–190 Ω (escada de 8 degraus); o ESP32 recebe o nível de combustível pela rede
for k in range(8):
    topo = "MOST_SIG" if k == 0 else f"T{k}"
    base = "GND" if k == 7 else f"T{k + 1}"
    comp(f"R{30 + k}", "Device:R", "23.7 1% 0.5W", 0, 0, {"1": topo, "2": base})
    comp(f"Q{20 + k}", "Transistor_FET:AO3400A", "AO3400", 0, 0, {"1": f"ESC{k}", "2": "GND", "3": topo})
# luz de reserva (lâmpada do painel ligada à massa: chave do lado positivo, P-MOSFET) e luzes de óleo/neutro (lado negativo)
comp("R41", "Device:R", "1k", 0, 0, {"1": "RES_CTL", "2": "RES_G"})
comp("R45", "Device:R", "100k", 0, 0, {"1": "RES_G", "2": "GND"})
comp("Q41", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "RES_G", "2": "GND", "3": "RES_B"})
comp("R44", "Device:R", "2k2", 0, 0, {"1": "RES_B", "2": "Q42_B"})
comp("R42", "Device:R", "10k", 0, 0, {"1": "Q42_B", "2": "+12F"})
comp("Q42", "Transistor_FET:DMP3099L", "DMP3099L", 0, 0, {"1": "Q42_B", "2": "+12F", "3": "RESERVA"})
comp("Q31", "Transistor_FET:AO3400A", "AO3400", 0, 0, {"1": "OLEO_G", "2": "GND", "3": "IND_OLEO"})
comp("Q32", "Transistor_FET:AO3400A", "AO3400", 0, 0, {"1": "NEUTRO_G", "2": "GND", "3": "IND_NEUTRO"})
comp("R48", "Device:R", "100k", 0, 0, {"1": "OLEO_G", "2": "GND"})
comp("R49", "Device:R", "100k", 0, 0, {"1": "NEUTRO_G", "2": "GND"})
# ------------------------------------------------------------------ medições e rede CAN
comp("R71", "Device:R", "100k", 0, 0, {"1": "+12F", "2": "ADC_VBAT_F"})   # depois do D1 (~0,7 V abaixo da linha)
comp("R72", "Device:R", "22k", 0, 0, {"1": "ADC_VBAT_F", "2": "GND"})
comp("C71", "Device:C", "100nF", 0, 0, {"1": "ADC_VBAT_F", "2": "GND"})
comp("R130", "Device:Thermistor_NTC", "NTC 10k B3950", 0, 0, {"1": "TEMP_CAIXA", "2": "GND"})
comp("R131", "Device:R", "4.7k", 0, 0, {"1": "+3V3", "2": "TEMP_CAIXA"})
comp("C92", "Device:C", "100nF", 0, 0, {"1": "TEMP_CAIXA", "2": "GND"})
comp("SW1", "Switch:SW_Push", "CAL (GPIO0/BOOT)", 0, 0, {"1": "CAL", "2": "GND"})
FRENTE.can("U11", "C150", "C151", "R160", "R161", "C152", "D11")
_ESP = {"5V": "+5V", "3V3": "+3V3", "GND": "GND", "GPIO34": "SETA_SENSE", "GPIO35": "ADC_VBAT_F", "GPIO32": "ENT_ALTO",
        "GPIO33": "ENT_SETA_E", "GPIO36": "TEMP_CAIXA", "GPIO39": "ENT_FREIO_D", "GPIO4": "SETA_E_CTL", "GPIO13": "SETA_D_CTL",
        "GPIO18": "SR_CLK", "GPIO19": "SR_LATCH", "GPIO21": "CAN_TX", "GPIO22": "CAN_RX", "GPIO23": "SR_DADOS",
        "GPIO25": "ALTO_CTL", "GPIO26": "BAIXO_CTL", "GPIO27": "ENT_SETA_D", "GPIO14": "POSICAO_CTL", "GPIO0": "CAL", "GPIO15": None}
comp("U2", "Agrale:ESP32-PICO-D4_Placa", "ESP32-PICO-D4 (placa)", 0, 0, {str(i + 1): _ESP[n] for i, n in enumerate(g.ESP_ESQ + g.ESP_DIR)})

NOTA = ("Caixa da frente (versão com rede CAN, ver REDE-CAN.md), atrás do farol. Alimentação FRENTE_12V pelo fusível F3 (15 A) da caixa traseira, "
        "depois da ignição; ESP32 pelo mesmo conjunto de proteção da traseira (D1, TVS, ferrite, buck). "
        "Chaves automotivas Infineon BTS7008-1EPP: U3 farol baixo, U4 farol alto, U5 posição, U6/U7 setas dianteiras, U8 ACC_F "
        "(punhos, buzina, painel e mostrador), com RGND 47 Ω e CVS 100 nF conforme datasheet. "
        "Farol à prova de falha: U3 liga pelo próprio 12 V; o ESP32 (BAIXO_CTL, Q43) desliga para a luz de posição (motor parado, informado pela rede) "
        "ou quando o seletor está no alto. ACC_F também liga sozinho: buzina e comandos funcionam mesmo com o ESP32 parado. "
        "Setas: o ESP32 pisca U6/U7 conforme o comando do punho e manda cada troca pela rede para a traseira; DEN ligado ao IN, "
        "o IS das duas divide R117 (lâmpada queimada). Indicadores de seta, farol alto e posição ficam nas mesmas saídas das lâmpadas. "
        "Comandos dos punhos: o contato liga o ACC_F na entrada; 3,3 kΩ de limpeza do contato, divisor 10k/10k e 2N7002 (aguenta os transientes da linha). "
        "Painel e mostrador: dois 74HC595 em cadeia (3 pinos): U9 comanda a escada de 8 degraus do mostrador (sensor virtual 0–190 Ω), "
        "U10 as luzes de reserva (Q41/Q42, lado positivo), óleo (Q31) e neutro (Q32, lado negativo). Os estados vêm da caixa traseira pela rede. "
        "Rede CAN: U11 TJA1051T/3, terminação 2 × 60,4 Ω + 4,7 nF, protetor D11. "
        "Conectores: Deutsch DT04-12PA e DT04-6P com flange na parede da caixa; rabichos de fio GXL soldados na placa em J4 e J5, com furo de ancoragem.")
PENDENCIAS = [
    "Caixa atrás do farol (gira com o guidão): vedação, fixação contra vibração e folga dos 5 fios (FRENTE_12V, GND, CAN_H, CAN_L, CDI_CORTE) na articulação.",
    "Firmware: pisca das setas, farol (motor rodando pela rede), painel e mostrador pelos 74HC595, comportamento com a rede perdida (REDE-CAN.md).",
    "Mostrador: se for do tipo térmico, trocar a escada por 1 transistor com PWM.",
    "U1 (módulo buck) e U2 (placa ESP32): footprints provisórios; medir os módulos reais.",
]
BLOCOS = [(25.4, 30.48, 76.2, 127.0, "Conectores"), (83.82, 30.48, 190.5, 83.82, "Alimentação"),
          (83.82, 88.9, 190.5, 127.0, "Rede CAN (até a caixa traseira)"), (83.82, 132.08, 190.5, 220.98, "Comandos dos punhos"),
          (198.12, 30.48, 266.7, 220.98, "Painel (74HC595 em cadeia, luzes de reserva, óleo e neutro)"),
          (271.78, 71.12, 325.12, 236.22, "ESP32, tensão e temperatura da caixa"),
          (345.44, 30.48, 421.64, 240.03, "Mostrador de combustível (sensor virtual 0–190Ω)"),
          (431.8, 30.48, 556.26, 360.68, "Chaves automotivas (PROFET+2): farol baixo/alto, posição, setas, ACC_F")]


def desenhar():
    D = pd.Desenho(FRENTE, set())
    E = D.etiqueta
    # conectores
    D.por("J4", "1", 45.72, 60.96)
    D.por("J5", "1", 45.72, 101.6)
    for ref, n in (("J4", 12), ("J5", 6)):
        for p in range(1, n + 1):
            E(f"{ref}.{p}", 5.08)
    # alimentação
    pd.em_linha(D, ("D9", "D1", "D3", "C1", "FB1", "C88", "C87", "C21"), 93.98, 45.72)
    pd.ci(D, "U1", "1", 101.6, 71.12)
    # rede CAN
    pd.can(D, "U11", "C150", "C151", "R160", "R161", "C152", "D11", 101.6, 101.6)
    # comandos dos punhos
    pd.entradas(D, [("R140", "R141", "R142", "R143", "Q50"), ("R144", "R145", "R146", "R147", "Q51"),
                    ("R148", "R149", "R150", "R151", "Q52"), ("R152", "R153", "R154", "R155", "Q53")], 93.98, 142.24)
    # painel: 74HC595 em cadeia, reserva (P-MOSFET), óleo e neutro
    pd.ci(D, "U9", "14", 213.36, 50.8)
    pd.ci(D, "U10", "14", 213.36, 104.14)
    pd.em_linha(D, ("C90", "C91", "R41", "R45", "R44", "R42"), 205.74, 152.4)
    pd.em_linha(D, ("R48", "R49"), 205.74, 175.26)
    for i, q in enumerate(("Q41", "Q42", "Q31", "Q32")):
        D.por(q, "1", 233.68 + 15.24 * (i % 2), 177.8 + 20.32 * (i // 2))
        for pn in ("1", "2", "3"):
            E(f"{q}.{pn}", 2.54)
    # ESP32 e medições
    D.por("U2", "1", 289.56, 96.52)
    for p in range(1, len(g.ESP_ESQ) + len(g.ESP_DIR) + 1):
        if D.c["U2"]["pinos"][str(p)]:
            E(f"U2.{p}", 5.08)
        else:
            D.nc(f"U2.{p}")
    pd.em_linha(D, ("R71", "R72", "C71", "R130", "R131"), 279.4, 175.26)
    pd.em_linha(D, ("C92",), 279.4, 198.12)
    D.por("SW1", "1", 289.56, 213.36)
    E("SW1.1", direcao=(-1, 0)); E("SW1.2")
    # mostrador: escada de 8 degraus (mesmo desenho da versão de uma caixa)
    xr = 360.68
    for k in range(8):
        yk = 45.72 + 25.4 * k
        D.por(f"R{30 + k}", "1", xr, yk)
        if k == 0:
            E("R30.1", direcao=(0, -1))
        else:
            D.fio(f"R{29 + k}.2", f"R{30 + k}.1")
        q = f"Q{20 + k}"
        D.por(q, "3", 370.84, yk, my=True)
        D.fio(f"R{30 + k}.1", f"{q}.3")
        E(f"{q}.2")
        E(f"{q}.1", 10.16)
        if k == 7:
            E("R37.2")
    # chaves
    xc = 497.84
    for k, args in enumerate((("U3", "R105", None, "R110", "R100", "C80"),
                              ("U4", "R107", None, "R111", "R101", "C81"),
                              ("U5", "R109", None, "R112", "R102", "C82"),
                              ("U6", "R113", None, "R114", "R103", "C83"),
                              ("U7", "R115", None, "R116", "R104", "C84"),
                              ("U8", "R120", "R121", "R122", "R119", "C85"))):
        pd.chave(D, args[0], xc, 55.88 + 50.8 * k, *args[1:])
    # farol baixo: divisor R105/R106 a partir do 12 V (ligado por padrão); o ESP32 puxa a entrada para zero (Q43)
    E((xc - 12.7, 55.88 - 2.54), rede="BAIXO_IN", direcao=(0, -1))
    y = 55.88 + 30.48
    D.por("R106", "1", 487.68, y - 5.08)
    E("R106.1", direcao=(0, -1)); E("R106.2")
    D.por("R46", "1", 449.58, y, rot=90)
    E("R46.1")
    D.por("Q43", "1", 472.44, y)
    D.fio("R46.2", "Q43.1")
    D.por("R47", "1", 464.82, y + 5.08)
    D.fio((464.82, y), "R47.1", rede="BAIXO_G")
    E("R47.2"); E("Q43.2")
    E("Q43.3", direcao=(0, -1))
    # leitura da corrente das setas
    y = 55.88 + 4 * 50.8 + 25.4
    pd.em_linha(D, ("R117", "R118"), 449.58, y, passo=12.7)
    D.por("D8", "1", 474.98, y + 3.81, rot=90)
    E("D8.1", direcao=(0, -1)); E("D8.2")
    for i, fl in enumerate(("#FLG01", "#FLG02", "#FLG03")):
        D.por(fl, "1", 510.54 + 10.16 * i, 353.06)
        E(fl + ".1", direcao=(0, 1))
    faltam = [f"{c['ref']}.{p}" for c in FRENTE for p in c["pinos"] if f"{c['ref']}.{p}" not in D.ligados]
    assert not faltam, f"pinos sem ligação no desenho da caixa da frente: {faltam}"
    for c in FRENTE:
        for p, rede in c["pinos"].items():
            x, y, *_ = D.ponta(f"{c['ref']}.{p}")
            D.F.pontas.append((x, y, rede))
    return D


def conferir_chicote():
    """J4/J5 da placa levam as mesmas redes que o chicote manda para esses pinos."""
    d = json.load(open(os.path.join(AQUI, "..", "dados", "chicote.json"), encoding="utf-8"))
    rede_de = {(c, str(p)): n for n, r in d["redes"].items() for c, p in r["pinos"]}
    erros = []
    for c in FRENTE:
        if c["ref"] in ("J4", "J5"):
            for p, rede in c["pinos"].items():
                if rede_de.get((c["ref"], p)) != rede:
                    erros.append(f"{c['ref']}.{p}: placa {rede}, chicote {rede_de.get((c['ref'], p))}")
    return erros


def gerar():
    import chicote_desenho as cd
    import gerar_pcb
    os.makedirs(PASTA, exist_ok=True)
    erros = conferir_chicote()
    assert not erros, f"caixa da frente diferente do chicote: {erros}"
    gerar_pcb.preparar_biblioteca()
    for c in FRENTE:
        c["fp"] = ("Agrale:" + gerar_pcb.footprint_de(c)) if not c["ref"].startswith("#") else ""
    D = desenhar()
    erros = cd.validar(D.F)
    assert not erros, f"curto no desenho da caixa da frente: {erros[:5]}"
    gravar = lambda nome, doc: open(os.path.join(PASTA, nome), "w", encoding="utf-8").write(g.escrever(doc) + "\n")
    gravar("caixa-frente.kicad_sch", pd.emitir(D, RAIZ, F_PCB, NOTA, projeto=PROJETO, titulo="Caixa da frente — PCB", blocos=BLOCOS,
                                               pendencias=PENDENCIAS, pend_xy=(198.12, 236.22, 325.12), nota_y=378))
    q, f2, FONTE = g.q, g.f2, g.FONTE
    folha = ["sheet", ["at", "30", "50"], ["size", "80", "40"], ["fields_autoplaced", "yes"],
             ["stroke", ["width", "0.1524"], ["type", "solid"]], ["fill", ["color", "0", "0", "0", "0.0000"]], ["uuid", F_PCB],
             ["property", '"Sheetname"', q(FOLHA), ["at", "30", "49.3", "0"], FONTE + [["justify", "left", "bottom"]]],
             ["property", '"Sheetfile"', '"caixa-frente.kicad_sch"', ["at", "30", "90.6", "0"], FONTE + [["justify", "left", "top"]]],
             ["instances", ["project", q(PROJETO), ["path", q("/" + RAIZ), ["page", '"2"']]]]]
    gravar(PROJETO + ".kicad_sch", ["kicad_sch", ["version", "20231120"], ["generator", '"eeschema"'], ["generator_version", '"8.0"'],
                                    ["uuid", RAIZ], ["paper", '"A4"'],
                                    ["title_block", ["title", '"Agrale — caixa da frente (rede CAN)"'], ["company", '"Agrale"']],
                                    ["lib_symbols"], folha,
                                    ["text", q("Caixa da frente: farol, posição, setas dianteiras, painel, mostrador e comandos dos punhos.\n"
                                               "Conversa com a caixa traseira (projeto kicad/agrale) pela rede CAN; chicote em kicad/chicote.kicad_sch (plugues P4/P5)."),
                                     ["exclude_from_sim", "no"], ["at", "30", "110", "0"], FONTE + [["justify", "left", "top"]], ["uuid", g.U("raiz-frente-txt")]],
                                    ["sheet_instances", ["path", '"/"', ["page", '"1"']]]])
    with open(os.path.join(PASTA, "sym-lib-table"), "w", encoding="utf-8") as f:
        f.write('(sym_lib_table\n  (version 7)\n  (lib (name "Agrale")(type "KiCad")(uri "${KIPRJMOD}/../Agrale.kicad_sym")(options "")(descr "Símbolos do projeto"))\n)\n')
    with open(os.path.join(PASTA, "fp-lib-table"), "w", encoding="utf-8") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "Agrale")(type "KiCad")(uri "${KIPRJMOD}/../Agrale.pretty")(options "")(descr "Footprints do projeto"))\n)\n')
    pro = os.path.join(PASTA, PROJETO + ".kicad_pro")
    if not os.path.exists(pro):
        with open(pro, "w", encoding="utf-8") as f:
            f.write('{\n  "meta": {\n    "filename": "%s.kicad_pro",\n    "version": 1\n  }\n}\n' % PROJETO)
    print(f"Caixa da frente: {len(FRENTE)} componentes")


def blocos():
    chave = lambda u, extra: [u] + extra
    return [
        (4, [[("CHICOTE", 16, ["J5", "J4"])]]),
        (22, [[("FAROL", 30, chave("U3", ["R100", "C80", "R105", "R106", "R110", "Q43", "R46", "R47", "U4", "R101", "C81", "R107", "R111"]))],
              [("POSIÇÃO", 30, chave("U5", ["R102", "C82", "R109", "R112"])),
               ("ACC_F", 30, chave("U8", ["R119", "C85", "R120", "R121", "R122"]))],
              [("SETAS", 30, ["U6", "U7", "R103", "C83", "R113", "R114", "R104", "C84", "R115", "R116", "R117", "R118", "D8"])]]),
        (88, [[("ESP32", 60, ["U2", "C21", "SW1", "R71", "R72", "C71", "R130", "R131", "C92"])],
              [("CAN", 30, ["U11", "C150", "C151", "R160", "R161", "C152", "D11"]),
               ("COMANDOS", 30, [f"R{n}" for n in range(140, 156)] + ["Q50", "Q51", "Q52", "Q53"])],
              [("PAINEL", 30, ["U9", "U10", "C90", "C91", "Q41", "Q42", "R41", "R42", "R44", "R45", "Q31", "Q32", "R48", "R49"]),
               ("MOSTRADOR", 60, [f"Q{20 + k}" for k in range(8)] + [f"R{30 + k}" for k in range(8)])],
              [("FONTE 5 V", 60, ["U1", "D1", "D3", "D9", "C1", "FB1", "C88", "C87"])]]),
    ]


def placa():
    import gerar_pcb
    return gerar_pcb.Placa(PROJETO, PASTA, FRENTE, RAIZ, F_PCB, blocos, ("J5", "2"), "Caixa da frente",
                           principal=["FRENTE_12V"],
                           potencia=["FAROL_ALTO", "FAROL_BAIXO", "POSICAO", "SETA_E", "SETA_D", "ACC_F"],   # +12F só alimenta o buck e a luz de reserva (< 0,5 A)
                           folha_nome=FOLHA)


if __name__ == "__main__":
    gerar()
