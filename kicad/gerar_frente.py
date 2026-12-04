#!/usr/bin/env python3
"""Gera a folha Caixa da frente (PCB) do projeto KiCad "agrale" (junto com as folhas Chicote e Caixa traseira).
A placa da frente fica em kicad/frente/frente.kicad_pcb.

Versão com rede CAN (ver REDE-CAN.md): a caixa da frente fica atrás do farol e cuida do farol, posição,
setas dianteiras, painel e da leitura dos punhos (inclusive o botão da buzina); conversa com a caixa traseira pela rede CAN.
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


CONECTORES = ("J4", "J5", "J7", "J8", "J9", "J10", "J11", "J12", "J13", "J14")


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

# ------------------------------------------------------------------ conectores (Mini-Fit Jr. na borda da placa)
comp("J4", "Connector_Generic:Conn_01x12", "Mini-Fit Jr. 12 vias: chicote do painel", 0, 0, {
    "1": "SETA_E", "2": "SETA_D", "3": "ACC_F", "4": "RESERVA", "5": "IND_OLEO", "6": "IND_NEUTRO", "7": "FAROL_ALTO", "8": "POSICAO",
    "9": "IND_ALERTA", "10": None, "11": None, "12": None})
comp("J5", "Connector_Generic:Conn_01x03", "Mini-Fit Jr. 4 vias (3 usadas): tronco para o centro", 0, 0, {
    "1": "FRENTE_12V", "2": "GND", "3": "CDI_CORTE"})
# Farol, setas e punhos ligam à caixa por rabichos; o corta-corrente só atravessa a placa.
# J7, J8, J13, J14: o terra das lâmpadas vai à emenda de terra da frente, fora da caixa (a placa não leva a
# corrente de volta dos faróis e setas; ver kicad/correntes.py)
comp("J7", "Connector_Generic:Conn_01x03", "Mini-Fit Jr. 4 vias (3 usadas): farol", 0, 0, {"1": "FAROL_ALTO", "2": "", "3": "FAROL_BAIXO"})
comp("J8", "Connector_Generic:Conn_01x02", "Mini-Fit Jr. 2 vias: luz de posição", 0, 0, {"1": "", "2": "POSICAO"})
comp("J9", "Connector_Generic:Conn_01x03", "Mini-Fit Jr. 4 vias (3 usadas): punho esquerdo", 0, 0, {"1": "ACC_F", "2": "ACC_F", "3": "ACC_F"})
comp("J10", "Connector_Generic:Conn_01x06", "Mini-Fit Jr. 6 vias: punho esquerdo", 0, 0, {
    "1": None, "2": "SEL_ALTO", "3": "SW_SETA_D", "4": "SW_SETA_E", "5": "ACC_F", "6": "SW_BUZINA"})
comp("J11", "Connector_Generic:Conn_01x04", "Mini-Fit Jr. 4 vias: punho direito", 0, 0, {
    "1": "ACC_F", "2": "FREIO_D", "3": "GND", "4": "CDI_CORTE"})
comp("J13", "Connector_Generic:Conn_01x02", "Mini-Fit Jr. 2 vias: seta dianteira esquerda", 0, 0, {"1": "SETA_E", "2": ""})
comp("J14", "Connector_Generic:Conn_01x02", "Mini-Fit Jr. 2 vias: seta dianteira direita", 0, 0, {"1": "SETA_D", "2": ""})
comp("J12", "Connector_Generic:Conn_01x05", "Micro-Fit 3.0 6 vias (4 usadas): rabicho do conector M12 da rede CAN", 0, 0, {
    "1": "CAN_MALHA", "2": None, "3": "CAN_GND", "4": "CAN_H", "5": "CAN_L"})
comp("R180", "Device:R", "0Ω", 0, 0, {"1": "CAN_GND", "2": "GND"})
comp("C180", "Device:C", "100nF", 0, 0, {"1": "CAN_MALHA", "2": "GND"})        # malha aterrada só na traseira (aqui só em RF)
# ------------------------------------------------------------------ alimentação (FRENTE_12V vem do Wire Guard U23 da caixa traseira, depois da ignição)
comp("D9", "Device:D_TVS", "SMBJ33A", 0, 0, {"1": "FRENTE_12V", "2": "GND"})            # transientes da linha
comp("D1", "Device:D", "1N4007", 0, 0, {"1": "+12F", "2": "FRENTE_12V"})
comp("D3", "Device:D_TVS", "SMBJ18A", 0, 0, {"1": "+12F", "2": "GND"})
comp("C1", "Device:C_Polarized", "220µF 50V SMD automotivo", 0, 0, {"1": "+12F", "2": "GND"})
comp("C2", "Device:C_Polarized", "220µF 50V SMD automotivo", 0, 0, {"1": "+12F", "2": "GND"})
comp("FB1", "Device:FerriteBead", "Ferrite 2A", 0, 0, {"1": "+12F", "2": "BUCK_IN"})
comp("C88", "Device:C", "10µF 50V", 0, 0, {"1": "BUCK_IN", "2": "GND"})
ORIG.fonte5v()
comp("C87", "Device:C", "47µF 10V", 0, 0, {"1": "+5V", "2": "GND"})
comp("C21", "Device:C", "100nF", 0, 0, {"1": "+3V3", "2": "GND"})
comp("#FLG04", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "+5V"})
comp("#FLG05", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "BUCK_IN"})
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
# ACC_F: alimentação dos punhos e do painel; sempre ligada (divisor no +12F), funciona como fusível eletrônico
profet("U8", "BTS7008-1EPP", "FRENTE_12V", "ACC_F", "U8_IN", "U8_DEN", None, "R119", "C85")
comp("R120", "Device:R", "10k", 0, 0, {"1": "+12F", "2": "U8_IN"})
comp("R121", "Device:R", "4.7k", 0, 0, {"1": "U8_IN", "2": "GND"})
comp("R122", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U8_DEN"})
# ------------------------------------------------------------------ comandos dos punhos (o contato liga o ACC_F na entrada)
ORIG.entrada(("R140", "R141", "R142", "R143", "Q50"), "SEL_ALTO", "ENT_ALTO", "ACC_F", False)
ORIG.entrada(("R144", "R145", "R146", "R147", "Q51"), "FREIO_D", "ENT_FREIO_D", "ACC_F", False)
ORIG.entrada(("R148", "R149", "R150", "R151", "Q52"), "SW_SETA_E", "ENT_SETA_E", "ACC_F", False)
ORIG.entrada(("R152", "R153", "R154", "R155", "Q53"), "SW_SETA_D", "ENT_SETA_D", "ACC_F", False)
ORIG.entrada(("R156", "R157", "R158", "R159", "Q54"), "SW_BUZINA", "ENT_BUZINA", "ACC_F", False)   # a buzina fica no quadro: aviso pela rede
ENTRADAS, ENTRADAS_EQUIVALENTES = ORIG.agrupar_entradas(range(140, 160, 4))
# ------------------------------------------------------------------ luzes do painel por um 74HC595 (3 pinos do ESP32)
comp("U9", "74xx:74HC595", "74HC595", 0, 0, {"16": "+3V3", "8": "GND", "14": "SR_DADOS", "11": "SR_CLK", "12": "SR_LATCH",
                                         "13": "GND", "10": "+3V3", "9": None, "15": "RES_CTL", "1": "OLEO_G", "2": "NEUTRO_G",
                                         "3": "ALERTA_G", "4": None, "5": None, "6": None, "7": None})
comp("C90", "Device:C", "100nF", 0, 0, {"1": "+3V3", "2": "GND"})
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
# luz de alerta vermelha (lado negativo; o + vem do ACC_F no conector X_ALERTA): falhas vindas das duas caixas
comp("Q33", "Transistor_FET:AO3400A", "AO3400", 0, 0, {"1": "ALERTA_G", "2": "GND", "3": "IND_ALERTA"})
comp("R50", "Device:R", "100k", 0, 0, {"1": "ALERTA_G", "2": "GND"})
# ------------------------------------------------------------------ medições e rede CAN
comp("R71", "Device:R", "100k", 0, 0, {"1": "+12F", "2": "ADC_VBAT_F"})   # depois do D1 (~0,7 V abaixo da linha)
comp("R72", "Device:R", "18k", 0, 0, {"1": "ADC_VBAT_F", "2": "GND"})
comp("C71", "Device:C", "100nF", 0, 0, {"1": "ADC_VBAT_F", "2": "GND"})
comp("R130", "Device:Thermistor_NTC", "NTC 10k B3950", 0, 0, {"1": "TEMP_CAIXA", "2": "GND"})
comp("R131", "Device:R", "4.7k", 0, 0, {"1": "+3V3", "2": "TEMP_CAIXA"})
comp("C92", "Device:C", "100nF", 0, 0, {"1": "TEMP_CAIXA", "2": "GND"})
ORIG.can("U11", "C150", "C151", "R160", "R161", "C152", "D11")
_ESP = {"GPIO1": "SETA_SENSE", "GPIO2": "ADC_VBAT_F", "GPIO4": "TEMP_CAIXA", "GPIO5": "ENT_ALTO", "GPIO6": "ENT_SETA_E",
        "GPIO7": "ENT_SETA_D", "GPIO8": "ENT_FREIO_D", "GPIO9": "ENT_BUZINA", "GPIO10": "SETA_E_CTL", "GPIO11": "SETA_D_CTL",
        "GPIO12": "ALTO_CTL", "GPIO13": "BAIXO_CTL", "GPIO14": "POSICAO_CTL", "GPIO15": "CAN_TX", "GPIO16": "CAN_RX",
        "GPIO17": "SR_DADOS", "GPIO18": "SR_CLK", "GPIO21": "SR_LATCH"}
ORIG.esp32(_ESP)

NOTA = ("Caixa da frente (versão com rede CAN, ver REDE-CAN.md), atrás do farol. Alimentação FRENTE_12V pelo Wire Guard U23 da caixa traseira, "
        "depois da ignição; ESP32 pelo mesmo conjunto de proteção da traseira (D1, TVS, ferrite, buck). "
        "Chaves automotivas Infineon BTS7008-1EPP: U3 farol baixo, U4 farol alto, U5 posição, U6/U7 setas dianteiras, U8 ACC_F "
        "(punhos e painel), com RGND 47 Ω e CVS 100 nF conforme datasheet. "
        "Farol à prova de falha: U3 liga pelo próprio 12 V; o ESP32 (BAIXO_CTL, Q43) desliga para a luz de posição (motor parado, informado pela rede) "
        "ou quando o seletor está no alto. ACC_F também liga sozinho: punhos e painel continuam alimentados mesmo com o ESP32 parado. "
        "Setas: o ESP32 pisca U6/U7 conforme o comando do punho e manda cada troca pela rede para a traseira; DEN ligado ao IN, "
        "o IS das duas divide R117 (lâmpada queimada). Indicadores de seta, farol alto e posição ficam nas mesmas saídas das lâmpadas. "
        "Comandos dos punhos: o contato liga o ACC_F na entrada; 3,3 kΩ de limpeza do contato, divisor 10k/10k e 2N7002 (aguenta os transientes da linha). "
        "Painel: um 74HC595 (3 pinos, U9) comanda as luzes de reserva (Q41/Q42, lado positivo), óleo (Q31), neutro (Q32), "
        "e a luz de alerta vermelha (Q33) (lado negativo); "
        "os estados vêm da caixa traseira pela rede. O mostrador de combustível e a buzina ficam no quadro (aba do tanque) e são da caixa traseira; "
        "o botão da buzina é uma entrada daqui (Q54), enviada pela rede. "
        "Rede CAN: U11 TJA1051T/3, terminação 2 × 60,4 Ω + 4,7 nF, protetor D11. "
        "Conectores: Molex Mini-Fit Jr. de ângulo reto com trava nas bordas esquerda e direita da placa: J4 (chicote do painel), "
        "J5 (tronco: FRENTE_12V, terra, corta-corrente), J12 (rabicho do M12 de painel da rede CAN; malha no terra só por C180), "
        "e os cabos do farol (J7, J8), das setas dianteiras (J13, J14) e dos punhos (J9, J10, J11), ligados por rabichos que passam pelo prensa-cabo e preservam os conectores externos. "
        "O corta-corrente (J11 -> J5) só atravessa a placa. ESP32: módulo ESP32-S3-WROOM-1U (antena externa por U.FL) na borda de cima; USB-C de gravação J221 (vertical).")
PENDENCIAS = [
    "Caixa atrás do farol (gira com o guidão): vedação, fixação contra vibração e folga na articulação do tronco (FRENTE_12V, GND, CDI_CORTE) e do cabo CAN.",
    "Firmware: pisca das setas, farol (motor rodando pela rede), painel pelo 74HC595, botão da buzina pela rede, comportamento com a rede perdida (REDE-CAN.md).",
    "U2: módulo ESP32-S3-WROOM-1U soldado pela JLCPCB; gravação por um cabo USB-C comum no J221 (vertical), que também alimenta a placa; depois pelo Bluetooth. Antena externa: cabinho U.FL até um conector SMA na parede da caixa de alumínio.",
]
BLOCOS = [(25.4, 30.48, 76.2, 271.78, "Conectores (J7–J11, J13, J14: rabichos de farol, punhos e setas)"), (83.82, 241.3, 190.5, 269.24, "Terra e malha do cabo CAN"), (83.82, 30.48, 190.5, 83.82, "Alimentação"),
          (83.82, 88.9, 190.5, 127.0, "Rede CAN (até a caixa traseira)"), (83.82, 132.08, 190.5, 236.22, "Comandos dos punhos (inclui o botão da buzina)"),
          (198.12, 30.48, 266.7, 220.98, "Painel (74HC595: luzes de reserva, óleo e neutro)"),
          (271.78, 71.12, 325.12, 236.22, "ESP32, tensão e temperatura da caixa"), (332.74, 30.48, 424.18, 144.78, "ESP32-S3: 3,3 V e USB-C de gravação"),
          (431.8, 30.48, 556.26, 360.68, "Chaves automotivas (PROFET+2): farol baixo/alto, posição, setas, ACC_F"),
          (25.4, 279.4, 190.5, 335.28, "Interligação entre os andares (barra de pinos embaixo, soquete em cima)")]


def desenhar(globais):
    D = pd.Desenho(ORIG, globais)
    E = D.etiqueta
    # conectores
    y = 50.8
    for ref, n in (("J4", 12), ("J5", 3), ("J12", 5), ("J7", 3), ("J8", 2), ("J13", 2), ("J14", 2), ("J9", 3), ("J10", 6), ("J11", 4)):
        D.por(ref, "1", 45.72, y)
        for p in range(1, n + 1):
            if D.c[ref]["pinos"][str(p)]:
                E(f"{ref}.{p}", 5.08)
            else:
                D.nc(f"{ref}.{p}")
        y += 2.54 * (n + 3)
    pd.em_linha(D, ("R180", "C180"), 93.98, 251.46)
    pd.interligacao(D, (45.72, 289.56), (139.7, 289.56))
    # alimentação
    pd.em_linha(D, ("D9", "D1", "D3", "C1", "C2", "FB1", "C88", "C87", "C21"), 93.98, 45.72)
    pd.ci(D, "U1", "5", 101.6, 60.96)
    pd.em_linha(D, ("R66", "C65", "L1", "D21"), 139.7, 63.5)
    # rede CAN
    pd.can(D, "U11", "C150", "C151", "R160", "R161", "C152", "D11", 101.6, 101.6)
    # comandos dos punhos
    pd.entradas(D, ENTRADAS, 93.98, 142.24)
    # painel: 74HC595 em cadeia, reserva (P-MOSFET), óleo e neutro
    pd.ci(D, "U9", "14", 213.36, 50.8)
    pd.em_linha(D, ("C90", "R41", "R45", "R44", "R42"), 205.74, 152.4)
    pd.em_linha(D, ("R48", "R49", "R50"), 205.74, 175.26)
    for i, q in enumerate(("Q41", "Q42", "Q31", "Q32", "Q33")):
        D.por(q, "1", 233.68 + 15.24 * (i % 2), 177.8 + 20.32 * (i // 2))
        for pn in ("1", "2", "3"):
            E(f"{q}.{pn}", 2.54)
    # ESP32 e medições
    pd.ci(D, "U2", "3", 289.56, 96.52)
    pd.gravacao(D, 337.82, 40.64)
    pd.em_linha(D, ("R71", "R72", "C71", "R130", "R131"), 279.4, 175.26)
    pd.em_linha(D, ("C92",), 279.4, 198.12)
    pd.em_linha(D, ("R78", "D22"), 289.56, 210.82)          # LED de status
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
                if rede_de.get((c["ref"], p)) != (rede or None):      # "" = pino livre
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
        (4, [[("CHICOTE", 16, ["J4", "J12", "J10", "J5", "J11"])], [("CHICOTE D", 16, ["J7", "J9", "J8", "J13", "J14"])]]),
        (22, [[("FAROL", 30, chave("U3", ["R100", "C80", "R105", "R106", "R110", "Q43", "R46", "R47", "U4", "R101", "C81", "R107", "R111"]))],
              [("POSIÇÃO", 30, chave("U5", ["R102", "C82", "R109", "R112"])),
               ("ACC_F", 30, chave("U8", ["R119", "C85", "R120", "R121", "R122"]))],
              [("SETAS", 30, ["U6", "U7", "R103", "C83", "R113", "R114", "R104", "C84", "R115", "R116", "R117", "R118", "D8"])]]),
        (88, [[("ESP32", 60, ["U2", "C62", "R60", "C63", "U20", "C60", "C61", "J20", "R61", "R62", "D20", "U21", "C21", "R78", "D22", "R71", "R72", "C71", "R130", "R131", "C92"])],
              [("CAN", 30, ["U11", "C150", "C151", "R160", "R161", "C152", "D11", "R180", "C180"]),
               ("COMANDOS", 30, ENTRADAS)],
              [("PAINEL", 30, ["U9", "C90", "Q41", "Q42", "R41", "R42", "R44", "R45", "Q31", "Q32", "R48", "R49",
                               "Q33", "R50"])],
              [("FONTE 5 V", 60, ["U1", "R66", "C65", "L1", "D21", "D1", "D3", "D9", "C1", "C2", "FB1", "C88", "C87"])]]),
    ]


def placa():
    import gerar_pcb
    return gerar_pcb.Placa("frente", PASTA, FRENTE, RAIZ, F_PCB, blocos, ("J5", "2"), "Caixa da frente",
                           principal=["FRENTE_12V"],
                           potencia=["FAROL_ALTO", "FAROL_BAIXO", "POSICAO", "SETA_E", "SETA_D", "ACC_F"],   # +12F só alimenta o buck e a luz de reserva (< 0,5 A)
                           folha_nome=FOLHA, sch=os.path.join(AQUI, g.PROJETO + ".kicad_sch"), radio=True,
                           folha_arq=ARQ,   # o Bluetooth fica nesta caixa
                           chanfro=3.0)     # cantos livres dos pinos de rosca da tampa da 1590BB2 (96 × 78 numa caixa de 87 por dentro)


import gerar_pcb as _gp  # noqa: E402
# a fonte de 5 V sobe para o andar de cima; o diodo de entrada (D1) e o supressor de surto (D9) ficam embaixo, junto da
# entrada de 12 V: só o +12F (já protegido por D1, baixa corrente) passa pela interligação
ORIG.sobem = {r for _, col in _blocos() for linha in col for t, _, rs in linha if t == "FONTE 5 V" for r in rs} - {"D1", "D9"}
if _gp.ANDARES == 2:
    _gp.interligar(ORIG, _blocos)
FRENTE = g.Tabela(dict(c, ref=N(c["ref"])) for c in ORIG)
FRENTE.sobem = {N(r) for r in ORIG.sobem}   # tabela do projeto (placa, verificação, fabricação)
_REF = re.compile(r"\b(U|Q|R|D|C)(\d+)\b")
NOTA = _REF.sub(lambda m: N(m.group(0)), NOTA)
PENDENCIAS = [_REF.sub(lambda m: N(m.group(0)), p) for p in PENDENCIAS]
