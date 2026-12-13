#!/usr/bin/env python3
"""Testes automáticos do comportamento da caixa traseira (placa simples), do ponto de vista do piloto.

O circuito simulado é o da tabela que gera o KiCad (kicad/gerar_kicad.py, lista PCB): cada resistor, capacitor,
diodo e transistor entra com o valor e as ligações de lá, então um valor errado ou um fio trocado no esquema aparece
aqui. Os chips entram como modelos de comportamento:
  - PROFET+2 (BTS7008/7040): entrada IN com grampo de ~7 V; o teste confere a TENSÃO NO IN contra a folha de dados
    (ligado só se ≥ 2,0 V, desligado só se ≤ 0,8 V; no meio é falha), e a saída liga a BAT+ com a carga real.
  - LM393: comparador de coletor aberto, solto sem alimentação.
  - NE555: biestável pelos limites de 1/3 e 2/3 da alimentação, com reset.
  - 78L05: 5 V a partir de ~6,7 V na entrada, sem absorver corrente.
Em volta fica a moto: bateria, chave de ignição (AUX -> CHAVE), punhos com o comum no ACC, estator, termômetro,
sensor de combustível, lâmpadas e o mostrador. Cada teste descreve a especificação que confere.

    ./ferramentas.sh python3 simulacao/testes_comportamento.py            (todos)
    ./ferramentas.sh python3 simulacao/testes_comportamento.py farol setas (só os que têm esses nomes)

Sai com código 1 se algum falhar. Também roda no gerar.py, logo depois da verificação da netlist.
"""
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "kicad"))
import gerar_kicad as g  # noqa: E402

IN_ALTO, IN_BAIXO = 2.0, 0.8          # PROFET+2: nível alto mínimo e baixo máximo garantidos na entrada IN
NTC_B, NTC_R100 = 5000, 2.2           # termômetro medido: ~127 Ω a 13 °C, ~2,2 Ω a 100 °C
# mostrador de combustível (ZMFJH 52 mm) na faixa americana 240 Ω vazio / 33 Ω cheio; como ele mede por dentro não se
# sabe (2026-12-13): três modelos de fonte (tensão em aberto, resistência interna), do mais fraco ao mais forte
FAIXA_MOSTRADOR = (240, 33)
MOSTRADORES = [(5.0, 470.0), (12.0, 2200.0), (8.0, 120.0)]
CARGAS = {"FAROL_BAIXO": 4.4, "FAROL_ALTO": 4.4, "SETA_E": 7.0, "SETA_D": 7.0, "ACC": 9.0, "LUZ_FREIO": 7.0,
          "BUZINA": 3.0, "COOLER": 4.4}   # Ω a 12,6 V (lâmpadas, buzina, ventoinha; ver correntes.py)
ENTRADAS = {"baixo": "BAIXO_IN", "alto": "ALTO_IN", "seta_e": "SETA_E_IN", "seta_d": "SETA_D_IN",
            "freio": "FREIO_IN", "buzina": "BUZ_IN", "ventoinha": "FAN_IN", "acc": "ACC_IN"}
GND_CHIP = {"BAIXO_IN": "U1_GND", "ALTO_IN": "U1_GND", "SETA_E_IN": "U2_GND", "SETA_D_IN": "U2_GND",
            "FREIO_IN": "U3_GND", "BUZ_IN": "U3_GND", "FAN_IN": "U4_GND", "ACC_IN": "U4_GND"}


# ------------------------------------------------------------------------------------------- netlist da placa
def no(rede):
    if rede in ("GND", None):
        return "0"
    return "n_" + re.sub(r"[^A-Za-z0-9_]", lambda m: {"+": "p", "-": "m"}.get(m.group(0), "_"), rede)


def valor(txt):
    """'2.2k' -> 2200, '0Ω' -> 1e-3, '22µF 25V' -> 22e-6, '1M' -> 1e6."""
    v = txt.split()[0].replace("Ω", "").replace("µ", "u")
    m = re.fullmatch(r"([\d.]+)\s*([kKMmunp]?)F?", v)
    if not m:
        raise ValueError(f"valor não entendido: {txt}")
    x = float(m.group(1)) * {"": 1, "k": 1e3, "K": 1e3, "M": 1e6, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12}[m.group(2)]
    return x if x else 1e-3


MODELOS = """
.model dbat54 D(IS=1e-7 RS=1 N=1.05 BV=30 IBV=1e-6 CJO=10p)
.model dss56 D(IS=5e-6 RS=0.02 N=1.1 BV=60 CJO=300p)
.model d4148 D(IS=2.5e-9 RS=0.6 N=1.9 BV=100 IBV=1e-7 CJO=2p)
.model db5819 D(IS=3e-6 RS=0.05 N=1.05 BV=45 IBV=1e-3 CJO=100p)
.model dz8v2 D(IS=1e-12 RS=15 N=1.2 BV=8.2 IBV=1e-5)
.model dz27 D(IS=1e-12 RS=2 N=1.2 BV=27 IBV=1e-3)
.model dtvs D(IS=1e-12 RS=1.7 N=1.2 BV=40 IBV=1e-3)   ; SMBJ36A: 40 V no início, 58,1 V com 10,3 A
.model dcorpo D(IS=1e-12 RS=0.05 N=1.2)
.model n2n7002 NMOS(LEVEL=1 VTO={vth7002} KP=0.25)
.model nao3400 NMOS(LEVEL=1 VTO={vth3400} KP=15)
.model pao3401 PMOS(LEVEL=1 VTO=-0.9 KP=8)
.model psi2319 PMOS(LEVEL=1 VTO=-1.6 KP=6)
.model nbss138 NMOS(LEVEL=1 VTO={vth138} KP=0.5)
.model swprofet SW(VT=1.4 VH=0.05 RON={ron} ROFF=1e8)
.model swcmp SW(VT=0.5 VH=0.01 RON=60 ROFF=1e9)
.model sw555 SW(VT=0.5 VH=0.1666667 RON=10 ROFF=1e9)
.model swrst SW(VT=0.5 VH=0.01 RON=10 ROFF=1e9)
.model swamb SW(VT=0.5 VH=0.01 RON=0.05 ROFF=1e9)

.subckt lm393h out inm inp vcc gnd
* saída de coletor aberto: condutância de até 1/60 Ω quando inm > inp (transição suave de ~0,1 mV, sem degrau)
Bctl c gnd V = 0.5 * (1 + tanh((V(inm,gnd) - V(inp,gnd) - {ofs393}) * 2e4)) * 0.5 * (1 + tanh((V(vcc,gnd) - 2.5) * 10))
Bout out gnd I = V(out,gnd) * (V(c,gnd) / 60 + 1e-9)
* corrente de polarização das entradas (PNP: sai do pino), só com o chip alimentado; 0 nos testes nominais
Bib1 gnd inm I = {ib393} * 0.5 * (1 + tanh((V(vcc,gnd) - 2.5) * 10))
Bib2 gnd inp I = {ib393} * 0.5 * (1 + tanh((V(vcc,gnd) - 2.5) * 10))
.ends

.subckt ne555 gnd trig out rst cv thr dis vcc
Bq q gnd V = V(thr,gnd) / max(V(vcc,gnd), 0.5)
Bp p gnd V = (V(rst,gnd) < 0.7)
Sdis dis gnd q gnd sw555
Sdr dis gnd p gnd swrst
Rout vcc out 50
Sout out gnd q gnd sw555
Sor out gnd p gnd swrst
Rcv cv gnd 10k
Rtrig trig gnd 1e9
.ends

.subckt opamp out inp inm vcc gnd
* amplificador rail-to-rail (TLV333): ganho ~1e5 no meio (tanh, sem cantos), polo de ~350 Hz, saída de 0 ao VCC com ~50 Ω
Ba a gnd V = V(vcc,gnd) * 0.5 * (1 + tanh(4e4 * (V(inp,gnd) - V(inm,gnd))))
Ra a b 1k
Ca b gnd 450n
Eo o gnd b gnd 1
Ro o out 50
Co out gnd 100p
.ends

.subckt tl431 k a ref
* referência em paralelo: puxa corrente de K para A quando REF passa de {vref431}
Bk k a I = 1e-5 + max(0, V(ref,a) - {vref431}) * 20
Rref ref a 1e9
Ck k a 1n
.ends

.subckt l78l05 in gnd out
Bv o gnd V = max(0, min({v5}, V(in,gnd) - 1.7))
Ro o out 0.5
Rq in gnd 2k
.ends
"""


