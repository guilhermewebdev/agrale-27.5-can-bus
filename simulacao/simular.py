#!/usr/bin/env python3
"""Simulação (ngspice) dos circuitos analógicos das duas caixas, com os valores tirados das tabelas das placas
(kicad/gerar_kicad.py e kicad/gerar_frente.py): se um valor mudar lá, a simulação acompanha.

  1. Termômetro (NTC + amplificador U9) -> tensão no ADC do ESP32 de 0 a 130 °C
  2. Reserva da ventoinha (comparador U8 com histerese) -> temperatura em que a ventoinha liga e desliga sem ESP32
  3. Entradas de chave (punhos e sensores de neutro/óleo) -> tensão na porta do 2N7002, leitura do ESP32,
     corrente de limpeza do contato e resistência de contato tolerada
  4. Farol baixo ligado por padrão -> tensão na entrada da chave PROFET com a bateria de 6 a 33 V
  5. Sensor de combustível -> tensão no ADC de 0 a 190 Ω
  6. Tensão da bateria -> ADC de 8 a 18 V
  7. Escada do mostrador -> resistência vista pelo mostrador em cada degrau e potência nos resistores

Uso: ./ferramentas.sh python3 simulacao/simular.py   (gera simulacao/resultados/*.png e simulacao/RESULTADOS.md)
"""
import os
import re
import subprocess
import sys
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "kicad"))
import gerar_kicad as g  # noqa: E402
import gerar_frente as gf  # noqa: E402

SAIDA = os.path.join(AQUI, "resultados")
TRAS = {c["ref"]: c for c in g.PCB} | g.ENTRADAS_EQUIVALENTES
FRENTE = {c["ref"]: c for c in gf.ORIG} | gf.ENTRADAS_EQUIVALENTES          # numeração local da frente (sem a série 200)
NTC_B, NTC_R100 = 4984, 2.2                      # termômetro medido: B ≈ 4984, ~2,2 Ω a 100 °C
MEDIDAS_NTC = [(13, 140), (30, 41.5), (40, 12), (83, 4.3)]   # (°C, Ω) medidos; o de 40 °C fica fora da curva, mas a faixa que importa (80–110 °C) tem 83 e 100 °C
VTH_PROFET = 2.0                                 # nível alto mínimo garantido na entrada IN das PROFET+2
ADC_LIN = 2.45                                   # ADC do ESP32 (atenuação 11 dB): linear até ~2,45 V
CORES = ["#2b6cb0", "#c05621", "#2f855a", "#9b2c2c", "#6b46c1"]


def valor(tab, ref):
    """Valor em ohms/farads a partir do texto da tabela ("4.7k", "2k2", "1M", "0Ω", "23.7 1% 0.5W", "100nF")."""
    v = tab[ref]["valor"].split()[0].replace("Ω", "").replace("µ", "u")
    if v in ("0", ""):
        return 1e-3
    m = re.fullmatch(r"(\d+)([kKmMunp])(\d+)", v)              # 2k2
    if m:
        v = f"{m.group(1)}.{m.group(3)}{m.group(2)}"
    m = re.fullmatch(r"([\d.]+)\s*([kKMmunp]?)F?", v)
    mult = {"": 1, "k": 1e3, "K": 1e3, "M": 1e6, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12}[m.group(2)]
    return float(m.group(1)) * mult


def spice(netlist, vetores):
    """Roda o ngspice em lote e devolve {vetor: lista} (a primeira coluna é o eixo da varredura)."""
    tmp = tempfile.mkdtemp()
    arq, dados = os.path.join(tmp, "c.cir"), os.path.join(tmp, "out.txt")
    with open(arq, "w") as f:
        f.write(netlist.replace("@OUT@", dados).replace("@VEC@", " ".join(vetores)))
    r = subprocess.run(["ngspice", "-b", arq], capture_output=True, text=True)
    assert os.path.exists(dados), r.stdout[-2000:] + r.stderr[-2000:]
    linhas = [list(map(float, l.split())) for l in open(dados) if l.strip() and not l.startswith(" ")] or \
             [list(map(float, l.split())) for l in open(dados) if l.strip()]
    out = {"x": [l[0] for l in linhas]}
    for i, v in enumerate(vetores):
        out[v] = [l[2 * i + 1] for l in linhas]
    return out


