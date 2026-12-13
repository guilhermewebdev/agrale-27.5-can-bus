#!/usr/bin/env python3
"""Testes de robustez da caixa traseira: o que acontece fora do uso normal.

Usa o mesmo circuito e os mesmos modelos dos testes de comportamento (testes_comportamento.py, ngspice) e confere os
limites máximos de cada peça (tensão em transistor, diodo, capacitor, chip; potência nos resistores) em:
  - transientes da linha de 12 V (ISO 16750-2 e ISO 7637-2): partida, partida com bateria auxiliar de 24 V, load dump
    suprimido (35 V), pulso 2a (+50 V), pulso 1 (−100 V);
  - moto funcionando sem bateria (só o regulador-retificador);
  - falhas do chicote (FMEA): fio do estator solto, fios encostando no 12 V ou na massa, sensores abertos ou em curto;
  - tolerâncias (Monte Carlo): resistores 1 %, capacitores 10 %, 78L05 ±4 %, LM393 (offset e corrente de entrada),
    limiar do AO3400; mais os cantos de temperatura do pós-funcionamento (caixa a −20 e a 85 °C).

    ./ferramentas.sh python3 simulacao/testes_robustez.py                 (tudo)
    ./ferramentas.sh python3 simulacao/testes_robustez.py transientes fmea (só essas partes)
    ./ferramentas.sh python3 simulacao/testes_robustez.py monte_carlo 300  (300 sorteios)

Não roda no gerar.py (leva alguns minutos); o resumo vai para simulacao/saida/robustez.json.
"""
import json
import math
import os
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import testes_comportamento as tc  # noqa: E402

g, Cena, no, valor = tc.g, tc.Cena, tc.no, tc.valor


def simular(cena, vetores):
    """Como tc.simular, mas em cenário extremo repete com tolerâncias folgadas e aceita até 90 % do tempo simulado."""
    import subprocess
    import tempfile
    melhor = None
    # 3ª tentativa, tolerâncias apertadas: sem bateria a 250 Hz o passo folgado às vezes cai num ponto singular do
    # inversor do pisca (Q2) e diverge; o apertado passa (2026-12-11, ganho do sensor 48)
    for opcoes in (None, ".options method=gear reltol=3e-3 abstol=1e-8 vntol=1e-5 itl4=500 gmin=1e-10",
                   ".options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-6 itl4=500 gmin=1e-12"):
        tmp = tempfile.mkdtemp(prefix="rob-")
        arq, out = os.path.join(tmp, "c.cir"), os.path.join(tmp, "out.txt")
        txt = cena.netlist(vetores, out)
        if opcoes:
            txt = re.sub(r"^\.options .*$", opcoes, txt, flags=re.M)
        open(arq, "w").write(txt)
        r = subprocess.run(["ngspice", "-b", arq], capture_output=True, text=True, timeout=1800)
        t, cols = [], {v: [] for v in vetores}
        if os.path.exists(out):
            for linha in open(out):
                x = linha.split()
                if len(x) < 2 * len(vetores):
                    continue
                t.append(float(x[0]))
                for k, v in enumerate(vetores):
                    cols[v].append(float(x[2 * k + 1]))
        ok = "aborted" not in r.stdout + r.stderr and "Timestep too small" not in r.stdout + r.stderr
        if t and ok:
            return t, cols
        if t and (melhor is None or t[-1] > melhor[0][-1]):
            melhor = (t, cols)
    if melhor and melhor[0][-1] >= 0.9 * cena.t_fim:
        print(f"  (aviso: '{cena.nome}' parou em {melhor[0][-1]:.3g} s de {cena.t_fim:g} s)", flush=True)
        return melhor
    raise RuntimeError(f"ngspice falhou em '{cena.nome}': {(r.stdout + r.stderr)[-600:]}")
# sem a ruptura de 30 V do BAT54 no modelo: aqui interessa a tensão que ele receberia (a ruptura real varia de peça para
# peça e grampear em 30 V escondia o esforço das outras peças)
tc.MODELOS = tc.MODELOS.replace("BV=30 IBV=1e-6", "BV=300 IBV=1e-9")
PARALELO = max(1, min(4, (os.cpu_count() or 2) - 1))


# ------------------------------------------------------------------------------------------- limites máximos
POT_R = {"0402": 0.063, "0603": 0.1, "0805": 0.125, "1206": 0.25, "2010": 0.5, "2512": 1.0}   # W contínuos (sobrecarga curta: 2,5× por até 2 s)