def placa(tab, variantes):
    """Linhas SPICE da placa a partir da tabela PCB; variantes: {"RV1": posição 0–1, "C21": fator, "sem": {refs}}."""
    linhas, nc = [], [0]

    def p(rede):
        if rede is None:
            nc[0] += 1
            return f"nc{nc[0]}"
        return no(rede)

    for c in tab:
        ref, lib, pinos = c["ref"], c["lib"], c["pinos"]
        if ref in variantes.get("sem", ()):
            continue
        if lib == "Device:R":
            linhas.append(f"R{ref} {p(pinos['1'])} {p(pinos['2'])} {valor(c['valor']):g}")
        elif lib == "Device:C":
            f = variantes.get(ref, 1.0)
            linhas.append(f"C{ref} {p(pinos['1'])} {p(pinos['2'])} {valor(c['valor']) * f:g}")
        elif lib == "Device:Polyfuse" and c["valor"].startswith("0.1A"):
            # 1206L010 (0,1 A hold, 0,25 A trip, ≤ 1 s a 0,5 A): aquece com I²R (τ ~3 s) e, acima do limite, a resistência
            # sobe até a potência que o mantém quente (autorregulado, como o PTC real)
            a_, b_, th, r0 = p(pinos["1"]), p(pinos["2"]), f"th_{ref}", variantes.get(ref, c.get("r_ptc", 3.0))
            rr = f"({r0:g} + 1e5 / (1 + exp(-40 * (V({th}) - 1))))"
            linhas += [f"B{ref} {a_} {b_} I = V({a_},{b_}) / {rr}", f"B{ref}t 0 {th} I = V({a_},{b_}) * V({a_},{b_}) / {rr}",
                       f"C{ref}t {th} 0 0.54", f"R{ref}t {th} 0 5.33"]
        elif lib == "Device:Polyfuse":
            linhas.append(f"R{ref} {p(pinos['1'])} {p(pinos['2'])} 0.7")
        elif lib in ("Device:D_Schottky", "Device:D_Zener", "Device:D_TVS", "Device:D"):
            mod = {"BAT54": "dbat54", "SS56": "dss56", "MMSZ5254B": "dz27", "SMBJ36A": "dtvs", "1N4148W": "d4148",
                   "B5819W": "db5819", "BZT52C8V2": "dz8v2"}[c["valor"]]
            linhas.append(f"D{ref} {p(pinos['2'])} {p(pinos['1'])} {mod}")      # pino 1 = catodo
        elif lib.startswith("Transistor_FET:"):
            d, gt, s = p(pinos["3"]), p(pinos["1"]), p(pinos["2"])
            if "AO3401" in lib or "Si2319" in lib:
                linhas += [f"M{ref} {d} {gt} {s} {s} {'pao3401' if 'AO3401' in lib else 'psi2319'}", f"D{ref}c {d} {s} dcorpo"]
            else:
                mod = "nao3400" if "AO3400" in lib else "nbss138" if "BSS138" in lib else "n2n7002"
                linhas += [f"M{ref} {d} {gt} {s} {s} {mod}", f"D{ref}c {s} {d} dcorpo"]
        elif lib == "Device:R_Potentiometer_Trim":
            tot, pos = valor(c["valor"]), variantes.get(ref, 0.5)
            linhas += [f"R{ref}a {p(pinos['1'])} {p(pinos['2'])} {max(tot * pos, 1e-3):g}",
                       f"R{ref}b {p(pinos['2'])} {p(pinos['3'])} {max(tot * (1 - pos), 1e-3):g}"]
        elif lib == "Agrale:LM393":
            linhas += [f"X{ref}a {p(pinos['1'])} {p(pinos['2'])} {p(pinos['3'])} {p(pinos['8'])} 0 lm393h",
                       f"X{ref}b {p(pinos['7'])} {p(pinos['6'])} {p(pinos['5'])} {p(pinos['8'])} 0 lm393h"]
        elif lib == "Comparator:LMV331":        # mesma saída de coletor aberto do LM393
            linhas.append(f"X{ref} {p(pinos['4'])} {p(pinos['3'])} {p(pinos['1'])} {p(pinos['5'])} 0 lm393h")
        elif lib == "Amplifier_Operational:MCP6001-OT":
            linhas.append(f"X{ref} {p(pinos['1'])} {p(pinos['3'])} {p(pinos['4'])} {p(pinos['5'])} 0 opamp")
        elif lib == "Reference_Voltage:TL431DBZ":
            linhas.append(f"X{ref} {p(pinos['1'])} {p(pinos['3'])} {p(pinos['2'])} tl431")
        elif lib == "Timer:NE555D":
            ordem = [pinos[k] for k in ("1", "2", "3", "4", "5", "6", "7", "8")]
            linhas.append(f"X{ref} " + " ".join(p(x) for x in ordem) + " ne555")
        elif lib == "Regulator_Linear:L78L05_SOT89":
            linhas.append(f"X{ref} {p(pinos['3'])} {p(pinos['2'])} {p(pinos['1'])} l78l05")
        elif lib.startswith("Agrale:BTS70"):
            ron = 0.008 if "7008" in lib else 0.019
            vs, gnd = p(pinos["15"]), p(pinos["1"])
            for k, (pin_in, pin_out) in enumerate(((pinos["2"], g.OUT0[0]), (pinos["6"], g.OUT1[0]))):
                i, o = p(pin_in), p(pinos[pin_out])
                linhas += [f"R{ref}i{k} {i} {gnd} 200k",                            # puxa a entrada para baixo
                           f"D{ref}i{k} {i} {ref}g{k} dcorpo", f"V{ref}i{k} {ref}g{k} {gnd} 6.3",   # grampo de ~7 V
                           f"S{ref}o{k} {vs} {o} {i} {gnd} swprofet{k}{ref}",
                           f".model swprofet{k}{ref} SW(VT=1.4 VH=0.05 RON={ron} ROFF=1e8)"]
        elif lib.startswith(("Connector_Generic:", "power:")):
            continue
        else:
            raise ValueError(f"{ref}: sem modelo para {lib}")
    redes = sorted({x for c in tab for x in c["pinos"].values() if x and x != "GND"})
    linhas += [f"Rfuga_{i} {no(r)} 0 1e9" for i, r in enumerate(redes)]   # nenhum nó fica sem caminho DC
    return linhas


