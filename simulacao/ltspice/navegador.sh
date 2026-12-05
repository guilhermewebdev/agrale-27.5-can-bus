#!/bin/sh
# Abre o LTspice (com os modelos da Infineon) numa página: http://localhost:6080/vnc.html
# Só escuta no próprio servidor (127.0.0.1); de outro computador use o túnel: ssh -L 6080:localhost:6080 <servidor>
# O repositório inteiro aparece no LTspice como a unidade Z: (Z:\r\simulacao\ltspice\...). Parar: docker stop agrale-ltspice-web
set -e
aqui=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$aqui/../.." && pwd)
docker build -q -t agrale-ltspice-web -f "$aqui/Dockerfile.web" "$aqui" >/dev/null
docker rm -f agrale-ltspice-web >/dev/null 2>&1 || true
docker run -d --name agrale-ltspice-web -p 127.0.0.1:6080:6080 -v "$repo:/r" agrale-ltspice-web >/dev/null
echo "LTspice no navegador: http://localhost:6080/vnc.html?autoconnect=1&resize=remote"
