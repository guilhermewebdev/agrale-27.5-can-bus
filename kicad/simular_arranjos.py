"""Compara arranjos das placas (branches sim/*): para cada branch, troca para ela, roda gerar.py (uma de cada vez, pela
RAM) e guarda o tamanho (área das placas × altura interna da caixa) e o orçamento da JLCPCB. No fim volta à branch de
partida e escreve SIMULACOES.md com a tabela e a escolha.

    python3 kicad/simular_arranjos.py                  # todas as branches sim/*
    python3 kicad/simular_arranjos.py sim/a sim/b      # só estas
    python3 kicad/simular_arranjos.py --so-tabela      # só refaz a tabela com os resultados guardados

Regra de escolha (pedido do projeto): o menor conjunto pelo menor preço, e um conjunto menor vale um preço um pouco
maior. Entre os arranjos completos (rota e DRC aprovados), fica o de menor volume total entre os que custam até
TOLERANCIA acima do mais barato; empate de volume, o mais barato.
"""
import json
import os
import subprocess
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(RAIZ, "kicad", ".rota", "simulacoes")
TOLERANCIA = 0.20       # +20 % de preço aceito em troca de um conjunto menor


def git(*a):
    return subprocess.run(["git", *a], cwd=RAIZ, check=True, capture_output=True, text=True).stdout.strip()


def rodar(branch):
    git("checkout", "-q", branch)
    inicio = time.time()
    r = subprocess.run(["./ferramentas.sh", "python3", "gerar.py"], cwd=RAIZ, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    linhas = [l for l in (r.stdout + r.stderr).splitlines() if not l.startswith(("Debug", "swig")) and "Debug:" not in l]
    res = {"branch": branch, "commit": git("rev-parse", "--short", "HEAD"), "ok": r.returncode == 0,
           "minutos": round((time.time() - inicio) / 60, 1),
           "relatorio": [l for l in linhas if l.startswith(("Placa", "Trilhas", "DRC", "Orçamento", "Roteamento"))]}
    arq = os.path.join(RAIZ, "kicad", "fabricacao", "orcamento.json")
    if os.path.exists(arq) and r.returncode == 0:
        res["orcamento"] = json.load(open(arq, encoding="utf-8"))
    else:
        res["erro"] = "\n".join(linhas[-15:])
    os.makedirs(RES, exist_ok=True)
    json.dump(res, open(os.path.join(RES, branch.replace("/", "_") + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{branch}: {'ok' if res['ok'] else 'FALHOU'} em {res['minutos']} min", flush=True)
    return res


def tabela(resultados):
    linhas, completos = [], []
    for r in resultados:
        o = r.get("orcamento") or {}
        t = o.get("tamanhos", {})
        vol = sum(x["volume_cm3"] for x in t.values()) if t else None
        preco = o.get("total_separado")
        medidas = "; ".join(f"{c.split()[-1]} {x['largura_mm']:.0f}×{x['comprimento_mm']:.0f}×{x['altura_mm']:.0f}" for c, x in t.items())
        if r["ok"] and vol and preco:
            completos.append((r["branch"], vol, preco))
        linhas.append(f"| `{r['branch']}` | {'sim' if r['ok'] else 'não'} | {medidas or '—'} | "
                      f"{f'{vol:.0f}' if vol else '—'} | {f'{preco:.2f}' if preco else '—'} |")
    escolha = None
    if completos:
        barato = min(p for _, _, p in completos)
        aceitos = [c for c in completos if c[2] <= barato * (1 + TOLERANCIA)]
        escolha = min(aceitos, key=lambda c: (c[1], c[2]))
    md = ["# Simulações de arranjo das placas", "",
          "Cada linha é uma branch `sim/*` gerada do zero por `python3 kicad/simular_arranjos.py` (roteamento, DRC e "
          "orçamento local da JLCPCB: 5 placas de cada, 2 montadas, sem frete e impostos).", "",
          "Medidas por caixa: largura × comprimento das placas × altura interna da caixa (mm). Volume: soma das duas caixas.", "",
          "| Branch | Completa | Medidas (traseira; frente) | Volume (cm³) | Preço (US$) |", "|---|---|---|---:|---:|", *linhas, ""]
    if escolha:
        md += [f"**Escolha:** `{escolha[0]}`: o menor volume ({escolha[1]:.0f} cm³) entre os arranjos que custam até "
               f"{TOLERANCIA:.0%} acima do mais barato (US$ {escolha[2]:.2f}).", ""]
    return "\n".join(md)


def main():
    guardados = lambda: [json.load(open(os.path.join(RES, f), encoding="utf-8")) for f in sorted(os.listdir(RES))] if os.path.isdir(RES) else []
    if "--so-tabela" not in sys.argv:
        if git("status", "--porcelain", "--untracked-files=no"):
            sys.exit("Há mudanças não salvas: faça commit antes de trocar de branch.")
        partida = git("rev-parse", "--abbrev-ref", "HEAD")
        branches = [a for a in sys.argv[1:] if not a.startswith("-")] or \
            [b.strip().lstrip("* ") for b in git("branch", "--list", "sim/*").splitlines()]
        try:
            for b in branches:
                rodar(b)
        finally:
            git("checkout", "-q", partida)
    texto = tabela(guardados())
    open(os.path.join(RAIZ, "SIMULACOES.md"), "w", encoding="utf-8").write(texto + "\n")
    print(texto)


if __name__ == "__main__":
    main()
