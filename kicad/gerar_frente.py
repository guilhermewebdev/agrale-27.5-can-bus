#!/usr/bin/env python3
"""Gera a folha Caixa da frente (PCB) do projeto KiCad "agrale" (junto com as folhas Chicote e Caixa traseira).
A placa da frente fica em kicad/frente/frente.kicad_pcb.

Versão simples (sem microcontrolador e sem rede): a caixa da frente fica atrás do farol e chaveia farol, posição,
setas dianteiras e ACC_F com lógica em hardware (seletor do punho e pisca NE555). A caixa traseira lê as setas, o freio
dianteiro e o botão da buzina pelo tronco e comanda as luzes do painel pelo chicote.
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


CONECTORES = ("J4", "J5", "J7", "J8", "J9", "J10", "J11", "J13", "J14")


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
    "1": "SETA_E", "2": "SETA_D", "3": "ACC_F", "4": None, "5": None, "6": None, "7": "FAROL_ALTO", "8": "POSICAO",
    "9": None, "10": None, "11": None, "12": None})
# tronco até o centro: alimentação, terra, corta-corrente, as setas dianteiras (alimentadas pela caixa traseira, que
# pisca as quatro), o comando das setas, o freio dianteiro e o botão da buzina (lidos lá); as luzes do painel vêm da
# traseira direto pelo chicote, sem passar por aqui
comp("J5", "Connector_Generic:Conn_01x09", "Mini-Fit Jr. 10 vias (9 usadas): tronco para o centro", 0, 0, {
    "1": "FRENTE_12V", "2": "GND", "3": "CDI_CORTE", "4": "SETA_E", "5": "SETA_D", "6": "FREIO_D", "7": "SW_BUZINA",
    "8": "SW_SETA_E", "9": "SW_SETA_D"})
# Farol, setas e punhos ligam à caixa por rabichos; o corta-corrente, o freio e a buzina só atravessam a placa.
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
# ------------------------------------------------------------------ alimentação (FRENTE_12V vem do Wire Guard U23 da caixa traseira, depois da ignição)
comp("D9", "Device:D_TVS", "SMBJ33A", 0, 0, {"1": "FRENTE_12V", "2": "GND"})            # transientes da linha
comp("D1", "Device:D", "1N4007", 0, 0, {"1": "+12F", "2": "FRENTE_12V"})                 # 12 V da lógica (divisores e pisca)
comp("D3", "Device:D_TVS", "SMBJ18A", 0, 0, {"1": "+12F", "2": "GND"})
comp("C1", "Device:C", "10µF 50V", 0, 0, {"1": "+12F", "2": "GND"})   # cerâmico: o NE555 tem C90 próprio; os picos ficam com D9/D3
comp("#FLG04", "power:PWR_FLAG", "PWR_FLAG", 0, 0, {"1": "+12F"})
# ------------------------------------------------------------------ chaves automotivas (PROFET+2 BTS7008-1EPP, VS = FRENTE_12V)
# Lógica em hardware, sem microcontrolador: cada entrada IN vem de um divisor 10k/4,7k (12 V -> ~3,8 V).
# farol baixo ligado por padrão (divisor no +12F); o seletor do punho no alto liga Q43, que apaga o baixo
profet("U3", "BTS7008-1EPP", "FRENTE_12V", "FAROL_BAIXO", "BAIXO_IN", "U3_DEN", None, "R100", "C80")
comp("R105", "Device:R", "10k", 0, 0, {"1": "+12F", "2": "BAIXO_IN"})
comp("R106", "Device:R", "4.7k", 0, 0, {"1": "BAIXO_IN", "2": "GND"})
comp("R110", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U3_DEN"})
comp("R46", "Device:R", "10k", 0, 0, {"1": "SEL_ALTO", "2": "BAIXO_G"})
comp("R47", "Device:R", "10k", 0, 0, {"1": "BAIXO_G", "2": "GND"})
comp("Q43", "Transistor_FET:2N7002", "2N7002", 0, 0, {"1": "BAIXO_G", "2": "GND", "3": "BAIXO_IN"})
# farol alto: o seletor do punho (12 V pelo ACC_F) liga direto pelo divisor
profet("U4", "BTS7008-1EPP", "FRENTE_12V", "FAROL_ALTO", "U4_IN", "U4_DEN", None, "R101", "C81")
comp("R107", "Device:R", "10k", 0, 0, {"1": "SEL_ALTO", "2": "U4_IN"})
comp("R108", "Device:R", "4.7k", 0, 0, {"1": "U4_IN", "2": "GND"})
comp("R111", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U4_DEN"})
comp("R140", "Device:R", "3.3k", 0, 0, {"1": "SEL_ALTO", "2": "GND"})          # limpeza do contato do seletor (~4 mA)
# luz de posição: sempre acesa com a ignição
profet("U5", "BTS7008-1EPP", "FRENTE_12V", "POSICAO", "U5_IN", "U5_DEN", None, "R102", "C82")
comp("R109", "Device:R", "10k", 0, 0, {"1": "+12F", "2": "U5_IN"})
comp("R123", "Device:R", "4.7k", 0, 0, {"1": "U5_IN", "2": "GND"})
comp("R112", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U5_DEN"})
# setas dianteiras: só atravessam a placa. O comando do punho (SW_SETA_E/D) vai pelo J5 até a caixa traseira, que
# pisca as quatro setas pelo mesmo NE555 e alimenta as dianteiras de volta pelo J5 (SETA_E/D -> J13/J14).
# ACC_F: alimentação dos punhos e do painel; sempre ligada (divisor no +12F), funciona como fusível eletrônico
profet("U8", "BTS7008-1EPP", "FRENTE_12V", "ACC_F", "U8_IN", "U8_DEN", None, "R119", "C85")
comp("R120", "Device:R", "10k", 0, 0, {"1": "+12F", "2": "U8_IN"})
comp("R121", "Device:R", "4.7k", 0, 0, {"1": "U8_IN", "2": "GND"})
comp("R122", "Device:R", "4.7k", 0, 0, {"1": "GND", "2": "U8_DEN"})
ENTRADAS, ENTRADAS_EQUIVALENTES = [], {}

NOTA = ("Caixa da frente simples (sem microcontrolador e sem rede), atrás do farol. Alimentação FRENTE_12V pelo Wire Guard U23 da caixa traseira, "
        "depois da ignição; TVS D9 na linha, D1/D3/C1 para o 12 V da lógica (+12F). "
        "Chaves automotivas Infineon BTS7008-1EPP: U3 farol baixo, U4 farol alto, U5 posição, U8 ACC_F "
        "(punhos e painel), com RGND 47 Ω e CVS 100 nF conforme datasheet; cada IN vem de um divisor 10k/4,7k (12 V -> ~3,8 V). "
        "Farol: o baixo liga pelo próprio 12 V; o seletor do punho no alto liga U4 e, por Q43, apaga o baixo. Posição e ACC_F ligam sozinhos com a ignição. "
        "Setas: comando e lâmpadas só atravessam a placa; a caixa traseira pisca as quatro (mesmo NE555, por hardware) e alimenta as dianteiras pelo J5. "
        "O contato do seletor do farol tem 3,3 kΩ de limpeza (~4 mA). "
        "A caixa traseira lê o comando das setas, o freio dianteiro e o botão da buzina pelo tronco (J5) e comanda as luzes do painel "
        "(reserva, óleo, neutro e alerta) direto pelo chicote. "
        "Conectores: Molex Mini-Fit Jr. de ângulo reto com trava nas bordas da placa: J4 (chicote do painel), "
        "J5 (tronco: FRENTE_12V, terra, corta-corrente, setas e comando delas, freio e buzina), os cabos do farol (J7, J8), das setas dianteiras (J13, J14) "
        "e dos punhos (J9, J10, J11), ligados por rabichos que passam pelo prensa-cabo e preservam os conectores externos. "
        "O corta-corrente (J11 -> J5), as setas, o freio dianteiro e a buzina só atravessam a placa.")
PENDENCIAS = [
    "Caixa atrás do farol (gira com o guidão): vedação, fixação contra vibração e folga na articulação do tronco (J5: 9 fios).",
]
BLOCOS = [(25.4, 30.48, 76.2, 271.78, "Conectores (J7–J11, J13, J14: rabichos de farol, punhos e setas)"),
          (83.82, 30.48, 190.5, 83.82, "Alimentação"),
          (83.82, 88.9, 190.5, 200.66, "Limpeza do contato do seletor"),
          (431.8, 30.48, 556.26, 360.68, "Chaves automotivas (PROFET+2): farol baixo/alto, posição, ACC_F")]


def desenhar(globais):
    D = pd.Desenho(ORIG, globais)
    E = D.etiqueta
    # conectores
    y = 50.8
    for ref, n in (("J4", 12), ("J5", 9), ("J7", 3), ("J8", 2), ("J13", 2), ("J14", 2), ("J9", 3), ("J10", 6), ("J11", 4)):
        D.por(ref, "1", 45.72, y)
        for p in range(1, n + 1):
            if D.c[ref]["pinos"][str(p)]:
                E(f"{ref}.{p}", 5.08)
            else:
                D.nc(f"{ref}.{p}")
        y += 2.54 * (n + 3)
    # alimentação
    pd.em_linha(D, ("D9", "D1", "D3", "C1"), 93.98, 45.72)
    # limpeza do contato do seletor do farol
    pd.em_linha(D, ("R140",), 93.98, 165.1)
    # chaves
    xc = 497.84
    for k, args in enumerate((("U3", "R105", "R106", "R110", "R100", "C80"),
                              ("U4", "R107", "R108", "R111", "R101", "C81"),
                              ("U5", "R109", "R123", "R112", "R102", "C82"),
                              ("U8", "R120", "R121", "R122", "R119", "C85"))):
        pd.chave(D, args[0], xc, 55.88 + 50.8 * k, *args[1:])
        if args[0] == "U3":                        # entrada também ligada ao Q43: etiqueta no nó
            E((xc - 12.7, 55.88 + 50.8 * k - 2.54), rede=D.c[args[0]]["pinos"]["2"], direcao=(0, -1))
    # farol baixo: o seletor no alto liga Q43, que puxa a entrada do baixo para zero
    y = 55.88 + 30.48
    D.por("R46", "1", 449.58, y, rot=90)
    E("R46.1")
    D.por("Q43", "1", 472.44, y)
    D.fio("R46.2", "Q43.1")
    D.por("R47", "1", 464.82, y + 5.08)
    D.fio((464.82, y), "R47.1", rede="BAIXO_G")
    E("R47.2"); E("Q43.2")
    E("Q43.3", direcao=(0, -1))
    D.por("#FLG04", "1", 510.54, 353.06)
    E("#FLG04.1", direcao=(0, 1))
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
    """Os conectores da placa (J4, J5, J7–J14) levam as mesmas redes que o chicote manda para esses pinos."""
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
        (4, [[("CHICOTE", 16, ["J4", "J10", "J5", "J11"])], [("CHICOTE D", 16, ["J7", "J9", "J8", "J13", "J14"])]]),
        (22, [[("FAROL", 30, chave("U3", ["R100", "C80", "R105", "R106", "R110", "Q43", "R46", "R47",
                                          "U4", "R101", "C81", "R107", "R108", "R111", "R140"]))],
              [("POSIÇÃO", 30, chave("U5", ["R102", "C82", "R109", "R123", "R112"])),
               ("ACC_F", 30, chave("U8", ["R119", "C85", "R120", "R121", "R122"]))],
              [("PROTEÇÃO", 30, ["D9", "D1", "D3", "C1"])]]),
    ]


def placa():
    import gerar_pcb
    return gerar_pcb.Placa("frente", PASTA, FRENTE, RAIZ, F_PCB, blocos, ("J5", "2"), "Caixa da frente",
                           principal=["FRENTE_12V"],
                           potencia=["FAROL_ALTO", "FAROL_BAIXO", "POSICAO", "SETA_E", "SETA_D", "ACC_F"],   # setas: só atravessam
                           folha_nome=FOLHA, sch=os.path.join(AQUI, g.PROJETO + ".kicad_sch"),
                           folha_arq=ARQ, um_andar=True)    # uma placa só, sem microcontrolador


import gerar_pcb as _gp  # noqa: E402
ORIG.sobem = set()                              # um andar só: nada sobe, sem interligação
FRENTE = g.Tabela(dict(c, ref=N(c["ref"])) for c in ORIG)
FRENTE.sobem = {N(r) for r in ORIG.sobem}   # tabela do projeto (placa, verificação, fabricação)
_REF = re.compile(r"\b(U|Q|R|D|C)(\d+)\b")
NOTA = _REF.sub(lambda m: N(m.group(0)), NOTA)
PENDENCIAS = [_REF.sub(lambda m: N(m.group(0)), p) for p in PENDENCIAS]
