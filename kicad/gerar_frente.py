#!/usr/bin/env python3
"""Gera a folha Caixa da frente (PCB) do projeto KiCad "agrale" (junto com as folhas Chicote e Caixa traseira).
A placa da frente fica em kicad/frente/frente.kicad_pcb.

Versão com rede CAN (ver REDE-CAN.md): a caixa da frente fica atrás do farol e cuida do farol, posição,
setas dianteiras, painel, mostrador de combustível e da leitura dos punhos; conversa com a caixa traseira pela rede CAN.
Os conectores J4/J5 levam exatamente as redes de dados/chicote.json (conferido aqui e em verificar.py).
"""
import json
import os
import re

import gerar_kicad as g
import pcb_desenho as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
PASTA = os.path.join(AQUI, "frente")          # placa, fabricação e imagens da caixa da frente
ARQ = "caixa-frente.kicad_sch"
FOLHA = "Caixa da frente (PCB)"
RAIZ, F_PCB = g.U("raiz"), g.U("folha-frente")


CONECTORES = ("J4", "J5", "J7", "J8", "J9", "J10", "J11", "J12")


def N(ref):
    """Referência no projeto: as peças da frente usam a série 200 (U2 -> U202, R100 -> R300) para não repetir as da traseira;
    J4/J5 (conectores do chicote) e as marcas de alimentação mantêm o nome."""
    if ref.startswith("#") or ref in CONECTORES:
        return ref
    m = re.fullmatch(r"([A-Z]+)(\d+)", ref)
    return f"{m.group(1)}{int(m.group(2)) + 200}"


ORIG = g.Tabela()                              # tabela com a numeração local (usada no desenho)
comp, profet = ORIG.comp, ORIG.profet
FRENTE = ORIG                                  # trocada pela tabela renumerada no fim do módulo

# ------------------------------------------------------------------ conectores (rabichos soldados na placa)
comp("J4", "Connector_Generic:Conn_01x12", "Fios soldados com ancoragem (rabicho do DT04-12PA, chicote da frente)", 0, 0, {
    "1": "SETA_E", "2": "SETA_D", "3": "ACC_F", "4": "RESERVA", "5": "IND_OLEO", "6": "IND_NEUTRO", "7": "MOST_SIG",
    "8": "FAROL_ALTO", "9": "POSICAO", "10": "BUZINA", "11": None, "12": None})
comp("J5", "Connector_Generic:Conn_01x03", "Fios soldados com ancoragem (rabicho do DT04-3P, tronco para o centro)", 0, 0, {
    "1": "FRENTE_12V", "2": "GND", "3": "CDI_CORTE"})
# farol e punhos encaixam direto na caixa (DT04 de painel); o corta-corrente e a buzina só atravessam a placa
comp("J7", "Connector_Generic:Conn_01x03", "Fios soldados com ancoragem (DT04-3P: farol)", 0, 0, {"1": "FAROL_ALTO", "2": "GND", "3": "FAROL_BAIXO"})
comp("J8", "Connector_Generic:Conn_01x02", "Fios soldados com ancoragem (DT04-2P: luz de posição)", 0, 0, {"1": "GND", "2": "POSICAO"})
comp("J9", "Connector_Generic:Conn_01x03", "Fios soldados com ancoragem (DT04-3P: punho esquerdo)", 0, 0, {"1": "ACC_F", "2": "ACC_F", "3": "ACC_F"})
comp("J10", "Connector_Generic:Conn_01x06", "Fios soldados com ancoragem (DT04-6P: punho esquerdo)", 0, 0, {
    "1": None, "2": "SEL_ALTO", "3": "SW_SETA_D", "4": "SW_SETA_E", "5": "ACC_F", "6": "BUZINA"})
comp("J11", "Connector_Generic:Conn_01x04", "Fios soldados com ancoragem (DT04-4P: punho direito)", 0, 0, {
    "1": "ACC_F", "2": "FREIO_D", "3": "GND", "4": "CDI_CORTE"})
comp("J12", "Connector_Generic:Conn_01x05", "Fios soldados com ancoragem (rabicho do conector M12 de painel, rede CAN)", 0, 0, {
    "1": "CAN_MALHA", "2": None, "3": "CAN_GND", "4": "CAN_H", "5": "CAN_L"})