def ntc_ohm(t):
    import math
    return NTC_R100 * math.exp(NTC_B * (1 / (t + 273.15) - 1 / 373.15))


B_NTC = f"I=V(ntc,ret)/({NTC_R100}*exp({NTC_B}*(1/(V(t)+273.15)-1/373.15)))"
OPAMP = "V=max(0.02, min(3.28, 1e5*(V(ntc)-V(fb))))"     # MCP6001: saída rail-to-rail em 3,3 V


def termometro():
    T = TRAS
    net = f"""* termometro
Vt t 0 DC 20
V33 v33 0 3.3
R1 v33 ntc {valor(T, 'R1')}
Bntc ntc ret {B_NTC}
Rret ret 0 {valor(T, 'R70') + 0.05}
Bop amp 0 {OPAMP}
R124 amp fb {valor(T, 'R124')}
R125 fb ret {valor(T, 'R125')}
R2 amp adc {valor(T, 'R2')}
Radc adc 0 1e9
R126 ntc raw {valor(T, 'R126')}
Rraw raw 0 1e9
.control
dc Vt 0 130 0.5
wrdata @OUT@ @VEC@
.endc
.end
"""
    r = spice(net, ["v(adc)", "v(raw)"])
    t, adc, raw = r["x"], r["v(adc)"], r["v(raw)"]
    em = lambda tt: adc[min(range(len(t)), key=lambda i: abs(t[i] - tt))]
    sens = (em(95) - em(105)) / 10 * 1000          # mV/°C perto de 100 °C
    fig, ax = plt.subplots(figsize=(8, 4.6))
    ax.plot(t, adc, color=CORES[0], lw=2, label="ADC_NTC (amplificado, GPIO1)")
    ax.plot(t, raw, color=CORES[1], lw=1.5, ls="--", label="NTC_RAW (direto, GPIO4)")
    ax.axhspan(0.15, ADC_LIN, color="#e6fffa", zorder=0, label="faixa linear do ADC (0,15–2,45 V)")
    for tt in (60, 100, 105):
        ax.axvline(tt, color="#999", lw=0.8, ls=":")
        ax.annotate(f"{tt} °C\n{em(tt):.2f} V", (tt, em(tt)), textcoords="offset points",
                    xytext={60: (6, 8), 100: (-38, 22), 105: (8, 22)}[tt], fontsize=8)
    ax.set(xlabel="Temperatura da água (°C)", ylabel="Tensão no ESP32 (V)", title="Termômetro: tensão no ADC (traseira)", ylim=(0, 3.4))
    ax.grid(alpha=0.3); ax.legend(fontsize=8, loc="upper right")
    fig.tight_layout(); fig.savefig(os.path.join(SAIDA, "1-termometro.png"), dpi=130); plt.close(fig)
    faixa = [tt for tt, v in zip(t, adc) if 0.15 <= v <= ADC_LIN]
    return dict(faixa=(min(faixa), max(faixa)), sens=sens, v60=em(60), v100=em(100), v105=em(105))


