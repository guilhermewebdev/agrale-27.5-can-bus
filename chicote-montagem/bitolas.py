"""Bitola de cada fio do chicote: corrente com margem, queda de tensão e resistência mecânica.

Regras (fio FLRY-B, cobre, ver dados/chicote.json -> fio):
  - corrente de projeto = MARGEM × corrente da carga; a seção aguenta essa corrente no feixe, perto do motor
    (AMPACIDADE: valores de fio solto a 30 °C × ~0,6 para feixe e 60 °C);
  - queda de tensão ida e volta ≤ QUEDA_MAX com a corrente de projeto, no comprimento estimado do fio (COMPRIMENTO);
  - nunca abaixo de MINIMA (resistência mecânica: vibração, puxão na montagem), mesmo nos sinais de poucos mA, nem
    de MINIMA_POTENCIA nos circuitos de carga; motores contam a corrente de partida (PARTIDA);
  - curto parcial (CURTO_MOLE): um fio encostando com ~1 Ω de mau contato puxa ~16 A da chave PROFET sem chegar ao
    disparo dela (BTS7008: 77–99 A; BTS7040: 40–52 A) e a chave segura por minutos; o fio tem de aguentar isso no feixe
    abaixo de 105 °C (FLRY-B). 1 mm² chegava a ~148 °C, 1,5 mm² fica em ~96 °C (simulacao/ltspice/robustez.py, 2026-12-10);
  - redes protegidas por fusível ou da carga da bateria (FIXAS) ficam como estão (dimensionadas pelo fusível);
  - o terminal do conector limita a seção na ponta (Micro-Fit até 0,5 mm², Mini-Fit HCS até 1,0 mm² neste projeto).

Uso: python3 chicote-montagem/bitolas.py [--aplicar]   (sem --aplicar só mostra a tabela)
"""
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
ARQ = os.path.join(AQUI, "..", "dados", "chicote.json")

MARGEM = 1.5
QUEDA_MAX = 0.3          # V, ida e volta
RHO = 0.0175             # Ω·mm²/m
MINIMA = 0.5             # mm²
MINIMA_POTENCIA = 0.75   # mm²: circuitos de carga (1 A ou mais) nunca abaixo disto (folga e robustez)
PARTIDA = {"COOLER": 2.0}   # motor: corrente de partida/travado ~2× a nominal
SECOES = (0.5, 0.75, 1.0, 1.5, 2.5, 4.0)
AMPACIDADE = {0.5: 6.5, 0.75: 8.5, 1.0: 9.5, 1.5: 12.0, 2.5: 17.0, 4.0: 22.0}   # A, feixe a 60 °C
# comprimento do fio (m) entre as regiões das pontas: caixa embaixo do banco (Centro) até o farol ~1,6 m
COMPRIMENTO = {frozenset({"Frente"}): 0.5, frozenset({"Centro"}): 0.7, frozenset({"Rabeta"}): 0.5,
               frozenset({"Frente", "Centro"}): 1.6, frozenset({"Centro", "Rabeta"}): 0.9,
               frozenset({"Frente", "Rabeta"}): 2.4, frozenset({"Frente", "Centro", "Rabeta"}): 2.4}
# corrente da carga (A) de cada rede; as que não estão aqui são sinais (até 0,1 A)
CARGA = {"FAROL_BAIXO": 2.9, "FAROL_ALTO": 2.9, "SETA_E": 1.8, "SETA_D": 1.8, "LUZ_FREIO": 1.75, "BUZINA": 4.2,
         "COOLER": 2.9, "ACC": 1.1, "RESERVA": 0.15, "OLEO": 0.15, "NEUTRO": 0.3, "IND_ALERTA": 0.05, "AUX": 0.3,
         "CHAVE": 0.1, "CDI_CORTE": 0.2, "CDI_PRESENCA": 0.2, "BOB_FORCA": 0.5}
