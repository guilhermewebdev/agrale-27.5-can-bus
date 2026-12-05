#!/usr/bin/env python3
"""Painel interativo da simulação: você escolhe chaves, firmware, bateria e curtos numa página; o servidor gera a
netlist a partir do esquema do KiCad (potencia.py), roda no LTspice com os modelos oficiais e devolve medidas e curvas.

  python3 simulacao/ltspice/painel.py            # http://localhost:8090 (de outro computador: ssh -L 8090:localhost:8090)
  python3 simulacao/ltspice/painel.py --kicad <pasta kicad>

Uma simulação por vez (cada uma usa ~8 núcleos); os pedidos esperam na fila. Cada rodada fica salva em
simulacao/ltspice/saida/painel/ (.net para abrir no LTspice, .raw, .log).
"""
import http.server
import json
import os
import re
import struct
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import potencia as pt  # noqa: E402

PASTA = os.path.join(pt.SAIDA, "painel")
TRAVA = threading.Lock()
ESTADO = dict(comps=None, rodando=None, fila=0)


def ler_raw(caminho):
    """.raw binário do LTspice (transiente): devolve nomes e colunas (listas de float)."""
    d = open(caminho, "rb").read()
    fim = d.find("Binary:\n".encode("utf-16-le"))
    if fim < 0:
        raise ValueError("raw sem dados binários")
    cab = d[:fim].decode("utf-16-le")
    dados = d[fim + len("Binary:\n".encode("utf-16-le")):]
    nv = int(re.search(r"No\. Variables:\s*(\d+)", cab).group(1))
    np_ = int(re.search(r"No\. Points:\s*(\d+)", cab).group(1))
    dupla = "double" in re.search(r"Flags:(.*)", cab).group(1)
    nomes = [l.split("\t")[2] for l in cab.split("\nVariables:\n")[1].split("\n") if l.count("\t") >= 3]
    nomes = nomes[:nv]
    passo = 8 * nv if dupla else 8 + 4 * (nv - 1)
    np_ = min(np_, len(dados) // passo)
    cols = [[0.0] * np_ for _ in range(nv)]
    fmt = "<" + ("d" * nv if dupla else "d" + "f" * (nv - 1))
    for i, linha in enumerate(struct.iter_unpack(fmt, dados[:np_ * passo])):
        for k, x in enumerate(linha):
            cols[k][i] = x
    cols[0] = [abs(t) for t in cols[0]]
    return nomes, cols


def reduzir(t, y, n=1500):
    """Até n pontos, guardando mínimo e máximo de cada faixa (os picos não somem)."""
    if len(t) <= n:
        return t, y
    tt, yy, k = [], [], len(t) / (n / 2)
    for j in range(n // 2):
        a, b = int(j * k), max(int((j + 1) * k), int(j * k) + 1)
        seg = range(a, min(b, len(t)))
        i1 = min(seg, key=lambda i: y[i]); i2 = max(seg, key=lambda i: y[i])
        for i in sorted({i1, i2}):
            tt.append(t[i]); yy.append(y[i])
    return tt, yy


def simular(pedido):
    cen = pt.mesclar(None, dict(descricao="Painel: " + pedido.get("descricao", "rodada manual"),
                                vbat=float(pedido.get("vbat", 12.8)), tamb=float(pedido.get("tamb", 25)),
                                tfim=min(2.0, max(0.02, float(pedido.get("tfim", 0.3)))),
                                chaves=pedido.get("chaves", {}), esp=pedido.get("esp", {}),
                                curto=pedido.get("curto")))
    nome = time.strftime("%Y%m%d-%H%M%S")
    ESTADO["fila"] += 1
    with TRAVA:
        ESTADO["fila"] -= 1
        ESTADO["rodando"] = nome
        try:
            t0 = time.time()
            net, (res, erros, g) = pt.rodar(nome, ESTADO["comps"], True, cen, PASTA)
            dur = time.time() - t0
        finally:
            ESTADO["rodando"] = None
    sens = []
    for tipo, ref, expr, lim in g.sensores:
        k = ref.lower()
        c = ESTADO["comps"].get(ref, {})
        saida = next((pt.no(r) for pn, r in c.get("pinos", {}).items() if c["nomes"].get(pn) == "OUT"), "")
        sens.append(dict(tipo=tipo, ref=ref, expr=expr, lim=lim, saida=saida, valor=c.get("valor", ""), imax=res.get(k + "_imax"), imed=res.get(k + "_imed"),
                         tj=res.get(k + "_tj"), vmin=res.get(f"esp_{k}_vmin"), vmax=res.get(f"esp_{k}_vmax")))
    trilhos = {x: (res.get(f"v_{x.lower()}_min"), res.get(f"v_{x.lower()}_max"))
               for x in ("BATp", "t_IGN", "ACC", "FRENTE_12V", "f_p12F", "t_p5V", "t_p3V3")}
    return dict(id=nome, duracao=round(dur, 1), erros=erros, sensores=sens, trilhos=trilhos, fora=g.fora,
                origem=g.origem, net=os.path.relpath(net, pt.REPO))


def curvas(rid, sinais):
    raw = os.path.join(PASTA, re.sub(r"[^0-9-]", "", rid) + ".raw")
    nomes, cols = ler_raw(raw)
    idx = {n.lower(): i for i, n in enumerate(nomes)}
    out = {}
    for s in sinais:
        i = idx.get(s.lower())
        if i is not None:
            t, y = reduzir(cols[0], cols[i])
            out[nomes[i]] = dict(t=t, y=y)
    return dict(sinais=out, todos=nomes[1:])


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def responder(self, obj, tipo="application/json", cod=200):
        b = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(cod); self.send_header("Content-Type", tipo); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self.responder(open(os.path.join(AQUI, "painel.html"), "rb").read(), "text/html; charset=utf-8")
        if self.path == "/api/info":
            return self.responder(dict(base=pt.BASE, cenarios={k: pt.mesclar(k) for k in pt.CENARIOS},
                                       rodando=ESTADO["rodando"], fila=ESTADO["fila"],
                                       redes=sorted({pt.no(r) for c in ESTADO["comps"].values() for r in c["pinos"].values()} - {"0"})))
        if self.path.startswith("/arquivo/"):
            f = os.path.join(PASTA, os.path.basename(self.path))
            if os.path.exists(f) and f.endswith((".net", ".log")):
                return self.responder(open(f, "rb").read(), "text/plain; charset=utf-8")
        self.responder({"erro": "não encontrado"}, cod=404)

    def do_POST(self):
        pedido = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        try:
            if self.path == "/api/simular":
                return self.responder(simular(pedido))
            if self.path == "/api/curvas":
                return self.responder(curvas(pedido["id"], pedido.get("sinais", [])))
        except Exception as e:  # noqa: BLE001
            return self.responder({"erro": f"{type(e).__name__}: {e}"}, cod=500)
        self.responder({"erro": "não encontrado"}, cod=404)


def main(args):
    pasta = args[args.index("--kicad") + 1] if "--kicad" in args else os.path.join(pt.REPO, "kicad")
    porta = int(args[args.index("--porta") + 1]) if "--porta" in args else 8090
    print("exportando a netlist do KiCad…", flush=True)
    ESTADO["comps"] = pt.ler(pt.exportar(pasta))
    os.makedirs(PASTA, exist_ok=True)
    print(f"painel em http://localhost:{porta}", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", porta), H).serve_forever()


if __name__ == "__main__":
    main(sys.argv[1:])
