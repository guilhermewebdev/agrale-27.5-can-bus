#!/usr/bin/env python3
"""Robustez no LTspice (modelos Infineon): bateria invertida, partida a frio das lâmpadas e curto com resistência longo,
com a temperatura do fio do chicote calculada a partir da corrente.

  python3 simulacao/ltspice/robustez.py                 # todos
  python3 simulacao/ltspice/robustez.py inversao frio   # só os que têm esses nomes

Resumo em simulacao/ltspice/saida/robustez.json.
"""
import json
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import potencia as pt  # noqa: E402
from energia import LIGA  # noqa: E402

# fio automotivo FLRY-B: mm² -> (mΩ/m a 20 °C, diâmetro externo em mm)
FIO = {0.5: (37.1, 1.6), 0.75: (24.7, 1.9), 1.0: (18.5, 2.1), 1.5: (12.7, 2.4), 2.5: (7.6, 3.0)}
H_AR = 20.0          # W/m²K: convecção natural + radiação de um fio fino ao ar (1 mm² dá ~19 A com +65 °C, como as tabelas)
FEIXE = 2.0          # no chicote enrolado o fio esquenta ~2× mais que solto
T_AMB = 40.0         # °C embaixo do banco, motor quente
T_MAX_FIO = 105.0    # °C: classe do FLRY-B (PVC)

CENS = {
    "inversao_chave_ligada": dict(descricao="Bateria ligada invertida (−12,8 V), chave ligada", vbat=-12.8, tfim=0.02),
    "inversao_chave_desligada": dict(descricao="Bateria ligada invertida (−12,8 V), chave desligada", vbat=-12.8,
                                     tfim=0.02, chaves=dict(ignicao=0, motor=0)),
    "frio_tudo": dict(descricao="−20 °C, 14,4 V: farol alto, freio, seta e buzina ligando juntos (lâmpadas frias)",
                      vbat=14.4, tamb=-20, tfim=0.6, chaves=dict(farol="alto", freio_d=1, seta="esq", buzina=1)),
    "frio_baixo": dict(descricao="−20 °C, 14,4 V: farol baixo, ventoinha e ACC (lâmpadas frias)", vbat=14.4, tamb=-20,
                       tfim=0.6, tmotor=101),
}
# bitolas do chicote depois do critério CURTO_MOLE (chicote-montagem/bitolas.py, 2026-12-10)
for saida, r, bit in (("FAROL_BAIXO", 1.0, 1.5), ("FAROL_BAIXO", 1.5, 1.5), ("COOLER", 1.0, 1.5), ("COOLER", 1.5, 1.5),
                      ("ACC", 1.5, 1.0), ("ACC", 2.5, 1.0), ("LUZ_FREIO", 1.5, 1.0)):
    CENS[f"longo_{saida}_{r:g}"] = dict(descricao=f"Curto de {r:g} Ω em {saida} por 30 s (fio de {bit} mm²)",
                                        chaves=LIGA[saida], curto=(saida, 0.10, r), tfim=30.0, vbat=14.2, bitola=bit,
                                        tmotor=101)


def t_fio(i_rms, mm2):
    """Temperatura final do fio (solto e no feixe) com a corrente eficaz i_rms; a resistência sobe com a temperatura."""
    r20, d = FIO[mm2]
    res = []
    for k in (1.0, FEIXE):
        t = T_AMB
        for _ in range(50):
            r = r20 * 1e-3 * (1 + 0.00393 * (t - 20))
            t_novo = T_AMB + k * i_rms ** 2 * r / (H_AR * math.pi * d * 1e-3)
            if t_novo > 400:
                return [999, 999]
            t = 0.5 * t + 0.5 * t_novo
        res.append(t)
    return res


def main(args):
    nomes = [n for n in CENS if not args or any(a in n for a in args)]
    comps = pt.ler(pt.exportar(os.path.join(pt.REPO, "kicad")))
    pasta = os.path.join(pt.SAIDA, "robustez")
    out = {}

    def um(n):
        cen = pt.mesclar(n, {k: v for k, v in CENS[n].items() if k != "bitola"})
        cen["descricao"] = CENS[n]["descricao"]
        return n, pt.rodar(n, comps, True, cen=cen, pasta=pasta)[1]
    with ThreadPoolExecutor(int(os.environ.get("LTSPICE_PARALELO", "3"))) as ex:
        for n, (med, erros, g) in ex.map(um, nomes):
            c = CENS[n]
            linha = {"descricao": c["descricao"], "erros": erros[:3]}
            for tipo, ref, _, lim in g.sensores:
                k = ref.lower()
                if k + "_imax" not in med:
                    continue
                if tipo == "profet" and med[k + "_imax"] > 0.05:
                    linha[ref] = dict(pico=round(med[k + "_imax"], 1), final=round(med[k + "_imed"], 2),
                                      tj=round(med.get(k + "_tj", float("nan")), 1), i2t=round(med.get(k + "_i2t", 0), 1))
                elif tipo in ("fusivel", "bateria", "curto", "polyfuse") and abs(med[k + "_imax"]) > 0.05:
                    linha[ref] = dict(tipo=tipo, pico=round(med[k + "_imax"], 1), final=round(med[k + "_imed"], 2),
                                      i2t=round(med.get(k + "_i2t", 0), 1))
            if "bitola" in c:
                # o fio leva a corrente do canal (lâmpada/carga + curto): a média do canal mais carregado no fim
                canais = [v for k, v in linha.items() if isinstance(v, dict) and "tj" in v]
                if canais:
                    i_rms = max(v["final"] for v in canais)
                    solto, feixe = t_fio(i_rms, c["bitola"])
                    linha["fio"] = dict(i_canal=round(i_rms, 1), solto=round(solto), feixe=round(feixe),
                                        ok=feixe <= T_MAX_FIO)
            out[n] = linha
            print(f"\n[{n}] {c['descricao']}" + (f"  ERROS {erros[:2]}" if erros else ""))
            for k, v in linha.items():
                if isinstance(v, dict):
                    print(f"  {k}: {v}")
    json.dump(out, open(os.path.join(pt.SAIDA, "robustez.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
