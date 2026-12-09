#!/usr/bin/env python3
"""Testes de energia da placa simples no LTspice (modelos Infineon; a BTS7008-2EPA entra como dois canais da 1EPP).

  python3 simulacao/ltspice/energia.py            # todos
  python3 simulacao/ltspice/energia.py curto_duro_COOLER buzina_20mH

Cenários:
  curto_duro_<saída>   curto de 10 mΩ na ponta do fio aos 0,10 s, com a saída ligada: pico, Tj e I²t da chave
  curto_mole_<saída>_<R>  curto resistivo (o fio encostando com mau contato): a corrente pode ficar abaixo do disparo
                       de sobrecarga (77–99 A) e a chave só desliga por temperatura, várias vezes (religamentos)
  buzina_<L>mH         buzina ligada de 0,05 a 0,15 s com a bobina de L mH: tensão de grampo e Tj da chave
O resumo vai para simulacao/ltspice/saida/energia.json; as contas de energia estão em ENERGIA.md.
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import potencia as pt  # noqa: E402

LIGA = dict(FAROL_BAIXO={}, SETA_E=dict(seta="esq"), LUZ_FREIO=dict(freio_d=1), BUZINA=dict(buzina=1), COOLER={}, ACC={})
CENS = {}
for saida, ch in LIGA.items():
    CENS[f"curto_duro_{saida}"] = dict(descricao=f"Curto de 10 mΩ em {saida} aos 0,10 s", chaves=ch,
                                       curto=(saida, 0.10, 0.01), tfim=0.45, vbat=14.2)
for saida in ("COOLER", "FAROL_BAIXO", "SETA_E"):
    for r in (0.15, 0.3, 0.6):
        CENS[f"curto_mole_{saida}_{r:g}"] = dict(descricao=f"Curto de {r:g} Ω em {saida} aos 0,10 s (mau contato)",
                                                 chaves=LIGA[saida], curto=(saida, 0.10, r), tfim=0.45, vbat=14.2)
# curto mole longo: corrente abaixo do disparo de sobrecarga; quanto tempo (e quanto I²t) até a proteção térmica cortar?
for saida in ("SETA_E", "COOLER"):
    for r in (0.45, 0.6, 1.0):
        CENS[f"mole_longo_{saida}_{r:g}"] = dict(descricao=f"Curto de {r:g} Ω em {saida} aos 0,10 s, por 4 s",
                                                 chaves=LIGA[saida], curto=(saida, 0.10, r), tfim=4.0, vbat=14.2)
for lb in (10, 20, 50):
    CENS[f"buzina_{lb}mH"] = dict(descricao=f"Buzina de 3 Ω + {lb} mH ligada de 0,05 a 0,15 s (desligamento indutivo)",
                                  chaves=dict(buzina=[(0, 0), (0.05, 1), (0.15, 0)]), l_buzina=lb * 1e-3, tfim=0.2,
                                  vbat=14.4)


def main(args):
    nomes = [a for a in args if a in CENS] or list(CENS)
    comps = pt.ler(pt.exportar(os.path.join(pt.REPO, "kicad")))
    pasta = os.path.join(pt.SAIDA, "energia")
    res = {}

    def um(n):
        cen = pt.mesclar(n, CENS[n])
        cen["descricao"] = CENS[n]["descricao"]
        net, r = pt.rodar(n, comps, True, cen=cen, pasta=pasta)
        return n, r

    with ThreadPoolExecutor(int(os.environ.get("LTSPICE_PARALELO", "3"))) as ex:
        for n, r in ex.map(um, nomes):
            med, erros, g = r
            linha = {}
            for tipo, ref, _, _ in g.sensores:
                k = ref.lower()
                if tipo == "profet" and k + "_imax" in med and med[k + "_imax"] > 0.05:
                    linha[ref] = dict(imax=round(med[k + "_imax"], 1), ifinal=round(med[k + "_imed"], 2),
                                      tj=round(med.get(k + "_tj", float("nan")), 1), i2t=round(med.get(k + "_i2t", 0), 2))
            res[n] = dict(descricao=CENS[n]["descricao"], chaves=linha, erros=erros[:3])
            print(f"{n}: " + "; ".join(f"{k} pico {v['imax']} A, final {v['ifinal']} A, Tj {v['tj']} °C, I²t {v['i2t']} A²s"
                                       for k, v in linha.items()) + (f"  ERROS {erros[:2]}" if erros else ""), flush=True)
    os.makedirs(pasta, exist_ok=True)
    json.dump(res, open(os.path.join(pt.SAIDA, "energia.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