# ------------------------------------------------------------------------------------------- moto em volta
def pwl(pontos):
    """[(t, v), ...] -> 'PWL(...)'; mantém o último valor."""
    return "PWL(" + " ".join(f"{t:g} {v:g}" for t, v in pontos) + ")"


def degrau(*intervalos, fim=1e5):
    """Intervalos (t_liga, t_desliga) de um comando -> pontos PWL 0/1 com bordas de 1 ms."""
    pts = [(0, 0)]
    for a, b in intervalos:
        pts += [(a, 0), (a + 1e-3, 1), (b, 1), (b + 1e-3, 0)]
    return pts + [(fim, 0)]


class Cena:
    """Uma situação da moto: bateria, chave, comandos, motor, temperatura, combustível e o tempo de simulação."""

    def __init__(self, nome, t_fim, passo=None, vbat=12.6, chave=(), motor=(), temp=None, combustivel=150.0,
                 comandos=None, variantes=None, params=None, estator_hz=60, estator_v=15.0, tabela=None, bateria=None,
                 extras=(), mostrador=None):
        self.mostrador = mostrador or MOSTRADORES[0]
        self.nome, self.t_fim, self.passo = nome, t_fim, passo or t_fim / 2000
        self.vbat = vbat if isinstance(vbat, list) else [(0, vbat), (1e5, vbat)]
        self.chave, self.motor, self.comandos = chave, motor, comandos or {}
        self.temp = temp if isinstance(temp, list) else [(0, temp if temp is not None else 60), (1e5, temp if temp is not None else 60)]
        self.combustivel, self.variantes = combustivel, variantes or {}
        self.params = {"vth7002": 1.6, "vth3400": 1.05, "ofs393": 0.0, "ron": 0.01, "v5": 5.0, "ib393": 0.0,
                       "vth138": 1.2, "vref431": 2.495} | (params or {})
        # tabela: lista PCB alternativa (Monte Carlo); bateria: linhas no lugar de Vbat/Rbat; extras: falhas e geradores
        self.tabela, self.bateria, self.extras = tabela, bateria, list(extras)
        self.estator_hz, self.estator_v = estator_hz, estator_v

    def _teto(self):
        """Pico da fase do estator: fixo, ou "bateria" = o retificador segura a fase na bateria + 0,7 V (até 15 V)."""
        return "min(15, V(n_BATp) + 0.7)" if self.estator_v == "bateria" else f"{self.estator_v:g}"

    def netlist(self, vetores, saida):
        L = [f"* {self.nome}", ".param " + " ".join(f"{k}={v:g}" for k, v in self.params.items()), MODELOS]
        L += placa(self.tabela or g.PCB, self.variantes)
        L += self.bateria or [f"Vbat bat 0 {pwl(self.vbat)}", "Rbat bat n_BATp 0.02"]
        L += self.extras
        L += [f"Vchave kchave 0 {pwl(degrau(*self.chave))}", "Schave n_AUX n_CHAVE kchave 0 swamb"]
        # punhos: comum no ACC (o pisca-alerta, se houver, é alimentado pelo AUX)
        for rede, inter in self.comandos.items():
            orig = "n_AUX" if rede == "SW_ALERTA" else "n_ACC"
            L += [f"Vk_{rede} k_{rede} 0 {pwl(degrau(*inter))}", f"Sk_{rede} {orig} {no(rede)} k_{rede} 0 swamb"]
        # cargas nas saídas das chaves
        L += [f"Rcarga_{r} {no(r)} 0 {v * (1 if r != 'ACC' else 1):g}" for r, v in CARGAS.items()]
        # luz de alerta (LED 12 V do ACC ao IND_ALERTA) e lâmpada da reserva (RESERVA ao terra)
        L += ["Rled n_ACC led 1k", "Dled led n_IND_ALERTA dcorpo", "Rreserva n_RESERVA 0 85"]
        # mostrador eletrônico (alimentado pelo ACC): mede a resistência entre MOST_SIG e a massa com a própria fonte
        # (tensão em aberto vg atrás de rg); a placa não sabe quanto ele manda
        vg, rg = self.mostrador
        L += [f"Bmostg most_g 0 V = min({vg:g}, max(0, V(n_ACC) - 1))", f"Rmostg most_g n_MOST_SIG {rg:g}"]
        # termômetro (temperatura em °C num nó auxiliar) e sensor de combustível
        L += [f"Vtemp ktemp 0 {pwl(self.temp)}",
              f"Bntc n_NTC n_NTC_RET I = V(n_NTC,n_NTC_RET) / ({NTC_R100} * exp({NTC_B} * (1/(V(ktemp)+273.15) - 1/373.15)))",
              ]
        if isinstance(self.combustivel, list):      # sensor variando no tempo (pontos (t, Ω))
            L += [f"Vkcomb kcomb 0 {pwl(self.combustivel)}", "Bcomb n_COMB_SENS n_COMB_RET I = V(n_COMB_SENS,n_COMB_RET) / max(V(kcomb), 1e-3)"]
        else:
            L += [f"Rcomb n_COMB_SENS n_COMB_RET {max(self.combustivel, 1e-3):g}"]
        # estator: fase com o regulador shunt (−0,7 a 15 V) só com o motor girando
        L += [f"Vmotor kmotor 0 {pwl(degrau(*self.motor))}",
              f"Best est 0 V = V(kmotor) * max(-0.7, min({self._teto()}, 40 * sin(2 * 3.14159265 * {self.estator_hz:g} * time)))",
              "Rest est n_ESTATOR_A 1"]
        L += [".options method=gear reltol=1e-3 abstol=1e-9 itl4=200",
              f".tran {self.passo:g} {self.t_fim:g} 0 {self.passo:g} uic",
              ".control", "set filetype=ascii", "run", f"wrdata {saida} " + " ".join(vetores), "quit", ".endc", ".end"]
        return "\n".join(L)