def limites(tab=None):
    """[(descrição, (nó+, nó−), mínimo, máximo)] de cada peça; nós pelo nome da rede (None = massa)."""
    tab = tab or g.PCB
    out = []
    for c in tab:
        ref, lib, p, v = c["ref"], c["lib"], c["pinos"], c["valor"]
        if lib.startswith("Transistor_FET:"):
            d, gt, s = p["3"], p["1"], p["2"]
            if "AO3401" in lib:
                out += [(f"{ref} AO3401A VSD", (s, d), -1.2, 30), (f"{ref} AO3401A VGS", (gt, s), -12, 12)]
            elif "Si2319" in lib:
                out += [(f"{ref} SI2319CDS VSD", (s, d), -1.2, 40), (f"{ref} SI2319CDS VGS", (gt, s), -20, 20)]
            elif "BSS138" in lib:
                out += [(f"{ref} BSS138 VDS", (d, s), -1.2, 50), (f"{ref} BSS138 VGS", (gt, s), -20, 20)]
            elif "AO3400" in lib:
                out += [(f"{ref} AO3400 VDS", (d, s), -1.2, 30), (f"{ref} AO3400 VGS", (gt, s), -12, 12)]
            else:
                out += [(f"{ref} 2N7002 VDS", (d, s), -1.2, 60), (f"{ref} 2N7002 VGS", (gt, s), -20, 20)]
        elif lib in ("Device:D_Schottky", "Device:D"):
            out.append((f"{ref} {v} reversa", (p["1"], p["2"]), -1.0, {"BAT54": 30, "B5819W": 40, "1N4148W": 75}.get(v, 60)))
        elif lib == "Comparator:LMV331":
            out.append((f"{ref} LMV331 VCC", (p["5"], p["2"]), -0.3, 5.5))
        elif lib == "Amplifier_Operational:MCP6001-OT":
            out.append((f"{ref} TLV333 VCC", (p["5"], p["2"]), -0.3, 7))
        elif lib == "Reference_Voltage:TL431DBZ":
            out.append((f"{ref} TL431 K-A", (p["1"], p["3"]), -0.5, 36))
        elif lib == "Agrale:LM393":
            out.append((f"{ref} LM393 VCC", (p["8"], p["4"]), -0.3, 36))
            out += [(f"{ref} LM393 entrada {k}", (p[k], p["4"]), -0.3, 36) for k in ("2", "3", "5", "6")]
            out += [(f"{ref} LM393 saída {k}", (p[k], p["4"]), -0.3, 36) for k in ("1", "7")]
        elif lib == "Timer:NE555D":
            out.append((f"{ref} NE555 VCC", (p["8"], p["1"]), -0.3, 16))
            out += [(f"{ref} NE555 pino {k}", (p[k], p["1"]), -0.5, 16) for k in ("2", "4", "5", "6", "7")]
        elif lib.startswith("Regulator_Linear:"):
            out.append((f"{ref} 78L05 entrada", (p["3"], p["2"]), -0.3, 30))
        elif lib == "Device:C":
            m = re.search(r"(\d+)\s*V", v)
            vmax = float(m.group(1)) if m else (16.0 if valor(v) >= 1e-6 else 50.0)
            out.append((f"{ref} {v} ({vmax:g} V{' presumido' if not m else ''})", (p["1"], p["2"]), -vmax, vmax))   # cerâmico: sem polaridade
        elif lib.startswith("Agrale:BTS70"):
            out.append((f"{ref} PROFET VS", (p["15"], p["1"]), -16, 35))     # 35 V: load dump suprimido da folha
    return out


def nos_de(lims, tab=None):
    tab = tab or g.PCB
    rs = {x for _, par, _, _ in lims for x in par if x and x != "GND"}
    rs |= {x for c in tab if c["lib"] == "Device:R" for x in c["pinos"].values() if x and x != "GND"}
    return sorted(rs)


def conferir_limites(t, y, lims, tab=None, t0=0.02):
    """Violações (pior valor de cada limite) e resistores acima da potência (contínua e de pico)."""
    tab = tab or g.PCB

    def serie(rede):
        return [0.0] * len(t) if rede in (None, "GND") else y[f"v({no(rede)})"]
    k0 = next((k for k, tk in enumerate(t) if tk >= t0), 0)
    ruins = []
    for nome, (a, b), lo, hi in lims:
        va, vb = serie(a), serie(b)
        d = [va[k] - vb[k] for k in range(k0, len(t))]
        if not d:
            continue
        mn, mx = min(d), max(d)
        if mx > hi:
            ruins.append((nome, f"{mx:.1f} V (máx {hi:g} V)", mx / hi))
        if mn < lo:
            ruins.append((nome, f"{mn:.1f} V (mín {lo:g} V)", mn / lo if lo else 9))
    for c in tab:
        if c["lib"] != "Device:R":
            continue
        r = valor(c["valor"])
        va, vb = serie(c["pinos"]["1"]), serie(c["pinos"]["2"])
        if r <= 1e-3:                    # jumper de 0 Ω: limite de corrente (0603: 1 A; 0805/1206: 2 A)
            imax = {"0603": 1.0}.get(c.get("pacote", "0603"), 2.0)
            i = max(abs(va[k] - vb[k]) / 1e-3 for k in range(k0, len(t)))
            if i > imax:
                ruins.append((f"{c['ref']} 0 Ω ({c.get('pacote', '0603')})", f"{i:.1f} A (máx {imax:g} A)", i / imax))
            continue
        pot = [(va[k] - vb[k]) ** 2 / r for k in range(k0, len(t))]
        if not pot:
            continue
        pmax = POT_R.get(c.get("pacote", "0603"), 0.1)
        acima = sum(t[k0 + i + 1] - t[k0 + i] for i, x in enumerate(pot[:-1]) if x > pmax)
        muito = sum(t[k0 + i + 1] - t[k0 + i] for i, x in enumerate(pot[:-1]) if x > 2.5 * pmax)
        if muito > 1e-3 or acima > 2.0:      # picos de microssegundos (carga de capacitor ao ligar) não contam
            ruins.append((f"{c['ref']} {c['valor']} ({c.get('pacote', '0603')})",
                          f"{max(pot):.2f} W de pico, {acima:.2f} s acima de {pmax:g} W", max(pot) / pmax))
    return sorted(ruins, key=lambda x: -abs(x[2]))


