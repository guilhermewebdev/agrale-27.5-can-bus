#!/usr/bin/env python3
"""Para onde vai a energia da placa simples ("ladrão de joules"): potência média de cada peça da placa no LTspice.

  python3 simulacao/ltspice/consumo.py              # repouso (chave desligada) e funcionando (chave ligada)
  python3 simulacao/ltspice/consumo.py ligada

Mede a corrente da bateria e a potência média de cada resistor, diodo, MOSFET, do regulador e de cada canal das chaves
(queda × corrente) na janela final do cenário, e separa o que vai para as cargas (lâmpadas, ventoinha, chicote) do que
fica na placa. O resultado vai para simulacao/ltspice/saida/consumo.json.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import potencia as pt  # noqa: E402

CENS = {
    "repouso": dict(descricao="Chave desligada: o que a placa puxa da bateria parada", chaves=dict(ignicao=0, motor=0),
                    tfim=0.3, vbat=12.8),
    "ligada": dict(descricao="Chave ligada, motor quente (ventoinha desligada), farol baixo e ACC acesos, 14,2 V",
                   tfim=0.6, vbat=14.2, tmotor=90),
}


def v(a, b):
    """Diferença de tensão sem citar o nó 0 (o LTspice recusa V(0,x))."""
    va = "0" if a == "0" else f"V({a})"
    vb = "" if b == "0" else f"-V({b})"
    return f"({va}{vb})"


def medidas(g, t0, t1):
    """(nome, expressão de potência) de cada peça da placa."""
    m = []
    for l in g.linhas:
        tk = l.split()
        if not tk:
            continue
        nome = tk[0]
        if re.match(r"^(RR\d|RRV|DD\d)", nome):
            m.append((nome[1:], f"{v(tk[1], tk[2])}*I({nome})"))
        elif re.match(r"^MQ\d", nome):
            m.append((nome[1:], f"{v(tk[1], tk[3])}*Id({nome})"))
        elif re.match(r"^Vi_U\d_[01]$", nome):
            ref = nome[3:]
            m.append((ref, f"{v('BATp', tk[1])}*I({nome})"))
        elif nome == "BU5_i":
            m.append(("U5", "(V(t_VLOG_F)-V(t_p5V))*I(VU5_o)+V(t_VLOG_F)*3m"))
    linhas = [f".meas tran p_{n.lower()} AVG {e} FROM {t0} TO {t1}" for n, e in m]
    return linhas


def main(args):
    nomes = [a for a in args if a in CENS] or list(CENS)
    comps = pt.ler(pt.exportar(os.path.join(pt.REPO, "kicad")))
    pasta = os.path.join(pt.SAIDA, "consumo")
    os.makedirs(pasta, exist_ok=True)
    res = {}
    for n in nomes:
        cen = pt.mesclar(n, CENS[n])
        cen["descricao"] = CENS[n]["descricao"]
        g = pt.Gerador(comps, cen).gerar()
        g.pasta = pasta
        t1 = cen["tfim"]
        t0 = round(t1 * 0.5, 3)
        g.linhas += [".save I(R*) I(D*) Id(M*)"] + medidas(g, t0, t1)
        g.linhas.append(f".meas tran i_bat AVG -I(VE32) FROM {t0} TO {t1}")
        net = os.path.join(pasta, n + ".net")
        open(net, "w", encoding="utf-8").write(g.texto(n))
        subprocess.run([os.path.join(pt.AQUI, "ltspice.sh"), net], stdout=subprocess.DEVNULL, check=False)
        med = pt.ler_log(net[:-4] + ".log")
        pecas = sorted(((k[2:], v) for k, v in med.items() if k.startswith("p_")), key=lambda kv: -abs(kv[1]))
        total = sum(v for _, v in pecas)
        res[n] = dict(descricao=cen["descricao"], vbat=cen["vbat"], i_bat=med.get("i_bat"), placa_w=total,
                      pecas={k: v for k, v in pecas})
        print(f"\n=== {n}: {cen['descricao']}")
        print(f"  bateria: {med.get('i_bat', float('nan')) * 1e3:.3f} mA; na placa: {total * 1e3:.1f} mW")
        for k, v in pecas[:20]:
            print(f"  {k:8} {v * 1e3:9.3f} mW")
    json.dump(res, open(os.path.join(pt.SAIDA, "consumo.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
