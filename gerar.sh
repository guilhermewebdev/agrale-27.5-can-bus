#!/usr/bin/env bash
# Gera tudo (esquema, placas, roteamento, fabricação, orçamento, vibração, quadro impresso) e atualiza o visualizador (servidor da porta
# 3000, que lê kicad/ e chicote-montagem/ direto): imagens das placas em kicad/renders.
#   ./gerar.sh            (mesmos argumentos do gerar.py)
set -uo pipefail
cd "$(dirname "$0")"
./ferramentas.sh python3 gerar.py "$@"
st=$?
./ferramentas.sh python3 kicad/orcamento.py >/dev/null 2>&1 || true
# quadro impresso: o .scad sai das placas (furos, contornos), então muda junto com elas
{ ./ferramentas.sh python3 kicad/quadro.py && ./ferramentas.sh python3 kicad/quadro.py --stl; } </dev/null >/dev/null 2>&1 \
    || echo "aviso: o quadro impresso não foi atualizado (kicad/quadro.py)"
./kicad/renderizar.sh >/dev/null 2>&1 && echo "Visualizador atualizado: http://localhost:3000/kicanvas/imagens.html" \
    || echo "aviso: imagens das placas não foram atualizadas (kicad/renderizar.sh)"
exit $st