def gerador(pontos_v, pontos_r):
    """Fonte de teste no lugar da bateria: tensão e resistência interna em função do tempo (PWL)."""
    return [f"Vger vg 0 {tc.pwl(pontos_v)}", f"Vrger rg 0 {tc.pwl(pontos_r)}",
            "Bger 0 n_BATp I = (V(vg) - V(n_BATp)) / max(V(rg), 1e-3)"]


def bateria_e_gerador(t0, pulso, r_pulso, base=14.4):
    """Bateria (14,4 V, 20 mΩ) fora do pulso; durante o pulso, o gerador com a resistência da norma."""
    v = [(0, base), (t0, base)] + [(t0 + dt, base + dv) for dt, dv in pulso] + [(1e5, base)]
    fim = t0 + pulso[-1][0]
    r = [(0, 0.02), (t0, 0.02), (t0 + 1e-7, r_pulso), (fim, r_pulso), (fim + 1e-7, 0.02), (1e5, 0.02)]
    return gerador(v, r)


# ------------------------------------------------------------------------------------------- transientes da linha
def cena_leve(nome, t_fim, passo, **kw):
    """Chave ligada, motor parado e frio: só o ACC (9 Ω) carrega a linha (pior caso para o pulso chegar à placa)."""
    return Cena(nome, t_fim, passo=passo, chave=[(0.05, 1e4)], temp=60, **kw)


def cena_carregada(nome, t_fim, passo, **kw):
    """Moto ligada, motor girando e quente (ventoinha), farol, seta esquerda piscando, freio e buzina apertados."""
    cmd = {"SW_SETA_E": [(0.2, 1e4)], "FREIO_D": [(0.2, 1e4)], "SW_BUZINA": [(0.2, 1e4)]}
    return Cena(nome, t_fim, passo=passo, chave=[(0.05, 1e4)], motor=[(0.1, 1e4)], temp=101, comandos=cmd, **kw)


def estados(t, y, a, b):
    """Resumo das entradas das PROFET entre a e b: fração do tempo ligada e tempo na faixa proibida (0,8–2,0 V)."""
    res = {}
    for n in tc.ENTRADAS:
        ys = tc.janela(t, y[tc.v_in(n)], a, b)
        ts = [tk for tk in t if a <= tk <= b]
        if len(ys) < 2:
            continue
        lig = sum(ts[k + 1] - ts[k] for k in range(len(ys) - 1) if ys[k] >= tc.IN_ALTO) / (ts[-1] - ts[0])
        meio = sum(ts[k + 1] - ts[k] for k in range(len(ys) - 1) if tc.IN_BAIXO < ys[k] < tc.IN_ALTO)
        res[n] = (round(lig, 2), round(meio * 1e3, 1))
    return res