CURTO_MOLE = {"FAROL_BAIXO": 1.5, "FAROL_ALTO": 1.5, "COOLER": 1.5, "ACC": 1.0, "LUZ_FREIO": 1.0, "BUZINA": 1.0}   # mm²
FIXAS = {"BAT+", "BAT_DIR", "ESTATOR_A", "ESTATOR_B", "GND", "GND_MOTOR", "BOB_FAISCA", "VELA", "BOB_FORCA"}  # BOB_FORCA: alta tensão do CDI
LIMITE_TERMINAL = {"J2": 0.5, "J1": 1.0}


def regioes(d):
    reg = {k: c["regiao"] for k, c in d["conectores"].items() if c.get("regiao")}
    for b in d["blocos"]:
        for k in b["conectores"]:
            reg.setdefault(k, b["regiao"])
    return reg


def calcular(d):
    reg = regioes(d)
    linhas = []
    for nome, r in d["redes"].items():
        atual = r.get("bitola")
        if nome in FIXAS or not isinstance(atual, (int, float)) or r.get("cabo"):
            linhas.append((nome, atual, atual, "mantida (fusível, carga da bateria ou cabo pronto)", None))
            continue
        i = CARGA.get(nome, 0.1)
        ip = MARGEM * i * PARTIDA.get(nome, 1.0)
        L = COMPRIMENTO[frozenset(reg[c] for c, _ in r["pinos"])]
        por_corrente = next(s for s in SECOES if AMPACIDADE[s] >= ip)
        por_queda = next((s for s in SECOES if 2 * L * RHO * ip / s <= QUEDA_MAX), SECOES[-1]) if i >= 0.5 else MINIMA
        piso = MINIMA_POTENCIA if i >= 1.0 else MINIMA
        s = max(piso, por_corrente, por_queda, CURTO_MOLE.get(nome, 0))
        motivo = ("curto parcial (fio aguenta a chave segurando ~16 A)" if CURTO_MOLE.get(nome, 0) == s and s > max(piso, por_corrente, por_queda) else
                  "queda de tensão" if por_queda == s and por_queda > MINIMA else
                  "corrente" if por_corrente == s and por_corrente > MINIMA else
                  "mínimo para circuito de carga" if i >= 1.0 else "mínimo mecânico (sinal)")
        queda = 2 * L * RHO * ip / s
        pinos = {f"{c}.{p}": LIMITE_TERMINAL[c] for c, p in r["pinos"] if c in LIMITE_TERMINAL and LIMITE_TERMINAL[c] < s}
        partida = f" × {PARTIDA[nome]:g} (partida)" if nome in PARTIDA else ""
        linhas.append((nome, atual, s, f"{i:g} A{partida} × {MARGEM:g} = {ip:.2f} A, {L:g} m, queda {queda:.2f} V; {motivo}", pinos))
    return linhas


def main():
    d = json.load(open(ARQ, encoding="utf-8"))
    linhas = calcular(d)
    print(f"{'rede':14} {'antes':>6} {'agora':>6}  critério")
    for nome, antes, agora, txt, pinos in sorted(linhas, key=lambda x: (-(x[2] if isinstance(x[2], float) else 9), x[0])):
        print(f"{nome:14} {str(antes):>6} {str(agora):>6}  {txt}" + (f"; ponta no conector {pinos}" if pinos else ""))
    if "--aplicar" in sys.argv:
        for nome, _, agora, _, pinos in linhas:
            r = d["redes"][nome]
            if pinos is None:
                continue
            r["bitola"] = agora
            bp = {k: v for k, v in r.get("bitola_pinos", {}).items() if k.split(".")[0] not in LIMITE_TERMINAL}
            bp.update(pinos)
            if bp:
                r["bitola_pinos"] = bp
            else:
                r.pop("bitola_pinos", None)
        json.dump(d, open(ARQ, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("aplicado em dados/chicote.json")


if __name__ == "__main__":
    main()
