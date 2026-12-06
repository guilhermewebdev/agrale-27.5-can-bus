#!/usr/bin/env bash
# Roda um comando dentro da imagem de ferramentas do projeto (KiCad, WireViz, Graphviz…), com a pasta do projeto
# montada no mesmo caminho e acesso ao Docker (usado pelo roteamento das trilhas). PYTHONHASHSEED fixo: a mesma fonte
# gera sempre a mesma disposição (e reaproveita as trilhas já calculadas).
#   ./ferramentas.sh python3 gerar.py
set -euo pipefail
cd "$(dirname "$0")"
IMAGEM=agrale-ferramentas
docker image inspect "$IMAGEM" >/dev/null 2>&1 || docker build -t "$IMAGEM" -f .docker/ferramentas.Dockerfile .docker
SOCK=/var/run/docker.sock
exec docker run --rm -i \
    -u "$(id -u):$(id -g)" --group-add "$(stat -c %g "$SOCK")" \
    -v "$SOCK:$SOCK" -v "$PWD:$PWD" -w "$PWD" -e HOME=/tmp -e PYTHONHASHSEED=0 -e FREEROUTING_PARALELO -e FREEROUTING_PARALELO_TESTE -e FREEROUTING_RESERVA_GB -e FREEROUTING_GB \
    "$IMAGEM" "$@"