def transientes():
    lims = limites()
    nos = nos_de(lims)
    vet_extra = [tc.v_in(n) for n in tc.ENTRADAS] + ["v(n_ACC,n_IND_ALERTA)"]
    pulso1 = [(1e-6, -100 - 14.4)] + [(k * 2e-4, -100 * math.exp(-k * 0.2 / 2) - 14.4) for k in range(1, 21)] + \
             [(5e-3, -14.4), (0.2, -14.4)]                      # alimentação cortada por 0,2 s, depois volta
    pulso2a = [(1e-6, 50), (5e-5, 50 * math.exp(-1)), (1.5e-4, 0)]
    casos = [
        ("normal_14v4", "Referência: tudo ligado a 14,4 V", dict(vbat=14.4), 2.0, 2e-4, None),
        ("bateria_24v", "Partida com bateria auxiliar de 24 V (ISO 16750-2 4.3: 24 V por 60 s; aqui 3 s)",
         dict(vbat=24.0), 3.0, 2e-4, None),
        ("load_dump_35v", "Load dump suprimido: 35 V por 0,4 s (ISO 16750-2 4.6.4 teste B, resistência interna 0,5 Ω)",
         dict(bateria=gerador([(0, 14.4), (0.5, 14.4), (0.51, 35), (0.8, 35), (0.9, 14.4), (1e5, 14.4)],
                              [(0, 0.02), (1e5, 0.02)])),     # 35 V nos terminais (já grampeado pelo regulador)
         1.5, 2e-4, None),
        ("pulso_2a", "ISO 7637-2 pulso 2a: +50 V, 2 Ω, 50 µs (carga em paralelo desligada de repente)",
         dict(bateria=bateria_e_gerador(0.3, pulso2a, 2.0)), 0.32, 1e-5, None),
        ("pulso_1", "ISO 7637-2 pulso 1: alimentação cortada e −100 V, 10 Ω, 2 ms (indutância descarregando)",
         dict(bateria=bateria_e_gerador(0.3, pulso1, 10.0)), 0.6, 2e-5, None),
        ("partida_iso", "Partida (ISO 16750-2 4.6.3): 12,6 → 4,5 V por 15 ms → 6,5 V por 2 s girando devagar → 12,6 V",
         None, 6.0, 5e-4, None),
    ]
    res = {}

    def um(caso):
        nome, desc, kw, t_fim, passo, jan = caso
        if nome == "partida_iso":
            vb = [(0, 12.6), (1.0, 12.6), (1.005, 4.5), (1.02, 4.5), (1.07, 6.5), (3.07, 6.5), (3.17, 12.6), (1e5, 13.8)]
            cmd = {"SW_SETA_E": [(0.3, 1e4)]}
            c = Cena(nome, t_fim, passo=passo, vbat=vb, chave=[(0.1, 1e4)], motor=[(1.0, 1e4)], temp=101, comandos=cmd,
                     estator_hz=20, estator_v="bateria")
        elif nome.startswith("pulso"):
            c = cena_leve(nome, t_fim, passo, **kw)
        else:
            c = cena_carregada(nome, t_fim, passo, **kw)
        if jan:     # janela curta: só guarda os pontos perto do pulso
            c.passo = passo
        t, y = simular(c, [f"v({no(n)})" for n in nos] + vet_extra)
        ruins = conferir_limites(t, y, lims, t0=0.05)
        obs = {}
        if nome == "partida_iso":
            e1, e2 = estados(t, y, 1.0, 3.17), estados(t, y, 3.5, 6.0)
            obs = {"durante a partida": e1, "depois": e2,
                   "5 V mínimo": round(min(tc.janela(t, y["v(n_p5V)"], 1.0, 3.2)), 2),
                   "farol aceso depois": e2["baixo"][0], "ventoinha depois": e2["ventoinha"][0]}
        elif nome in ("load_dump_35v", "pulso_1", "bateria_24v"):
            obs = {"entradas": estados(t, y, 0.05, t_fim), "5 V": [round(min(tc.janela(t, y["v(n_p5V)"], 0.05, t_fim)), 2),
                                                               round(max(tc.janela(t, y["v(n_p5V)"], 0.05, t_fim)), 2)],
                   "BAT+ máx/mín": [round(max(y["v(n_BATp)"]), 1), round(min(y["v(n_BATp)"]), 1)]}
        else:
            obs = {"BAT+ máx/mín": [round(max(y["v(n_BATp)"]), 1), round(min(y["v(n_BATp)"]), 1)]}
        return nome, desc, ruins, obs
    with ThreadPoolExecutor(PARALELO) as ex:
        for nome, desc, ruins, obs in ex.map(um, casos):
            res[nome] = dict(descricao=desc, violacoes=[f"{a}: {b}" for a, b, _ in ruins], obs=obs)
            print(f"\n[{nome}] {desc}\n  " + ("\n  ".join(f"ACIMA: {a}: {b}" for a, b, _ in ruins[:12]) or "limites ok")
                  + f"\n  {json.dumps(obs, ensure_ascii=False)}", flush=True)
    return res


# ------------------------------------------------------------------------------------------- sem bateria
def sem_bateria():
    """Regulador-retificador shunt monofásico de onda completa sem bateria: |A sen| grampeado em 14,5 V, 0,5 Ω."""
    lims = limites()
    nos = nos_de(lims)
    res = {}

    def um(caso):
        nome, amp, hz = caso
        bat = [f"Bret ret 0 V = min(14.5, {amp} * abs(sin(2 * 3.14159265 * {hz} * time)))", "Rret ret ret2 0.5",
               "Dret ret2 n_BATp dss56"]
        cmd = {"SW_SETA_E": [(0.5, 1e4)]}
        cin = [f"Cin_{r} {no(r)} {no(tc.GND_CHIP[r])} 100p" for r in tc.ENTRADAS.values()]   # entrada IN da PROFET
        c = Cena(nome, 2.5, passo=1 / (hz * 25), chave=[(0.05, 1e4)], motor=[(0.01, 1e4)], temp=101, comandos=cmd,
                 bateria=bat, estator_hz=hz, estator_v=15, extras=cin)
        t, y = simular(c, list(dict.fromkeys([f"v({no(n)})" for n in nos + ["PISCA_OUT"]] + [tc.v_in(n) for n in tc.ENTRADAS]
                                             + ["v(n_ACC,n_IND_ALERTA)"])))
        ruins = conferir_limites(t, y, lims, t0=0.3)
        e = estados(t, y, 1.0, 2.5)
        led = tc.janela(t, y["v(n_ACC,n_IND_ALERTA)"], 1.0, 2.5)
        p5 = tc.janela(t, y["v(n_p5V)"], 1.0, 2.5)
        sobe = []                       # piscadas do NE555 (bordas a mais de 0,25 s uma da outra; o ripple não conta)
        for tk in tc.bordas(t, y["v(n_PISCA_OUT)"], limiar=2.5, a=1.0, b=2.5):
            if not sobe or tk - sobe[-1] > 0.25:
                sobe.append(tk)
        ppm = 60 / ((sobe[-1] - sobe[0]) / (len(sobe) - 1)) if len(sobe) > 1 else 0
        obs = {"entradas (fração ligada, ms na faixa proibida)": e, "5 V mín/máx": [round(min(p5), 2), round(max(p5), 2)],
               "BAT+ mín/máx": [round(min(tc.janela(t, y["v(n_BATp)"], 1, 2.5)), 1), round(max(y["v(n_BATp)"]), 1)],
               "alerta aceso (fração)": round(sum(1 for v in led if v > 3) / len(led), 2), "seta: piscadas/min": round(ppm)}
        return nome, ruins, obs
    casos = [("marcha_lenta", 25, 40), ("rotacao_media", 50, 100), ("alta", 80, 250)]
    with ThreadPoolExecutor(PARALELO) as ex:
        for nome, ruins, obs in ex.map(um, casos):
            res[nome] = dict(violacoes=[f"{a}: {b}" for a, b, _ in ruins], obs=obs)
            print(f"\n[sem bateria, {nome}]\n  " + ("\n  ".join(f"ACIMA: {a}: {b}" for a, b, _ in ruins[:10]) or "limites ok")
                  + f"\n  {json.dumps(obs, ensure_ascii=False)}", flush=True)
    return res