def comparador():
    T = TRAS
    net = f"""* reserva da ventoinha (U8) com histerese
Vt t 0 PWL(0 80 1 120 2 80)
V33 v33 0 3.3
V5 v5 0 5
R1 v33 ntc {valor(T, 'R1')}
Bntc ntc ret {B_NTC}
Rret ret 0 {valor(T, 'R70') + 0.05}
Bop amp 0 {OPAMP}
R124 amp fb {valor(T, 'R124')}
R125 fb ret {valor(T, 'R125')}
R2 amp adc {valor(T, 'R2')}
C3 adc ret {valor(T, "C3")}
R120 v33 ref {valor(T, 'R120')}
R121 ref 0 {valor(T, 'R121')}
R122 tout ref {valor(T, 'R122')}
R123 v5 tout {valor(T, 'R123')}
Bc cn 0 V=V(adc)-V(ref)
S1 tout 0 cn 0 comp
.model comp sw(vt=0 vh=0.0005 ron=20 roff=1e9)
D10 tout u6in dsch
.model dsch d(is=1e-6 n=1.05)
R113 u6in 0 {valor(T, 'R113')}
Rin u6in 0 100k
.control
tran 1m 2
wrdata @OUT@ @VEC@
.endc
.end
"""
    r = spice(net, ["v(t)", "v(u6in)", "v(adc)", "v(ref)"])
    temp, u6 = r["v(t)"], r["v(u6in)"]
    meio = len(temp) // 2
    liga = next(temp[i] for i in range(1, meio) if u6[i] >= VTH_PROFET > u6[i - 1])
    desliga = next(temp[i] for i in range(meio, len(temp)) if u6[i] < VTH_PROFET <= u6[i - 1])
    fig, ax = plt.subplots(figsize=(8, 4.6))
    ax.plot(temp[:meio], u6[:meio], color=CORES[3], lw=2, label="esquentando")
    ax.plot(temp[meio:], u6[meio:], color=CORES[0], lw=2, ls="--", label="esfriando")
    ax.axhline(VTH_PROFET, color="#999", ls=":", lw=1)
    ax.text(81, VTH_PROFET + 0.08, "limiar da entrada da PROFET (2 V)", fontsize=8, color="#666")
    ax.annotate(f"liga {liga:.1f} °C", (liga, VTH_PROFET), xytext=(liga - 12, 3.2), arrowprops=dict(arrowstyle="->"), fontsize=9)
    ax.annotate(f"desliga {desliga:.1f} °C", (desliga, VTH_PROFET), xytext=(desliga - 14, 0.8), arrowprops=dict(arrowstyle="->"), fontsize=9)
    ax.set(xlabel="Temperatura da água (°C)", ylabel="Entrada da chave da ventoinha U6 (V)",
           title="Ventoinha sem ESP32: comparador U8 (ESP32 com FAN_CTL em 0)", ylim=(-0.2, 4.5))
    ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(SAIDA, "2-ventoinha-reserva.png"), dpi=130); plt.close(fig)
    falhas = {}
    for nome, resistencia in (("aberto", 1e8), ("curto", 0.01)):
        rede = net.replace(f"Bntc ntc ret {B_NTC}", f"Rntc ntc ret {resistencia}")
        estado = spice(rede, ["v(u6in)", "v(ntc)"])
        falhas[nome] = (estado["v(u6in)"][-1], estado["v(ntc)"][-1])
    return dict(liga=liga, desliga=desliga, vmax=max(u6), falhas=falhas)


NMOS = ".model n7002 nmos level=1 vto={vto} kp=0.3"