def simular(cena, vetores):
    """Roda a cena e devolve (tempos, {vetor: valores})."""
    tmp = tempfile.mkdtemp(prefix="cena-")
    arq, out = os.path.join(tmp, "c.cir"), os.path.join(tmp, "out.txt")
    open(arq, "w").write(cena.netlist(vetores, out))
    r = subprocess.run(["ngspice", "-b", arq], capture_output=True, text=True, timeout=900)
    log = r.stdout + r.stderr
    if not os.path.exists(out) or "aborted" in log or "Timestep too small" in log:
        raise RuntimeError(f"ngspice falhou em '{cena.nome}':\n{log[-1500:]}")
    t, cols = [], {v: [] for v in vetores}
    for linha in open(out):
        x = linha.split()
        if len(x) < 2 * len(vetores):
            continue
        t.append(float(x[0]))
        for k, v in enumerate(vetores):
            cols[v].append(float(x[2 * k + 1]))
    return t, cols


# ------------------------------------------------------------------------------------------- leitura dos resultados
def v_in(nome):
    """Vetor da entrada de uma chave (tensão entre IN e o GND do chip)."""
    rede = ENTRADAS.get(nome, nome)
    return f"v({no(rede)},{no(GND_CHIP[rede])})"


def amostra(t, ys, instante):
    for k, tk in enumerate(t):
        if tk >= instante:
            return ys[k]
    return ys[-1]


def janela(t, ys, a, b):
    return [y for tk, y in zip(t, ys) if a <= tk <= b]


def estado(v):
    """Estado da entrada de uma PROFET pela tensão: 1, 0 ou None (fora da faixa garantida)."""
    return 1 if v >= IN_ALTO else 0 if v <= IN_BAIXO else None


def bordas(t, ys, limiar=IN_ALTO, a=0, b=1e9):
    """Instantes em que ys cruza o limiar subindo, entre a e b."""
    out = []
    for k in range(1, len(t)):
        if a <= t[k] <= b and ys[k - 1] < limiar <= ys[k]:
            out.append(t[k])
    return out


def descidas(t, ys, limiar=IN_BAIXO, a=0, b=1e9):
    out = []
    for k in range(1, len(t)):
        if a <= t[k] <= b and ys[k - 1] > limiar >= ys[k]:
            out.append(t[k])
    return out


def temp_em(cena, instante):
    pts = cena.temp
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t0 <= instante <= t1:
            return v0 + (v1 - v0) * (instante - t0) / max(t1 - t0, 1e-9)
    return pts[-1][1]


# ------------------------------------------------------------------------------------------- testes
TESTES = []


def teste(nome, especificacao):
    def reg(f):
        TESTES.append((nome, especificacao, f))
        return f
    return reg


class Falha(AssertionError):
    pass


def conferir(cond, msg):
    if not cond:
        raise Falha(msg)


def todos_em(t, ys, a, b, esperado, quem):
    for tk, y in zip(t, ys):
        if a <= tk <= b and estado(y) != esperado:
            raise Falha(f"{quem}: em t = {tk:.3f} s a entrada está em {y:.2f} V (esperado "
                        f"{'≥ 2,0 V' if esperado else '≤ 0,8 V'})")


@teste("chave_desligada", "Chave desligada: nenhuma saída liga (nem com os comandos do punho), sem consumo novo da placa")
def t_chave_desligada():
    cmd = {k: [(0.5, 2.5)] for k in ("SEL_ALTO", "SW_SETA_E", "SW_SETA_D", "SW_BUZINA", "FREIO_D")}
    c = Cena("chave desligada", 3, chave=(), motor=[(0.5, 3)], comandos=cmd)
    vet = [v_in(n) for n in ENTRADAS] + ["i(Vbat)", "v(n_FAN_V)"]
    t, y = simular(c, vet)
    for n in ENTRADAS:
        todos_em(t, y[v_in(n)], 0.2, 3, 0, n)
    i = -amostra(t, y["i(Vbat)"], 2.9)
    conferir(i < 5e-6, f"consumo da placa com a chave desligada: {i * 1e6:.1f} µA (limite 5 µA, fora as PROFET dormindo)")
    return f"consumo {i * 1e6:.2f} µA; FAN_V {amostra(t, y['v(n_FAN_V)'], 2.9):.2f} V"


@teste("chave_ligada_motor_parado", "Chave ligada, motor parado: posição/lanterna/placa/painel (ACC) acesos; farol baixo e alto "
       "apagados, mesmo com o seletor no alto; de 9 a 16 V de bateria")
def t_chave_motor_parado():
    res = []
    for vb in (9.0, 12.6, 16.0):
        c = Cena(f"motor parado {vb} V", 3, vbat=vb, chave=[(0.1, 3)], comandos={"SEL_ALTO": [(1.5, 2.5)]})
        t, y = simular(c, [v_in("acc"), v_in("baixo"), v_in("alto"), "v(n_ACC)"])
        todos_em(t, y[v_in("acc")], 0.3, 3, 1, f"ACC a {vb} V")
        todos_em(t, y[v_in("baixo")], 0.3, 3, 0, f"farol baixo a {vb} V")
        todos_em(t, y[v_in("alto")], 0.3, 3, 0, f"farol alto a {vb} V")
        acc = amostra(t, y["v(n_ACC)"], 2)
        conferir(acc > vb - 0.5, f"ACC com {acc:.2f} V a {vb} V de bateria")
        res.append(f"{vb:g} V: ACC_IN {amostra(t, y[v_in('acc')], 2):.1f} V")
    return "; ".join(res)