# ------------------------------------------------------------------------------------------- falhas do chicote
def fmea():
    lims = limites()
    nos = nos_de(lims)
    vet = list(dict.fromkeys(["v(most_g)"] + [f"v({no(n)})" for n in nos + ["MOST_SIG", "RESERVA", "NTC", "COMB_SENS", "SEL_ALTO", "ESTATOR_A", "AUX", "IND_ALERTA"]]
                             + [tc.v_in(n) for n in tc.ENTRADAS] + ["v(n_ACC,n_IND_ALERTA)", "i(Vbat)"]))
    casos = [
        ("estator_solto", "Fio do estator solto, motor girando", dict(estator_v=0.0)),
        ("estator_no_12v", "Fio do estator encostado no 12 V, motor parado", dict(motor=(), extras=["Rf n_ESTATOR_A n_BATp 0.05"])),
        ("estator_sem_regulador", "Regulador desligado: fase do estator a 80 V de pico", dict(estator_v=80.0)),
        ("ntc_no_12v", "Fio do termômetro encostado no 12 V", dict(extras=["Rf n_NTC n_BATp 0.05"])),
        ("ntc_ret_no_12v", "Retorno do termômetro encostado no 12 V", dict(extras=["Rf n_NTC_RET n_BATp 0.05"])),
        ("comb_aberto", "Sensor de combustível aberto (fio solto)", dict(combustivel=1e7)),
        ("comb_curto", "Sensor de combustível em curto (fio na massa)", dict(combustivel=1e-3)),
        ("comb_no_12v", "Fio do sensor de combustível encostado no 12 V", dict(extras=["Rf n_COMB_SENS n_BATp 0.05"])),
        ("mostrador_no_12v_cheio", "Fio do mostrador encostado no 12 V, tanque cheio", dict(combustivel=1e-3, extras=["Rf n_MOST_SIG n_BATp 0.05"])),
        ("mostrador_no_12v_meio", "Fio do mostrador encostado no 12 V, meio tanque", dict(combustivel=95, extras=["Rf n_MOST_SIG n_BATp 0.05"])),
        ("mostrador_no_12v_vazio", "Fio do mostrador encostado no 12 V, tanque vazio", dict(combustivel=190, extras=["Rf n_MOST_SIG n_BATp 0.05"])),
        ("alerta_no_12v", "Fio da luz de alerta encostado no 12 V (com a luz acesa: bateria parada)", dict(extras=["Rf n_IND_ALERTA n_BATp 0.05"], motor=())),
        ("reserva_na_massa", "Fio da luz de reserva na massa (tanque na reserva)", dict(combustivel=190, extras=["Rf n_RESERVA 0 0.05"])),
        ("punho_no_12v", "Fio do seletor de farol encostado no 12 V direto (sem passar pelo ACC)", dict(extras=["Rf n_SEL_ALTO n_BATp 0.05"])),
        ("chave_no_aux", "Fios do botão de ignição: CHAVE e AUX em curto (moto sempre ligada)", dict(chave=(), extras=["Rf n_CHAVE n_AUX 0.05"])),
    ]
    res = {}

    def um(caso):
        nome, desc, kw = caso
        base = dict(chave=[(0.05, 1e4)], motor=[(0.1, 1e4)], temp=80, vbat=14.4, passo=5e-3)
        base.update(kw)
        c = Cena(nome, 45.0, **base)       # 45 s: a luz de alerta sai do teste da lâmpada (média de ~8 s) antes de 40 s
        t, y = simular(c, vet)
        ruins = conferir_limites(t, y, lims, t0=0.5)
        e = estados(t, y, 40.0, 45.0)
        led = tc.janela(t, y["v(n_ACC,n_IND_ALERTA)"], 40, 45)
        obs = {"ligadas": {k: v[0] for k, v in e.items() if v[0] > 0}, "alerta": round(sum(v > 3 for v in led) / len(led), 2),
               "mostrador vê (Ω)": round(min(tc.mostrador_ve(c, t, y, 44.9)[0], 1e6), 1),
               "reserva (V)": round(tc.amostra(t, y["v(n_RESERVA)"], 44.9), 1),
               "bateria (A)": round(-tc.amostra(t, y["i(Vbat)"], 44.9), 2) if not kw.get("bateria") else None}
        if "Rf " in " ".join(kw.get("extras", [])):
            linha = [l for l in kw["extras"] if l.startswith("Rf ")][0].split()
            va = [0.0] * len(t) if linha[1] == "0" else y[f"v({linha[1]})"]
            vb = [0.0] * len(t) if linha[2] == "0" else y[f"v({linha[2]})"]
            obs["corrente no fio em curto (A)"] = round(max(abs(a - b) for a, b in zip(va[-50:], vb[-50:])) / 0.05, 2)
        return nome, desc, ruins, obs
    with ThreadPoolExecutor(PARALELO) as ex:
        for nome, desc, ruins, obs in ex.map(um, casos):
            res[nome] = dict(descricao=desc, violacoes=[f"{a}: {b}" for a, b, _ in ruins], obs=obs)
            print(f"\n[{nome}] {desc}\n  " + ("\n  ".join(f"ACIMA: {a}: {b}" for a, b, _ in ruins[:8]) or "limites ok")
                  + f"\n  {json.dumps(obs, ensure_ascii=False)}", flush=True)
    return res