def entradas():
    """Punho (contato liga 12 V na entrada; freio dianteiro lido na traseira pelo J15) e sensor de neutro/óleo (fecha para a massa)."""
    F, T = TRAS, TRAS
    res = {}
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.4))
    # (a) punho: tensão na linha de 0 a 35 V
    for vto, cor in ((1.0, CORES[2]), (2.5, CORES[3])):
        net = f"""* entrada de punho
Vin sw 0 DC 0
R140 sw 0 {valor(F, 'R156')}
R141 sw g {valor(F, 'R157')}
R142 g 0 {valor(F, 'R158')}
M1 gp g 0 0 n7002
V33 v33 0 3.3
R143 v33 gp {valor(F, 'R159')}
{NMOS.format(vto=vto)}
.control
dc Vin 0 35 0.05
wrdata @OUT@ @VEC@
.endc
.end
"""
        r = spice(net, ["v(g)", "v(gp)", "i(vin)"])
        x = r["x"]
        axs[0].plot(x, r["v(gp)"], color=cor, lw=2, label=f"leitura no ESP32 (Vth {vto} V)")
        lim = next(x[i] for i in range(len(x)) if r["v(gp)"][i] < 0.8)
        res[f"punho_limiar_{vto}"] = lim
    axs[0].plot(x, r["v(g)"], color="#555", lw=1.2, ls="--", label="porta do 2N7002")
    axs[0].axhline(20, color=CORES[3], ls=":", lw=1); axs[0].text(1, 20.4, "máx. da porta (20 V)", fontsize=8, color=CORES[3])
    for vv in (12, 14.5, 33):
        axs[0].axvline(vv, color="#bbb", ls=":", lw=0.8)
    axs[0].set(xlabel="Tensão no fio do punho (V)", ylabel="V", title="Punho: o contato liga o ACC_F na entrada", ylim=(-0.5, 21))
    axs[0].grid(alpha=0.3); axs[0].legend(fontsize=7)
    i_limpeza = 14.5 / (valor(F, "R156") * (valor(F, "R157") + valor(F, "R158")) / (valor(F, "R156") + valor(F, "R157") + valor(F, "R158")))
    res["punho_porta_33V"] = 33 * valor(F, "R158") / (valor(F, "R157") + valor(F, "R158"))
    res["punho_limpeza_mA"] = i_limpeza * 1000
    res["punho_pot_mW"] = 14.5 ** 2 / valor(F, "R156") * 1000
    # (b) sensor para a massa: resistência do contato (contato sujo/oxidado ou fuga para a massa com óleo/água)
    for vacc, cor in ((12.0, CORES[0]), (14.5, CORES[1])):
        net = f"""* sensor de neutro/oleo
Vr r 0 DC 1
Vacc acc 0 {vacc}
R140 acc s {valor(T, 'R140')}
Bc s 0 I=V(s)/V(r)
R141 s g {valor(T, 'R141')}
R142 g 0 {valor(T, 'R142')}
M1 gp g 0 0 n7002
V33 v33 0 3.3
R143 v33 gp {valor(T, 'R143')}
{NMOS.format(vto=2.5)}
.control
dc Vr 1 30000 10
wrdata @OUT@ @VEC@
.endc
.end
"""
        r = spice(net, ["v(gp)", "v(g)"])
        x = r["x"]
        axs[1].plot(x, r["v(gp)"], color=cor, lw=2, label=f"leitura no ESP32 (ACC {vacc} V)")
        res[f"sensor_contato_max_{vacc}"] = next(x[i] for i in range(len(x)) if r["v(gp)"][i] < 1.65)
    axs[1].set(xscale="log", xlabel="Resistência do contato do sensor (Ω)", ylabel="V",
               title="Neutro/óleo: o sensor fecha para a massa", ylim=(-0.2, 3.6))
    axs[1].axhline(1.65, color="#999", ls=":", lw=1); axs[1].text(2, 1.75, "limiar do ESP32 (~1,65 V)", fontsize=8, color="#666")
    axs[1].grid(alpha=0.3, which="both"); axs[1].legend(fontsize=7)
    res["sensor_limpeza_mA"] = 14.5 / valor(T, "R140") * 1000
    fig.tight_layout(); fig.savefig(os.path.join(SAIDA, "3-entradas.png"), dpi=130); plt.close(fig)
    return res


def farol_padrao():
    F = FRENTE
    net = f"""* farol baixo ligado por padrao (entrada da PROFET U3 da frente)
Vb b 0 DC 12
D1 b f12 d4007
.model d4007 d(is=5n n=1.9)
Rbuck f12 0 150
R105 f12 in {valor(F, 'R105')}
R106 in 0 {valor(F, 'R106')}
Rin in 0 100k
.control
dc Vb 4 33 0.05
wrdata @OUT@ @VEC@
.endc
.end
"""
    r = spice(net, ["v(in)"])
    x, vin = r["x"], r["v(in)"]
    liga = next(x[i] for i in range(len(x)) if vin[i] >= VTH_PROFET)
    em = lambda vv: vin[min(range(len(x)), key=lambda i: abs(x[i] - vv))]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(x, vin, color=CORES[0], lw=2, label="entrada IN da chave do farol baixo")
    ax.axhline(VTH_PROFET, color="#999", ls=":"); ax.text(4.3, 2.1, "liga acima de 2 V", fontsize=8, color="#666")
    ax.axhline(5.5, color=CORES[3], ls=":"); ax.text(4.3, 5.6, "cuidado acima de ~5,5 V (ver datasheet)", fontsize=8, color=CORES[3])
    for vv in (12, 14.5, 18, 33):
        ax.axvline(vv, color="#bbb", ls=":", lw=0.8)
        ax.annotate(f"{vv} V → {em(vv):.1f} V", (vv, em(vv)), textcoords="offset points", xytext=(4, -12), fontsize=8)
    ax.set(xlabel="Tensão da linha FRENTE_12V (V)", ylabel="V", title="Farol baixo à prova de falha: entrada da PROFET (sem ESP32)")
    ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(SAIDA, "4-farol-padrao.png"), dpi=130); plt.close(fig)
    return dict(liga=liga, v145=em(14.5), v18=em(18), v33=em(33))


