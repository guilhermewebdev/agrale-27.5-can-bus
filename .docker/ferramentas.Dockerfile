# Ferramentas para gerar o projeto (KiCad 9 + Python/pcbnew, Graphviz, WireViz, rsvg, ngspice + matplotlib para as simulações, CalculiX para a vibração da placa e cliente Docker para o roteamento).
# Uso: ./ferramentas.sh python3 gerar.py
FROM docker:29.8.0-cli AS docker-cli

FROM ubuntu:resolute
COPY --from=docker-cli /usr/local/bin/docker /usr/local/bin/docker
RUN apt-get update && apt-get install -y --no-install-recommends \
        kicad kicad-symbols graphviz pipx librsvg2-bin python3 git ca-certificates ngspice python3-matplotlib \
        calculix-ccx python3-numpy \
    && rm -rf /var/lib/apt/lists/*
RUN PIPX_HOME=/opt/pipx PIPX_BIN_DIR=/usr/local/bin pipx install wireviz==0.4.1