@teste("farol_com_motor", "Motor girando: farol baixo acende em até 0,5 s; o seletor troca para o alto (baixo apaga) e volta; "
       "o motor morre e o farol apaga em até 1 s; de 11,5 a 16 V e de 40 a 300 Hz no estator (fase até a bateria + 0,7 V, "
       "no máximo 15 V); na partida (bateria a 9,5 V, fase até 10,2 V, 20 Hz) o farol fica apagado")
def t_farol():
    res = []
    c = Cena("farol na partida", 3, passo=1e-3, vbat=9.5, chave=[(0.1, 3)], motor=[(1.0, 3)], estator_hz=20, estator_v=10.2)
    t, y = simular(c, [v_in("baixo")])
    todos_em(t, y[v_in("baixo")], 0.3, 3, 0, "farol baixo na partida")
    res.append("partida: apagado")
    for vb, hz in ((11.5, 40), (12.6, 60), (14.4, 300), (16.0, 100)):
        c = Cena(f"farol {vb} V {hz} Hz", 6, passo=min(2e-4, 0.05 / hz), vbat=vb, chave=[(0.1, 6)], motor=[(1.0, 4.5)],
                 comandos={"SEL_ALTO": [(2.5, 3.5)]}, estator_hz=hz, estator_v=min(15.0, vb + 0.7))
        t, y = simular(c, [v_in("baixo"), v_in("alto")])
        vb_, va = y[v_in("baixo")], y[v_in("alto")]
        todos_em(t, vb_, 0.3, 0.99, 0, "farol baixo antes da partida")
        sobe = bordas(t, vb_, a=1.0, b=2.0)
        conferir(sobe and sobe[0] - 1.0 <= 0.5, f"farol baixo não acendeu em 0,5 s ({vb} V, {hz} Hz): {sobe}")
        todos_em(t, vb_, sobe[0] + 0.05, 2.49, 1, "farol baixo com o motor girando")
        todos_em(t, va, 2.6, 3.49, 1, "farol alto com o seletor")
        todos_em(t, vb_, 2.6, 3.49, 0, "farol baixo com o alto ligado")
        todos_em(t, vb_, 3.6, 4.49, 1, "farol baixo depois de voltar do alto")
        cai = descidas(t, vb_, a=4.5, b=6)
        conferir(cai and cai[0] - 4.5 <= 1.0, f"farol não apagou em 1 s depois do motor parar ({vb} V): {cai}")
        todos_em(t, vb_, cai[0] + 0.05, 6, 0, "farol depois do motor parar")
        res.append(f"{vb:g} V/{hz} Hz: acende em {(sobe[0] - 1) * 1e3:.0f} ms, apaga em {(cai[0] - 4.5) * 1e3:.0f} ms")
    return "; ".join(res)


def piscadas(t, ys, a, b):
    sobe, cai = bordas(t, ys, a=a, b=b), descidas(t, ys, a=a, b=b)
    return sobe, cai


@teste("setas", "Seta: primeira piscada imediata (≤ 50 ms), 80–100 piscadas por minuto, aceso 40–60 % do ciclo; o outro lado "
       "fica apagado; soltar apaga em ≤ 0,1 s")
def t_setas():
    res = []
    for lado, outro, rede in (("seta_e", "seta_d", "SW_SETA_E"), ("seta_d", "seta_e", "SW_SETA_D")):
        c = Cena(f"{lado}", 6.5, passo=1e-3, chave=[(0.1, 6.5)], comandos={rede: [(1.0, 6.0)]})
        t, y = simular(c, [v_in(lado), v_in(outro)])
        ys = y[v_in(lado)]
        todos_em(t, y[v_in(outro)], 0.3, 6.5, 0, f"{outro} com a {lado} ligada")
        todos_em(t, ys, 0.3, 0.99, 0, f"{lado} antes do comando")
        sobe, cai = piscadas(t, ys, 0.99, 6.0)
        conferir(sobe and sobe[0] - 1.0 <= 0.05, f"{lado}: primeira piscada em {(sobe[0] - 1) * 1e3 if sobe else -1:.0f} ms")
        periodos = [b - a for a, b in zip(sobe, sobe[1:])]
        conferir(len(periodos) >= 4, f"{lado}: só {len(sobe)} piscadas em 5 s")
        ppm = 60 / (sum(periodos[1:]) / len(periodos[1:]))
        conferir(80 <= ppm <= 100, f"{lado}: {ppm:.0f} piscadas por minuto")
        acesos = [c_ - s for s, c_ in zip(sobe[1:], [x for x in cai if x > sobe[1]])]
        duty = (sum(acesos) / len(acesos)) / (60 / ppm)
        conferir(0.40 <= duty <= 0.60, f"{lado}: aceso {duty:.0%} do ciclo")
        todos_em(t, ys, 6.1, 6.5, 0, f"{lado} depois de soltar")
        res.append(f"{lado}: 1ª em {(sobe[0] - 1) * 1e3:.0f} ms, {ppm:.0f}/min, {duty:.0%} aceso")
    return "; ".join(res)


@teste("pisca_alerta", "Pisca-alerta (entrada J2.13, interruptor alimentado pelo AUX): as duas setas piscam juntas, também com a "
       "chave desligada")
def t_alerta():
    res = []
    for chave in ((), [(0.1, 5)]):
        c = Cena("alerta", 5, passo=1e-3, chave=chave, comandos={"SW_ALERTA": [(1.0, 4.5)]})
        t, y = simular(c, [v_in("seta_e"), v_in("seta_d")])
        e, d = bordas(t, y[v_in("seta_e")], a=1, b=4.5), bordas(t, y[v_in("seta_d")], a=1, b=4.5)
        conferir(len(e) >= 4 and len(d) >= 4, f"alerta {'com' if chave else 'sem'} chave: {len(e)}/{len(d)} piscadas")
        conferir(all(abs(a - b) < 0.02 for a, b in zip(e, d)), "as duas setas não piscam juntas")
        conferir(e[0] - 1 <= 0.05, f"primeira piscada do alerta em {(e[0] - 1) * 1e3:.0f} ms")
        res.append(f"{'com' if chave else 'sem'} chave: {len(e)} piscadas em 3,5 s")
    return "; ".join(res)