def combustivel():
    T = TRAS
    net = f"""* sensor de combustivel 0-190 ohm
Vr r 0 DC 0
V33 v33 0 3.3
R20 v33 n {valor(T, 'R20')}
R22 n s {valor(T, 'R22')}
Bs s ret I=V(s,ret)/(V(r)+0.3)
R73 ret 0 {valor(T, 'R73') + 0.05}
R21 n adc {valor(T, 'R21')}
Radc adc 0 1e9
.control
dc Vr 0 190 1
wrdata @OUT@ @VEC@
.endc
.end
"""
    r = spice(net, ["v(adc)"])
    x, v = r["x"], r["v(adc)"]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(x, v, color=CORES[2], lw=2)
    ax.set(xlabel="Resistência do sensor (Ω) — montado invertido: 190 Ω vazio, 0 Ω cheio", ylabel="Tensão no ADC (V)",
           title="Sensor de combustível: tensão no ESP32 (GPIO2)")
    ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(os.path.join(SAIDA, "5-combustivel.png"), dpi=130); plt.close(fig)
    passo = (v[-1] - v[0]) / 190 * 1000
    return dict(v0=v[0], v190=v[-1], mv_por_ohm=passo, corrente_mA=3.3 / (valor(T, "R20") + valor(T, "R22")) * 1000)


def bateria():
    T = TRAS
    rt = valor(T, "R72") / (valor(T, "R71") + valor(T, "R72"))
    xs = [8 + 0.1 * i for i in range(101)]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(xs, [x * rt for x in xs], color=CORES[0], lw=2, label="traseira (ACC)")
    ax.axhline(ADC_LIN, color="#999", ls=":"); ax.text(8.2, ADC_LIN + 0.04, "fim da faixa linear do ADC", fontsize=8, color="#666")
    ax.set(xlabel="Tensão da bateria (V)", ylabel="Tensão no ADC (V)", title="Medição da tensão da bateria")
    ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(SAIDA, "6-bateria.png"), dpi=130); plt.close(fig)
    return dict(v145=14.5 * rt, vmax_linear=ADC_LIN / rt)


def mostrador():
    T = TRAS
    r = valor(T, "R30")
    degraus = [r * k for k in range(9)]            # FET k ligado: o mostrador vê k resistores; nenhum ligado = 8
    # mostrador eletrônico (mede a resistência com corrente própria); pior caso: fonte de 14,5 V por um resistor de 100–470 Ω
    linhas = []
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for rb, cor in ((100, CORES[3]), (220, CORES[1]), (470, CORES[0])):
        i = [14.5 / (rb + R) for R in degraus]
        p = [ii ** 2 * r for ii in i]             # potência em cada resistor em uso
        ax.plot(degraus, p, "o-", color=cor, lw=1.5, label=f"corrente do mostrador por {rb} Ω")
        linhas.append((rb, max(p), max(i)))
    ax.axhline(0.5, color="#999", ls=":"); ax.text(2, 0.52, "limite do resistor 2010 (0,5 W)", fontsize=8, color="#666")
    ax.set(xlabel="Resistência vista pelo mostrador (Ω)", ylabel="Potência por resistor (W)",
           title="Escada do mostrador: aquecimento dos resistores (pior caso do mostrador eletrônico)")
    ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(SAIDA, "7-mostrador.png"), dpi=130); plt.close(fig)
    return dict(degraus=degraus, linhas=linhas)