# ------------------------------------------------------------------------------------------- Monte Carlo
def sortear(rng):
    """Tabela PCB com valores sorteados (3σ = tolerância) e os parâmetros dos chips."""
    tab = []
    for c in g.PCB:
        c = dict(c)
        if c["lib"] == "Device:R" and valor(c["valor"]) > 0.01:
            c["valor"] = f"{valor(c['valor']) * (1 + rng.gauss(0, 0.01 / 3)):.3f}"
        elif c["lib"] == "Device:C":
            c["valor"] = f"{valor(c['valor']) * 1e9 * (1 + rng.gauss(0, 0.10 / 3)):.6g}n"
        elif c["lib"] == "Device:Polyfuse" and c["valor"].startswith("0.1A"):
            c["r_ptc"] = rng.uniform(1.6, 6.0)      # 1206L010: 1,6 Ω novo; depois de desarmar volta mais alto
        tab.append(c)
    params = {"v5": 5.0 * (1 + rng.uniform(-0.04, 0.04)), "ofs393": rng.gauss(0, 0.007 / 3),   # LM2903: ±7 mV (LM393: ±5)
              "ib393": rng.uniform(5e-9, 250e-9), "vth3400": rng.uniform(0.65, 1.45), "vth7002": rng.uniform(1.0, 2.5),
              "vth138": rng.uniform(0.8, 1.5), "vref431": 2.495 * (1 + rng.gauss(0, 0.01 / 3))}
    return tab, params


def limiares_bateria(tab, params):
    """Limiares do alerta de bateria (V na CHAVE) pela conta: divisor R53/R54 contra as referências (TL431 se houver)."""
    v = {c["ref"]: valor(c["valor"]) for c in tab if c["lib"] == "Device:R"}
    k = v["R54"] / (v["R53"] + v["R54"])
    rth = v["R53"] * v["R54"] / (v["R53"] + v["R54"])
    if any(c["lib"] == "Reference_Voltage:TL431DBZ" for c in tab):
        hi = params["vref431"]
        lo = hi * v["R57"] / (v["R56"] + v["R57"])
    else:
        tot = v["R55"] + v["R56"] + v["R57"]
        hi, lo = params["v5"] * (v["R56"] + v["R57"]) / tot, params["v5"] * v["R57"] / tot
    dv = params["ib393"] * rth          # corrente de entrada do LM393 sobe o VB_F
    return (hi - dv + params["ofs393"]) / k, (lo - dv + params["ofs393"]) / k