@teste("freio_buzina", "Manete do freio acende a luz de freio e o botão toca a buzina enquanto apertados, só com a chave ligada")
def t_freio_buzina():
    c = Cena("freio e buzina", 4, chave=[(0.1, 4)], comandos={"FREIO_D": [(1, 2)], "SW_BUZINA": [(2.5, 3.5)]})
    t, y = simular(c, [v_in("freio"), v_in("buzina")])
    todos_em(t, y[v_in("freio")], 0.3, 0.99, 0, "freio solto")
    todos_em(t, y[v_in("freio")], 1.01, 2.0, 1, "freio apertado")
    todos_em(t, y[v_in("freio")], 2.05, 4, 0, "freio solto")
    todos_em(t, y[v_in("buzina")], 0.3, 2.49, 0, "buzina solta")
    todos_em(t, y[v_in("buzina")], 2.51, 3.5, 1, "buzina apertada")
    todos_em(t, y[v_in("buzina")], 3.55, 4, 0, "buzina solta")
    return "ok"


def limites_temperatura(variantes=None, params=None, t0=40.0):
    """Sobe a temperatura de 78 a 120 °C e desce até 78; devolve (liga, desliga, alerta acende, alerta apaga) em °C."""
    perfil = [(0, 78), (t0, 78), (t0 + 150, 120), (t0 + 300, 78)]
    c = Cena("rampa de temperatura", t0 + 300, passo=0.05, vbat=14.2, chave=[(0.1, 1e4)], temp=perfil,
             variantes=variantes, params=params)
    t, y = simular(c, [v_in("ventoinha"), "i(Vbat)", "v(n_ACC,n_IND_ALERTA)"])
    fan = y[v_in("ventoinha")]
    led = [v > 3 for v in y["v(n_ACC,n_IND_ALERTA)"]]   # LED aceso: mais de 3 V sobre ele e o resistor
    for k in range(1, len(t)):
        if t[k] > t0 and estado(fan[k]) is None and estado(fan[k - 1]) is None:
            raise Falha(f"entrada da ventoinha parada entre 0,8 e 2,0 V em t = {t[k]:.1f} s ({fan[k]:.2f} V)")
    liga = bordas(t, fan, a=t0, b=t0 + 150)
    desl = descidas(t, fan, a=t0 + 150, b=t0 + 300)
    al_on = [t[k] for k in range(1, len(t)) if t0 < t[k] <= t0 + 150 and led[k] and not led[k - 1]]
    al_off = [t[k] for k in range(1, len(t)) if t0 + 150 < t[k] and not led[k] and led[k - 1]]
    conferir(liga and desl and al_on and al_off, f"limites não encontrados: liga {liga} desliga {desl} alerta {al_on}/{al_off}")
    return tuple(temp_em(c, x[0]) for x in (liga, desl, al_on, al_off))


@teste("ventoinha_limites", "Ventoinha liga a 98 ± 2 °C e desliga a 93 ± 2 °C (histerese de 3 a 7 °C); luz de alerta acende a "
       "108 ± 2,5 °C (bateria carregando, sem outro motivo de alerta)")
def t_ventoinha():
    liga, desl, al, al_off = limites_temperatura()
    conferir(abs(liga - 98) <= 2, f"liga a {liga:.1f} °C")
    conferir(abs(desl - 93) <= 2, f"desliga a {desl:.1f} °C")
    conferir(3 <= liga - desl <= 7, f"histerese de {liga - desl:.1f} °C")
    conferir(abs(al - 108) <= 2.5, f"alerta a {al:.1f} °C")
    return f"liga {liga:.1f} °C, desliga {desl:.1f} °C, alerta {al:.1f} °C (apaga {al_off:.1f} °C)"


@teste("calibracao", "Trimpot RV1 calibra o sensor: nos extremos o ponto de ligar vai de ≤ 91 °C a ≥ 104 °C, e o alerta acompanha "
       "(fica 8–12 °C acima do ponto de ligar em qualquer posição)")
def t_calibracao():
    res = []
    for pos in (0.0, 1.0):
        liga, desl, al, _ = limites_temperatura(variantes={"RV1": pos})
        conferir(8 <= al - liga <= 12, f"RV1 em {pos:.0%}: alerta {al:.1f} °C, liga {liga:.1f} °C")
        res.append((pos, liga, al))
    conferir(res[0][1] <= 91, f"RV1 no mínimo: liga a {res[0][1]:.1f} °C")
    conferir(res[1][1] >= 104, f"RV1 no máximo: liga a {res[1][1]:.1f} °C")
    return "; ".join(f"RV1 {p:.0%}: liga {l:.1f} °C, alerta {a:.1f} °C" for p, l, a in res)


@teste("sensor_solto", "Sensor de temperatura solto ou em curto: ventoinha liga e a luz de alerta acende")
def t_sensor():
    res = []
    for nome, temp in (("solto", -60), ("em curto", 200)):
        c = Cena(f"sensor {nome}", 40, passo=0.05, vbat=14.2, chave=[(0.1, 40)], temp=temp)
        t, y = simular(c, [v_in("ventoinha"), "v(n_ACC,n_IND_ALERTA)"])
        conferir(estado(amostra(t, y[v_in("ventoinha")], 39)) == 1, f"ventoinha não liga com o sensor {nome}")
        conferir(amostra(t, y["v(n_ACC,n_IND_ALERTA)"], 39) > 3, f"alerta não acende com o sensor {nome}")
        res.append(f"{nome}: ventoinha e alerta ok")
    return "; ".join(res)


@teste("alerta_bateria", "Luz de alerta: acende ao ligar a chave com o motor parado (bateria em repouso, 12,4 V: teste da "
       "lâmpada) e fica acesa; apaga com 14,2 V (carregando); acende em até 20 s se a tensão passar de ~15,9 V (16,4 V) ou "
       "cair abaixo de ~12,9 V (12,4 V) com o motor girando; quedas de 2 s (marcha lenta) não acendem")