comp("R180", "Device:R", "0Ω", 0, 0, {"1": "CAN_GND", "2": "GND"})
comp("C180", "Device:C", "100nF", 0, 0, {"1": "CAN_MALHA", "2": "GND"})        # malha aterrada só na traseira (aqui só em RF)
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
comp("#FLG04", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "+5V"})
comp("#FLG05", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "+3V3"})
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
ORIG.entrada(("R140", "R141", "R142", "R143", "Q50"), "SEL_ALTO", "ENT_ALTO", "ACC_F", False)
ORIG.entrada(("R144", "R145", "R146", "R147", "Q51"), "FREIO_D", "ENT_FREIO_D", "ACC_F", False)
ORIG.entrada(("R148", "R149", "R150", "R151", "Q52"), "SW_SETA_E", "ENT_SETA_E", "ACC_F", False)
ORIG.entrada(("R152", "R153", "R154", "R155", "Q53"), "SW_SETA_D", "ENT_SETA_D", "ACC_F", False)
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
ORIG.can("U11", "C150", "C151", "R160", "R161", "C152", "D11")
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
        "Conectores na parede da caixa, com rabichos de fio GXL soldados na placa (furo de ancoragem): J4 DT04-12PA (chicote da frente: setas, painel, mostrador, buzina), "
        "J5 DT04-3P (tronco: FRENTE_12V, terra, corta-corrente), J12 M12 (cabo CAN próprio; malha no terra só por C180), "
        "e o farol (J7, J8) e os punhos (J9, J10, J11) encaixam direto, sem chicote. Corta-corrente (J11 -> J5) e buzina (J10 -> J4) só atravessam a placa.")
PENDENCIAS = [
    "Caixa atrás do farol (gira com o guidão): vedação, fixação contra vibração e folga na articulação do tronco (FRENTE_12V, GND, CDI_CORTE) e do cabo CAN.",
    "Firmware: pisca das setas, farol (motor rodando pela rede), painel e mostrador pelos 74HC595, comportamento com a rede perdida (REDE-CAN.md).",
    "Mostrador: se for do tipo térmico, trocar a escada por 1 transistor com PWM.",
    "U1 (módulo buck) e U2 (placa ESP32): footprints provisórios; medir os módulos reais.",
]
BLOCOS = [(25.4, 30.48, 76.2, 241.3, "Conectores (J7–J11: farol e punhos encaixam direto)"), (83.82, 226.06, 190.5, 254.0, "Terra e malha do cabo CAN"), (83.82, 30.48, 190.5, 83.82, "Alimentação"),
          (83.82, 88.9, 190.5, 127.0, "Rede CAN (até a caixa traseira)"), (83.82, 132.08, 190.5, 220.98, "Comandos dos punhos"),
          (198.12, 30.48, 266.7, 220.98, "Painel (74HC595 em cadeia, luzes de reserva, óleo e neutro)"),
          (271.78, 71.12, 325.12, 236.22, "ESP32, tensão e temperatura da caixa"),
          (345.44, 30.48, 421.64, 240.03, "Mostrador de combustível (sensor virtual 0–190Ω)"),
          (431.8, 30.48, 556.26, 360.68, "Chaves automotivas (PROFET+2): farol baixo/alto, posição, setas, ACC_F")]


def desenhar(globais):
    D = pd.Desenho(ORIG, globais)
    E = D.etiqueta
    # conectores
    y = 50.8
    for ref, n in (("J4", 12), ("J5", 3), ("J12", 5), ("J7", 3), ("J8", 2), ("J9", 3), ("J10", 6), ("J11", 4)):
        D.por(ref, "1", 45.72, y)
        for p in range(1, n + 1):
            if D.c[ref]["pinos"][str(p)]:
                E(f"{ref}.{p}", 5.08)
            else:
                D.nc(f"{ref}.{p}")
        y += 2.54 * (n + 3)
    pd.em_linha(D, ("R180", "C180"), 93.98, 236.22)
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
    for i, fl in enumerate(("#FLG04", "#FLG05")):
        D.por(fl, "1", 510.54 + 10.16 * i, 353.06)
        E(fl + ".1", direcao=(0, 1))
    faltam = [f"{c['ref']}.{p}" for c in ORIG for p in c["pinos"] if f"{c['ref']}.{p}" not in D.ligados]
    assert not faltam, f"pinos sem ligação no desenho da caixa da frente: {faltam}"
    for c in ORIG:
        for p, rede in c["pinos"].items():
            x, y, *_ = D.ponta(f"{c['ref']}.{p}")
            D.F.pontas.append((x, y, rede))
    # numeração do projeto (série 200)
    D.pos = {N(k): v for k, v in D.pos.items()}
    D.c = {N(k): dict(v, ref=N(k)) for k, v in D.c.items()}
    return D


def conferir_chicote():
    """Os conectores da placa (J4, J5, J7–J12) levam as mesmas redes que o chicote manda para esses pinos."""
    d = json.load(open(os.path.join(AQUI, "..", "dados", "chicote.json"), encoding="utf-8"))
    rede_de = {(c, str(p)): n for n, r in d["redes"].items() for c, p in r["pinos"]}
    erros = []
    for c in FRENTE:
        if c["ref"] in CONECTORES:
            for p, rede in c["pinos"].items():
                if rede_de.get((c["ref"], p)) != rede:
                    erros.append(f"{c['ref']}.{p}: placa {rede}, chicote {rede_de.get((c['ref'], p))}")
    return erros