def uma_placa(semente):
    rng = random.Random(semente)
    tab, params = sortear(rng)
    r = {"params": {k: round(v, 4 if k != "ib393" else 10) for k, v in params.items()}}
    try:
        liga, desl, al, _ = _lim_temp(tab, params)
        r.update(liga=liga, desliga=desl, alerta=al)
    except Exception as e:
        r["erro_temp"] = str(e)[:200]
    r["bat_alta"], r["bat_baixa"] = limiares_bateria(tab, params)
    # seta: ritmo e ciclo
    c = Cena("mc seta", 5.0, passo=1e-3, chave=[(0.1, 5)], comandos={"SW_SETA_E": [(0.5, 5)]}, tabela=tab, params=params,
             combustivel=60)
    try:
        t, y = simular(c, [tc.v_in("seta_e")])
        sobe, cai = tc.bordas(t, y[tc.v_in("seta_e")], a=0.5), tc.descidas(t, y[tc.v_in("seta_e")], a=0.5)
    except Exception as e:
        r["erro_seta"], sobe = str(e)[-200:], []
    if len(sobe) >= 4:
        per = (sobe[-1] - sobe[1]) / (len(sobe) - 2)
        acesos = [b - a for a, b in zip(sobe[1:], [x for x in cai if x > sobe[1]])]
        r["seta_ppm"], r["seta_ciclo"] = 60 / per, (sum(acesos) / len(acesos)) / per
    # mostrador: cheio, meio e vazio; reserva em 140 e 170 Ω
    for rs, chave in ((0, "most_cheio"), (95, "most_meio"), (190, "most_vazio"), (140, "res_140"), (170, "res_170")):
        c = Cena("mc comb", 10, passo=0.02, vbat=13.0, chave=[(0.1, 10)], combustivel=rs, tabela=tab, params=params,
                 mostrador=tc.MOSTRADORES[rng.randrange(len(tc.MOSTRADORES))])
        try:
            t, y = simular(c, ["v(n_MOST_SIG)", "v(most_g)", "v(n_RESERVA)"])
        except Exception as e:
            r["erro_" + chave] = str(e)[-200:]
            continue
        if chave.startswith("most"):
            r[chave] = tc.mostrador_ve(c, t, y, 9.5)[1]       # posição do ponteiro (%)
        else:
            r[chave] = tc.amostra(t, y["v(n_RESERVA)"], 9.5) > 8
    # pós-funcionamento (capacitor também com a perda por tensão contínua do X5R: 60–100 %)
    tab2 = [dict(c, valor=f"{valor(c['valor']) * 1e9 * rng.uniform(0.6, 1.0):.6g}n") if c["ref"] == "C21" else c for c in tab]
    c = Cena("mc pós", 1500, passo=0.5, vbat=13.0, chave=[(0.1, 900)], temp=101, tabela=tab2, params=params, combustivel=60)
    try:
        t, y = simular(c, [tc.v_in("ventoinha")])
        cai = tc.descidas(t, y[tc.v_in("ventoinha")], a=901)
    except Exception as e:
        r["erro_pos"], cai = str(e)[-200:], []
    r["pos_min"] = (cai[0] - 900) / 60 if cai else None
    return r


def _lim_temp(tab, params):
    perfil = [(0, 78), (40, 78), (190, 120), (340, 78)]
    c = Cena("mc temperatura", 340, passo=0.05, vbat=14.2, chave=[(0.1, 1e4)], temp=perfil, tabela=tab, params=params,
             combustivel=60)
    t, y = simular(c, [tc.v_in("ventoinha"), "v(n_ACC,n_IND_ALERTA)"])
    fan, led = y[tc.v_in("ventoinha")], [v > 3 for v in y["v(n_ACC,n_IND_ALERTA)"]]
    liga, desl = tc.bordas(t, fan, a=40, b=190), tc.descidas(t, fan, a=190, b=340)
    al = [t[k] for k in range(1, len(t)) if 40 < t[k] <= 190 and led[k] and not led[k - 1]]
    return tc.temp_em(c, liga[0]), tc.temp_em(c, desl[0]), tc.temp_em(c, al[0]), None


def monte_carlo(n=200):
    ini = time.time()
    with ThreadPoolExecutor(PARALELO) as ex:
        rs = list(ex.map(uma_placa, range(n)))
    res = {"n": n, "segundos": round(time.time() - ini)}
    especs = {"liga": (96, 100), "desliga": (91, 95), "alerta": (105.5, 110.5), "bat_alta": (15.5, 16.4),
              "bat_baixa": (12.5, 13.2), "seta_ppm": (80, 100), "seta_ciclo": (0.40, 0.60), "most_cheio": (93, 100),
              "most_meio": (45, 55), "most_vazio": (0, 8), "pos_min": (2.5, 8.5)}
    # o RV1 calibra o ponto de ligar de cada placa; o que ele não corrige é a distância entre os três limites
    especs |= {"alerta_liga": (8, 12), "histerese": (3.5, 6)}
    for r in rs:
        if r.get("alerta") is not None and r.get("liga") is not None:
            r["alerta_liga"] = r["alerta"] - r["liga"]
        if r.get("desliga") is not None and r.get("liga") is not None:
            r["histerese"] = r["liga"] - r["desliga"]
    print(f"\n[Monte Carlo] {n} placas sorteadas em {res['segundos']} s")
    for k, (lo, hi) in especs.items():
        xs = [r[k] for r in rs if r.get(k) is not None]
        if not xs:
            continue
        m = sum(xs) / len(xs)
        sd = math.sqrt(sum((x - m) ** 2 for x in xs) / max(1, len(xs) - 1))
        fora = sum(1 for x in xs if not lo <= x <= hi)
        res[k] = dict(media=round(m, 3), dp=round(sd, 3), min=round(min(xs), 3), max=round(max(xs), 3), faixa=[lo, hi],
                      fora=fora, n=len(xs))
        print(f"  {k:11} média {m:8.2f}  dp {sd:6.3f}  {min(xs):8.2f} … {max(xs):8.2f}   especificação {lo}–{hi}: {fora} fora")
    for k in ("res_140", "res_170"):
        xs = [r[k] for r in rs if k in r]
        res[k] = dict(acesa=sum(xs), n=len(xs))
        print(f"  {k}: reserva acesa em {sum(xs)}/{len(xs)}")
    for k in ("erro_seta", "erro_pos", "erro_most_cheio", "erro_res_140"):
        n_e = sum(1 for r in rs if k in r)
        if n_e:
            print(f"  {k}: {n_e} sorteios sem resultado")
    erros = [r for r in rs if "erro_temp" in r]
    if erros:
        print(f"  {len(erros)} sorteios sem limite de temperatura: {erros[0]['erro_temp'][:120]}")
    piores = sorted((r for r in rs if r.get("pos_min")), key=lambda r: r["pos_min"])
    if piores:
        res["pos_extremos"] = [piores[0], piores[-1]]
    json.dump(rs, open(os.path.join(AQUI, "saida", "monte_carlo.json"), "w"), ensure_ascii=False, indent=1)
    return res