def t_bateria():
    res = []
    led_ = "v(n_ACC,n_IND_ALERTA)"
    c = Cena("bateria parada", 45, passo=0.05, vbat=12.4, chave=[(0.1, 45)], temp=60)
    t, y = simular(c, [led_])
    conferir(all(v > 3 for v in janela(t, y[led_], 0.5, 45)), "teste da lâmpada: alerta apagou com a bateria em repouso")
    res.append("12,4 V parada: acesa")
    for vb in (16.4, 12.4):
        c = Cena(f"bateria {vb} V", 100, passo=0.05, vbat=[(0, 14.2), (60, 14.2), (60.5, vb), (100, vb)],
                 chave=[(0.1, 100)], temp=60)
        t, y = simular(c, [led_])
        led = y[led_]
        conferir(all(v < 1 for v in janela(t, led, 40, 60)), "alerta aceso com 14,2 V")
        k = next((tk for tk, v in zip(t, led) if v > 3 and tk > 60), None)
        conferir(k is not None and k - 60 <= 20, f"alerta não acendeu em 20 s com {vb} V")
        conferir(all(v > 3 for v in janela(t, led, k + 1, 100)), f"alerta apagou com {vb} V")
        res.append(f"14,2 -> {vb:g} V: acende em {k - 60:.1f} s")
    c = Cena("queda curta", 100, passo=0.05, vbat=[(0, 14.2), (60, 14.2), (60.2, 11.8), (62, 11.8), (62.2, 14.2), (100, 14.2)],
             chave=[(0.1, 100)], temp=60)
    t, y = simular(c, [led_])
    conferir(all(v < 1 for v in janela(t, y[led_], 40, 100)), "queda de 2 s para 11,8 V acendeu o alerta")
    res.append("queda de 2 s a 11,8 V: apagada")
    return "; ".join(res)


@teste("chave_com_motor_morno", "Ligar a chave com o motor entre 93 e 98 °C não liga a ventoinha; acima de 98 °C liga")
def t_chave_morno():
    res = []
    for temp, esperado in ((95, 0), (100, 1)):
        c = Cena(f"chave a {temp} °C", 5, passo=1e-3, vbat=12.6, chave=[(0.5, 5)], temp=temp)
        t, y = simular(c, [v_in("ventoinha")])
        todos_em(t, y[v_in("ventoinha")], 0.6, 5, esperado, f"ventoinha ao ligar a chave a {temp} °C")
        res.append(f"{temp} °C: {'liga' if esperado else 'não liga'}")
    return "; ".join(res)


def pos_funcionamento(temp, variantes=None, params=None, t_chave=900, t_depois=700, extras=()):
    c = Cena("pós-funcionamento", t_chave + t_depois, passo=0.5, vbat=13.0, chave=[(0.1, t_chave)], temp=temp,
             variantes=variantes, params=params)
    vet = [v_in("ventoinha"), v_in("acc"), "v(n_FAN_V)", "i(Vbat)", "v(n_ACC,n_IND_ALERTA)"] + list(extras)
    return c, *simular(c, vet)


@teste("pos_funcionamento", "Depois de desligar a chave quente (101 °C): a ventoinha segue ligada e para no fim do tempo, entre "
       "2,5 e 8,5 min nos extremos (limiar do BSS138 de 0,8 a 1,5 V; capacitor de 60 a 100 % do nominal) e 3,5–6 min no "
       "típico; ACC e alerta apagados no intervalo; depois, FAN_V morta e consumo < 5 µA")
def t_pos():
    res = []
    for vth, fc, lim in ((1.2, 0.8, (3.5, 6)), (0.8, 1.0, (2.5, 8.5)), (1.5, 0.6, (2.5, 8.5))):
        c, t, y = pos_funcionamento(101, variantes={"C21": fc}, params={"vth138": vth})
        fan = y[v_in("ventoinha")]
        todos_em(t, fan, 905, 905 + 140, 1, "ventoinha logo depois de desligar a chave")
        todos_em(t, y[v_in("acc")], 902, 1600, 0, "ACC depois de desligar a chave")
        conferir(all(v < 1 for v in janela(t, y["v(n_ACC,n_IND_ALERTA)"], 902, 1600)), "luz de alerta acesa sem a chave")
        cai = descidas(t, fan, a=901)
        conferir(cai, "a ventoinha não parou depois de desligar a chave")
        dur = (cai[0] - 900) / 60
        conferir(lim[0] <= dur <= lim[1], f"pós-funcionamento de {dur:.1f} min (limiar {vth} V, C21 × {fc}; esperado {lim[0]}–{lim[1]})")
        fim = c.t_fim - 1
        i = -amostra(t, y["i(Vbat)"], fim)
        conferir(i < 5e-6, f"consumo depois do pós-funcionamento: {i * 1e6:.1f} µA")
        conferir(amostra(t, y["v(n_FAN_V)"], fim) < 0.5, "FAN_V ainda viva no fim")
        res.append(f"limiar {vth} V/C21 × {fc}: {dur:.1f} min, depois {i * 1e6:.2f} µA")
    return "; ".join(res)


@teste("pos_funcionamento_aquece", "Desligada abaixo de 98 °C, a temperatura sobe depois (calor parado): a ventoinha liga no "
       "intervalo e para ao esfriar a ~93 °C; desligada fria, a ventoinha não liga")
def t_pos_aquece():
    perfil = [(0, 95), (900, 95), (960, 101), (1060, 101), (1200, 90), (1600, 90)]
    c, t, y = pos_funcionamento(perfil)
    fan = y[v_in("ventoinha")]
    todos_em(t, fan, 902, 920, 0, "ventoinha a 95–97 °C depois da chave")
    sobe = bordas(t, fan, a=900)
    conferir(sobe, "ventoinha não ligou com o calor parado")
    cai = descidas(t, fan, a=sobe[0])
    conferir(cai, "ventoinha não desligou ao esfriar")
    tl, td = temp_em(c, sobe[0]), temp_em(c, cai[0])
    conferir(abs(tl - 98) <= 2 and abs(td - 93) <= 2.5, f"depois da chave liga a {tl:.1f} °C e desliga a {td:.1f} °C")
    for vth, fc in ((1.2, 0.8), (0.8, 1.0), (1.5, 0.6)):
        c2, t2, y2 = pos_funcionamento(70, variantes={"C21": fc}, params={"vth138": vth})
        todos_em(t2, y2[v_in("ventoinha")], 902, c2.t_fim, 0, f"ventoinha fria até o fim do intervalo (limiar {vth} V, C21 × {fc})")
    return f"liga a {tl:.1f} °C, desliga a {td:.1f} °C depois da chave; fria: não liga"


@teste("jumper_pos_funcionamento", "Sem o R105 (jumper tirado) a ventoinha desliga junto com a chave")
def t_jumper():
    c, t, y = pos_funcionamento(101, variantes={"sem": {"R105"}}, t_chave=300, t_depois=60)
    todos_em(t, y[v_in("ventoinha")], 290, 299, 1, "ventoinha quente com a chave")
    todos_em(t, y[v_in("ventoinha")], 301, 360, 0, "ventoinha depois da chave sem o jumper")
    return "ok"