def gerar_folha(globais):
    """Grava caixa-frente.kicad_sch (folha do projeto agrale). globais: redes que passam pelo chicote (J4/J5) e o GND."""
    import chicote_desenho as cd
    import gerar_pcb
    os.makedirs(PASTA, exist_ok=True)
    erros = conferir_chicote()
    assert not erros, f"caixa da frente diferente do chicote: {erros}"
    for c in ORIG:
        c["fp"] = ("Agrale:" + gerar_pcb.footprint_de(c)) if not c["ref"].startswith("#") else ""
    for c in FRENTE:
        c["fp"] = ("Agrale:" + gerar_pcb.footprint_de(c)) if not c["ref"].startswith("#") else ""
    D = desenhar(globais)
    erros = cd.validar(D.F)
    assert not erros, f"curto no desenho da caixa da frente: {erros[:5]}"
    with open(os.path.join(AQUI, ARQ), "w", encoding="utf-8") as f:
        f.write(g.escrever(pd.emitir(D, RAIZ, F_PCB, NOTA, projeto=g.PROJETO, titulo="Caixa da frente — PCB", blocos=BLOCOS,
                                     pendencias=PENDENCIAS, pend_xy=(198.12, 236.22, 325.12), nota_y=378)) + "\n")
    with open(os.path.join(PASTA, "fp-lib-table"), "w", encoding="utf-8") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "Agrale")(type "KiCad")(uri "${KIPRJMOD}/../Agrale.pretty")(options "")(descr "Footprints do projeto"))\n)\n')
    return len(FRENTE)


def blocos():
    chave = lambda u, extra: [u] + extra
    return [(x, [[(t, w, [N(r) for r in rs]) for t, w, rs in linha] for linha in col]) for x, col in _blocos()]


def _blocos():
    chave = lambda u, extra: [u] + extra
    return [
        (4, [[("CHICOTE", 16, ["J5", "J12", "J4", "J7", "J8", "J9", "J10", "J11"])]]),
        (22, [[("FAROL", 30, chave("U3", ["R100", "C80", "R105", "R106", "R110", "Q43", "R46", "R47", "U4", "R101", "C81", "R107", "R111"]))],
              [("POSIÇÃO", 30, chave("U5", ["R102", "C82", "R109", "R112"])),
               ("ACC_F", 30, chave("U8", ["R119", "C85", "R120", "R121", "R122"]))],
              [("SETAS", 30, ["U6", "U7", "R103", "C83", "R113", "R114", "R104", "C84", "R115", "R116", "R117", "R118", "D8"])]]),
        (88, [[("ESP32", 60, ["U2", "C21", "SW1", "R71", "R72", "C71", "R130", "R131", "C92"])],
              [("CAN", 30, ["U11", "C150", "C151", "R160", "R161", "C152", "D11", "R180", "C180"]),
               ("COMANDOS", 30, [f"R{n}" for n in range(140, 156)] + ["Q50", "Q51", "Q52", "Q53"])],
              [("PAINEL", 30, ["U9", "U10", "C90", "C91", "Q41", "Q42", "R41", "R42", "R44", "R45", "Q31", "Q32", "R48", "R49"]),
               ("MOSTRADOR", 60, [f"Q{20 + k}" for k in range(8)] + [f"R{30 + k}" for k in range(8)])],
              [("FONTE 5 V", 60, ["U1", "D1", "D3", "D9", "C1", "FB1", "C88", "C87"])]]),
    ]


def placa():
    import gerar_pcb
    return gerar_pcb.Placa("frente", PASTA, FRENTE, RAIZ, F_PCB, blocos, ("J5", "2"), "Caixa da frente",
                           principal=["FRENTE_12V"],
                           potencia=["FAROL_ALTO", "FAROL_BAIXO", "POSICAO", "SETA_E", "SETA_D", "ACC_F", "BUZINA"],   # +12F só alimenta o buck e a luz de reserva (< 0,5 A)
                           folha_nome=FOLHA, sch=os.path.join(AQUI, g.PROJETO + ".kicad_sch"))


FRENTE = g.Tabela(dict(c, ref=N(c["ref"])) for c in ORIG)   # tabela do projeto (placa, verificação, fabricação)
_REF = re.compile(r"\b(U|Q|R|D|C)(\d+)\b")
NOTA = _REF.sub(lambda m: N(m.group(0)), NOTA)
PENDENCIAS = [_REF.sub(lambda m: N(m.group(0)), p) for p in PENDENCIAS]