# ------------------------------------------------------------------------------------------- temperatura da caixa
def temperatura():
    """Pós-funcionamento nos cantos de temperatura: o limiar do AO3400 cai ~3 mV/°C e o X5R perde capacitância."""
    casos = [("85 °C, limiar alto, C21 × 0,5", 1.45 - 0.18, 0.5, (2.0, 9.0)),
             ("85 °C, limiar baixo, C21 × 0,85", 0.65 - 0.18, 0.85, (2.0, 9.0)),
             ("−20 °C, limiar alto, C21 × 0,9", 1.45 + 0.13, 0.9, (2.0, 9.0)),
             ("−20 °C, limiar baixo, C21 × 1,1", 0.65 + 0.13, 1.1, (2.0, 9.0))]
    res = {}

    def um(caso):
        nome, vth, fc, lim = caso
        c, t, y = tc.pos_funcionamento(101, variantes={"C21": fc}, params={"vth3400": vth}, t_depois=1800)
        cai = tc.descidas(t, y[tc.v_in("ventoinha")], a=901)
        return nome, (cai[0] - 900) / 60 if cai else None, lim
    with ThreadPoolExecutor(PARALELO) as ex:
        for nome, dur, lim in ex.map(um, casos):
            res[nome] = round(dur, 2) if dur else None
            print(f"  pós-funcionamento {nome}: {dur:.1f} min" if dur else f"  {nome}: não parou")
    # PTCs: corrente de manutenção cai com a temperatura (folhas Littelfuse: ~52 % a 85 °C)
    cargas = {"F1 (AUX: lógica, pós-funcionamento)": (0.06, 0.5), "F2 (luz de alerta, LED)": (0.02, 0.5),
              "F3 (mostrador: corrente de medida, até ~8 V / 160 Ω no modelo mais forte)": (8 / 160, 0.1),
              "F4 (lâmpada de reserva 85 Ω)": (14.4 / 85, 0.5)}
    res["ptc_85C"] = {k: f"{i:.2f} A de {h * 0.52:.2f} A ({i / (h * 0.52):.0%})" for k, (i, h) in cargas.items()}
    for k, v in res["ptc_85C"].items():
        print(f"  PTC a 85 °C: {k}: {v}")
    # R40/R41 (potência do pacote até 70 °C, zero a 155 °C)
    r40 = next(c for c in g.PCB if c["ref"] == "R40")
    p = 14.4 ** 2 / valor(r40["valor"])      # cada um tem o FAN_V inteiro sobre ele (o sensor tem poucos ohms)
    pmax85 = POT_R[r40.get("pacote", "0603")] * (155 - 85) / (155 - 70)
    res["R40_R41_85C"] = f"{p * 1e3:.0f} mW de {pmax85 * 1e3:.0f} mW ({p / pmax85:.0%})"
    print(f"  R40/R41 a 85 °C: {res['R40_R41_85C']}")
    return res


PARTES = {"transientes": transientes, "sem_bateria": sem_bateria, "fmea": fmea, "temperatura": temperatura,
          "monte_carlo": monte_carlo}


def main(args):
    nomes = [a for a in args if a in PARTES] or list(PARTES)
    n_mc = next((int(a) for a in args if a.isdigit()), 200)
    os.makedirs(os.path.join(AQUI, "saida"), exist_ok=True)
    arq = os.path.join(AQUI, "saida", "robustez.json")
    tudo = json.load(open(arq)) if os.path.exists(arq) else {}
    for n in nomes:
        t0 = time.time()
        print(f"\n===== {n} =====", flush=True)
        tudo[n] = PARTES[n](n_mc) if n == "monte_carlo" else PARTES[n]()
        print(f"({n}: {time.time() - t0:.0f} s)", flush=True)
        json.dump(tudo, open(arq, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