def mostrador_ve(cena, t, y, instante):
    """Resistência que o mostrador mede (V/I no fio dele) e a posição do ponteiro na faixa 240–33 Ω (%)."""
    vg, vs = amostra(t, y["v(most_g)"], instante), amostra(t, y["v(n_MOST_SIG)"], instante)
    i = (vg - vs) / cena.mostrador[1]
    r = vs / i if i > 1e-9 else 1e9
    return r, (FAIXA_MOSTRADOR[0] - r) / (FAIXA_MOSTRADOR[0] - FAIXA_MOSTRADOR[1]) * 100


@teste("mostrador", "Mostrador (faixa 240–33 Ω) contínuo: tanque cheio ≥ 93 %, vazio ≤ 8 %, sempre caindo quando o sensor sobe e "
       "a até 5 % da reta ideal, com três modelos de mostrador (5 V/470 Ω, 12 V/2,2 kΩ, 8 V/120 Ω)")
def t_mostrador():
    pontos = [0, 24, 48, 71, 95, 119, 143, 166, 190]

    def um(arg):
        mod, rs = arg
        c = Cena(f"combustível {rs} Ω", 6, passo=0.02, vbat=13.0, chave=[(0.1, 6)], combustivel=rs, mostrador=mod)
        t, y = simular(c, ["v(n_MOST_SIG)", "v(most_g)"])
        return mod, rs, mostrador_ve(c, t, y, 5.5)[1]
    with ThreadPoolExecutor(4) as ex:
        tudo = list(ex.map(um, [(m, rs) for m in MOSTRADORES for rs in pontos]))
    saida = []
    for mod in MOSTRADORES:
        lei = sorted((rs, p) for m, rs, p in tudo if m == mod)
        conferir(lei[0][1] >= 93, f"mostrador {mod}: tanque cheio marca {lei[0][1]:.1f} %")
        conferir(lei[-1][1] <= 8, f"mostrador {mod}: tanque vazio marca {lei[-1][1]:.1f} %")
        for (r1, p1), (r2, p2) in zip(lei, lei[1:]):
            conferir(p2 < p1, f"mostrador {mod}: sobe de {p1:.1f} para {p2:.1f} % com o sensor de {r1} para {r2} Ω")
        for rs, p in lei:
            ideal = 100 * (1 - rs / 190)
            conferir(abs(p - ideal) <= 5 + 0.5, f"mostrador {mod}: sensor {rs} Ω marca {p:.1f} % (ideal {ideal:.0f} %)")
        saida.append(f"{mod[0]:g} V/{mod[1]:g} Ω: " + ", ".join(f"{p:.0f}" for _, p in lei) + " %")
    return "; ".join(saida)


@teste("reserva", "Luz de reserva acende com o sensor ≥ ~157 Ω (≤ ~17 %) ou solto, fica apagada com ≤ 120 Ω (≥ 37 %), seja qual "
       "for a corrente do mostrador; acesa, só apaga abaixo de ~121 Ω (combustível balançando não pisca a luz)")
def t_reserva():
    res = []
    casos = [(rs, aceso, m) for m in MOSTRADORES for rs, aceso in ((165, True), (190, True), (1e7, True), (120, False), (40, False))]

    def um(arg):
        rs, aceso, mod = arg
        c = Cena(f"reserva {rs:g} Ω", 8, passo=0.02, vbat=13.0, chave=[(0.1, 8)], combustivel=rs, mostrador=mod)
        t, y = simular(c, ["v(n_RESERVA)"])
        return rs, aceso, mod, amostra(t, y["v(n_RESERVA)"], 7.5)
    with ThreadPoolExecutor(4) as ex:
        for rs, aceso, mod, v in ex.map(um, casos):
            conferir((v > 8) == aceso, f"mostrador {mod}, sensor {rs:g} Ω: lâmpada com {v:.1f} V (esperado {'acesa' if aceso else 'apagada'})")
    # histerese: acende a 190 Ω e continua acesa ao voltar para 135 Ω; apaga a 100 Ω (abastecido)
    for rs2, aceso in ((135, True), (100, False)):
        c = Cena("reserva volta", 16, passo=0.02, vbat=13.0, chave=[(0.1, 16)],
                 combustivel=[(0, 190), (8, 190), (8.5, rs2), (16, rs2)])
        t, y = simular(c, ["v(n_RESERVA)"])
        v = amostra(t, y["v(n_RESERVA)"], 15.5)
        conferir((v > 8) == aceso, f"reserva acesa e o sensor volta para {rs2} Ω: lâmpada com {v:.1f} V")
    res.append("165/190 Ω e sensor solto acesa, 120/40 Ω apagada (3 mostradores); acesa continua a 135 Ω e apaga a 100 Ω")
    return "; ".join(res)


@teste("partida_bateria_baixa", "Na partida (bateria a 8 V) o ACC continua ligado e o farol apagado")
def t_partida():
    c = Cena("partida", 2, vbat=[(0, 12.6), (0.8, 12.6), (0.85, 8.0), (1.6, 8.0), (1.65, 12.6), (5, 12.6)],
             chave=[(0.1, 2)])
    t, y = simular(c, [v_in("acc"), v_in("baixo")])
    todos_em(t, y[v_in("acc")], 0.3, 2, 1, "ACC na partida")
    todos_em(t, y[v_in("baixo")], 0.3, 2, 0, "farol na partida")
    return f"ACC_IN a 8 V: {amostra(t, y[v_in('acc')], 1.2):.1f} V"


def main(filtros):
    sel = [x for x in TESTES if not filtros or any(f in x[0] for f in filtros)]
    ini = time.time()

    def rodar(item):
        nome, espec, f = item
        t0 = time.time()
        try:
            return nome, espec, True, f(), time.time() - t0
        except Falha as e:
            return nome, espec, False, str(e), time.time() - t0
        except Exception as e:   # erro do próprio teste ou do ngspice
            return nome, espec, False, f"erro: {type(e).__name__}: {e}", time.time() - t0
    with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 2) - 1))) as ex:
        resultados = list(ex.map(rodar, sel))
    falhas = 0
    for nome, espec, ok, msg, dt in resultados:
        falhas += not ok
        print(f"{'ok   ' if ok else 'FALHA'} {nome} ({dt:.0f} s): {msg}")
        if not ok:
            print(f"      especificação: {espec}")
    print(f"Testes de comportamento: {len(resultados) - falhas}/{len(resultados)} passaram em {time.time() - ini:.0f} s")
    return falhas == 0


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1:]) else 1)