def estator():
    """Entrada do sinal do estator: fase A (tensão alternada) -> resistor do ramal 10k -> divisor 100k/100k com zener
    de 12 V -> 2N7002 -> GPIO8. Confere a porta protegida e os pulsos no ESP32 com a fase normal (carregando, ~15 V
    de pico) e sem carga (regulador aberto, dezenas de volts)."""
    T = TRAS
    res = {}
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.2), sharey=False)
    for k, (pico, f, titulo) in enumerate(((16, 300, "carregando (~16 V de pico)"), (80, 600, "regulador aberto (80 V de pico)"))):
        net = f"""* entrada do estator
Vf fase 0 SIN(0 {pico} {f})
Rramal fase s 10k
R200 s g {valor(T, 'R200')}
R201 g 0 {valor(T, 'R201')}
C200 g 0 {valor(T, 'C200')}
D12 0 g dz
.model dz d(bv=12 ibv=5m is=1e-12 n=1.5)
M1 gp g 0 0 n7002
V33 v33 0 3.3
R202 v33 gp {valor(T, 'R202')}
{NMOS.format(vto=2.5)}
.control
tran 5u {3 / f}
wrdata @OUT@ @VEC@
.endc
.end
"""
        r = spice(net, ["v(fase)", "v(g)", "v(gp)"])
        t = [x * 1000 for x in r["x"]]
        ax = axs[k]
        ax.plot(t, r["v(fase)"], color="#bbb", lw=1, label="fase do estator")
        ax.plot(t, r["v(g)"], color=CORES[1], lw=1.5, label="porta do 2N7002")
        ax.plot(t, r["v(gp)"], color=CORES[0], lw=2, label="GPIO8 (ESP32)")
        ax.set(xlabel="tempo (ms)", ylabel="V", title=titulo, ylim=(-pico * 1.1, pico * 1.1))
        ax.grid(alpha=0.3); ax.legend(fontsize=7, loc="lower right")
        gpio = r["v(gp)"]
        trocas = sum(1 for a, b in zip(gpio, gpio[1:]) if (a > 1.65) != (b > 1.65))
        res[pico] = dict(gmax=max(r["v(g)"]), gmin=min(r["v(g)"]), pulsos=trocas // 2, ciclos=3,
                         pot=pico ** 2 / (10e3 + valor(T, "R200")) / 2)
    fig.tight_layout(); fig.savefig(os.path.join(SAIDA, "9-estator.png"), dpi=130); plt.close(fig)
    return res


def sobretensao_linha():
    """Estima a tensão em BAT+ / FRENTE_12V na entrada dos PROFETs durante um pulso de fonte.

    Modelo estático de pior tolerância do SMBJ33A. Não calcula energia do pulso ou ruptura do fusível.
    A impedância de 2 Ω corresponde à condição do datasheet do PROFET para load dump suprimido.
    """
    assert TRAS["D9"]["valor"] == FRENTE["D9"]["valor"] == "SMBJ33A"
    # Littelfuse SMBJ33A: VBR máx 40,6 V @ 1 mA; VC máx 53,3 V @ 11,3 A.
    rede = """* Fonte equivalente e TVS da linha bruta da moto
Vp fonte 0 DC 12
Rfonte fonte linha 2
Btvs linha 0 I=max(0, (V(linha)-40.6)/1.124)
.control
dc Vp 12 60 0.1
wrdata @OUT@ @VEC@
.endc
.end
"""
    r = spice(rede, ["v(linha)"])
    pontos = (14.5, 24, 28, 35, 40, 50)
    return {v: r["v(linha)"][min(range(len(r["x"])), key=lambda i: abs(r["x"][i] - v))] for v in pontos}


def main():
    os.makedirs(SAIDA, exist_ok=True)
    t = termometro(); c = comparador(); e = entradas(); f = farol_padrao(); comb = combustivel(); b = bateria(); m = mostrador(); est = estator()
    surtos = sobretensao_linha()
    ok = lambda cond: "OK" if cond else "ATENÇÃO"
    L = ["# Simulação dos circuitos analógicos", "",
         "Gerado por `simulacao/simular.py` (ngspice), com os valores das tabelas das placas. Gráficos em `simulacao/resultados/`.", "",
         "| # | Circuito | Resultado | Situação |", "|---|---|---|---|",
         f"| 1 | Termômetro (traseira) | faixa útil do ADC de {t['faixa'][0]:.0f} a {t['faixa'][1]:.0f} °C; 60 °C = {t['v60']:.2f} V, "
         f"100 °C = {t['v100']:.2f} V; {t['sens']:.0f} mV/°C perto de 100 °C | {ok(t['faixa'][0] <= 62 and t['faixa'][1] >= 115)} |",
         f"| 2 | Ventoinha sem ESP32 (U8) | liga a {c['liga']:.1f} °C, desliga a {c['desliga']:.1f} °C (histerese {c['liga'] - c['desliga']:.1f} °C); "
         f"entrada da chave chega a {c['vmax']:.1f} V | {ok(95 <= c['liga'] <= 102 and c['liga'] - c['desliga'] >= 1.5)} |",
         f"| 3a | Entrada de punho (freio dianteiro e buzina, lidos na traseira) | reconhece o contato a partir de {e['punho_limiar_2.5']:.1f} V na linha (pior 2N7002); "
         f"porta a {e['punho_porta_33V']:.1f} V com 33 V na linha; corrente de limpeza {e['punho_limpeza_mA']:.1f} mA; "
         f"R156 dissipa {e['punho_pot_mW']:.0f} mW | {ok(e['punho_limiar_2.5'] < 8 and e['punho_porta_33V'] < 20 and e['punho_pot_mW'] < 125)} |",
         f"| 3b | Sensor de neutro/óleo (traseira) | aceita contato de até {e['sensor_contato_max_12.0']:.0f} Ω (bateria 12 V) como fechado; "
         f"corrente de limpeza {e['sensor_limpeza_mA']:.1f} mA | {ok(e['sensor_contato_max_12.0'] > 100)} |",
         f"| 4 | Farol baixo por padrão (frente) | liga com a linha acima de {f['liga']:.1f} V; entrada a {f['v145']:.1f} V com 14,5 V, "
         f"{f['v18']:.1f} V com 18 V e {f['v33']:.1f} V num pico de 33 V | {ok(f['v18'] <= 5.5)} (ver nota) |",
         f"| 5 | Sensor de combustível | {comb['v0']:.2f} V (0 Ω) a {comb['v190']:.2f} V (190 Ω), {comb['mv_por_ohm']:.1f} mV/Ω "
         f"(~{comb['mv_por_ohm'] * 190 / 0.8:.0f} passos do ADC na faixa toda); corrente no sensor {comb['corrente_mA']:.1f} mA | OK |",
         f"| 6 | Tensão da bateria | 14,5 V → {b['v145']:.2f} V; linear até {b['vmax_linear']:.1f} V | {ok(b['vmax_linear'] >= 16)} |",
         f"| 7 | Escada do mostrador | degraus de {m['degraus'][1]:.1f} Ω até {m['degraus'][-1]:.0f} Ω; potência máxima por resistor: "
         + "; ".join(f"{p:.2f} W com {rb} Ω" for rb, p, _ in m["linhas"]) + f" | {ok(max(p for _, p, _ in m['linhas']) < 0.5)} (pior caso) |",
         f"| 9 | Sinal do estator (motor girando) | porta do 2N7002 de {est[16]['gmin']:.1f} a {est[16]['gmax']:.1f} V carregando e "
         f"de {est[80]['gmin']:.1f} a {est[80]['gmax']:.1f} V com 80 V na fase (zener segura abaixo de 20 V); "
         f"{est[16]['pulsos']} e {est[80]['pulsos']} pulsos no GPIO8 em 3 ciclos | "
         f"{ok(all(v['gmax'] < 20 and v['gmin'] > -1.5 and v['pulsos'] == 3 for v in est.values()))} |",
         f"| 10 | Pisca das setas (NE555 da frente) | {1.44 / ((valor(FRENTE, 'R126') + 2 * valor(FRENTE, 'R127')) * 1e-6) * 60:.0f} piscadas por minuto "
         f"(R126 + 2 × R127 com C86 de 1 µF; tolerância do capacitor ±10 %) | "
         f"{ok(60 <= 1.44 / ((valor(FRENTE, 'R126') + 2 * valor(FRENTE, 'R127')) * 1e-6) * 60 <= 120)} |",
         "", "## Falha do sensor de temperatura, sem firmware", "",
         "| Falha do NTC | Sinal bruto | Entrada da chave da ventoinha | Saída de reserva |",
         "|---|---:|---:|---|",
         *(f"| {falha} | {raw:.2f} V | {vin:.2f} V | {'liga' if vin >= VTH_PROFET else 'fica abaixo do limiar de acionamento garantido'} |"
           for falha, (vin, raw) in c["falhas"].items()),
         "",
         "O comparador de reserva depende de um sensor íntegro. Detecção de fio partido e a resposta da ventoinha dependem do firmware na placa atual.",
         "", "## Alimentação fora da faixa", "",
         "| Fonte (2 Ω) | Linha dos PROFETs no modelo |", "|---:|---:|",
         *(f"| {entrada:g} V | {linha:.1f} V |" for entrada, linha in surtos.items()),
         "",
         "- **SMBJ33A:** a tensão de ruptura máxima é 40,6 V a 1 mA. O modelo assume o pior limite de tolerância e não contabiliza a corrente das cargas. "
         "A interpretação depende da duração, energia e impedância do evento. A especificação dos PROFETs dá 28 V no limite geral de alimentação "
         "e trata 35 V separadamente, para load dump suprimido sob condições específicas. A TVS na linha atual não garante esse limite. "
         "[TVS Littelfuse](https://www.littelfuse.com/assetdocs/tvs-diodes-smbj-series-datasheet?assetguid=ba555e99-a12d-4f72-a0b6-86b06c67171e) · "
         "[BTG7007A-1EPW](https://www.infineon.com/assets/row/public/documents/10/49/infineon-btg7007a-1epw-datasheet-en.pdf#page=9)",
         "- **Primeira gravação e recuperação:** a documentação da Espressif requer acesso ao GPIO0 e reset para forçar o modo de download em flash vazia. "
         "O USB pode ligar a placa e funcionar para atualizações subsequentes. Validar num módulo virgem e prever acesso de serviço a GPIO0, EN e GND. "
         "[Diretrizes da Espressif](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/download-guidelines.html)",
         "- **Acesso físico ao USB:** a documentação do projeto descreve o conector XKB como vertical, mas o catálogo do footprint "
         "o descreve como angular. Confira a orientação com o desenho da peça C319148 ou com uma amostra e defina a abertura da caixa em função dela. "
         "[Biblioteca KiCad](https://kicad.github.io/footprints/Connector_USB.html) · "
         "[Desenho XKB](https://xonstorage.z8.web.core.windows.net/pdf/xkb_u262161n4bvc11_apr22_xonlink.pdf)",
         "- **Ensaios físicos pendentes:** bateria invertida e fusível, acionamento com carga indutiva real, curto a massa ou bateria, "
         "falha do terra entre caixas, conectores de duas vias trocados, carga de partida e recuperação após queda de tensão.",
         "", "## Notas", "",
         "- **Modelos:** NTC pela curva medida (B ≈ 4984, 2,2 Ω a 100 °C); amplificador e comparador ideais com saída limitada às alimentações; "
         "2N7002 com limiar de 1 a 2,5 V (faixa do datasheet); chaves PROFET como entrada de 100 kΩ com limiar de 2 V.",
         "- **Fora da simulação:** a rede CAN, as chaves PROFET em curto/sobrecarga, o aquecimento das trilhas e o firmware — "
         "esses vão para os testes de firmware no computador e para o protótipo de bancada.",
         "- **Mostrador:** é eletrônico (≤100 mA) e mede a resistência com corrente própria, de poucos mA; o gráfico 7 usa um pior caso "
         "de 14,5 V por 100, 220 e 470 Ω. No caso de 100 Ω chega perto do limite nominal de 0,5 W. Medir a corrente real e aplicar a redução de potência pela temperatura.",
         "- **Farol (nota do item 4):** a curva de tensão usa uma entrada resistiva ideal. O BTS7008-1EPP tem clamp interno "
         "e limite de 2 mA no pino IN. Use a curva para estimar o limiar de acionamento e modele o clamp para avaliar surtos. "
         "[BTS7008-1EPP](https://www.infineon.com/assets/row/public/documents/10/49/infineon-bts7008-1epp-datasheet-en.pdf#page=14)", ""]
    for i, nome in enumerate(sorted(os.listdir(SAIDA))):
        if nome.endswith(".png"):
            L.append(f"![{nome}](resultados/{nome})")
    open(os.path.join(AQUI, "RESULTADOS.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L[6:15]))
    print("Sobretensão da linha dos PROFETs:", ", ".join(f"{v:g} V → {y:.1f} V" for v, y in surtos.items()))


if __name__ == "__main__":
    main()
