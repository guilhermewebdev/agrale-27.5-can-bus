#!/bin/sh
# Roda uma netlist no LTspice (container agrale-ltspice, Wine sem janela). Os resultados de .meas saem no .log ao lado
# da netlist; com -ascii o .raw sai em texto (lido por ler_raw.py).
#   simulacao/ltspice/ltspice.sh simulacao/ltspice/saida/teste.net
set -e
repo=$(cd "$(dirname "$0")/../.." && pwd)
net=$(realpath "$1")
case "$net" in "$repo"/*) ;; *) echo "a netlist tem que estar dentro do repositório" >&2; exit 1 ;; esac
rel=${net#"$repo"/}
# roda como root (o Wine exige ser dono do prefixo /opt/wine) e devolve os arquivos gerados ao usuário
docker run --rm -v "$repo:/r" -w "/r/$(dirname "$rel")" agrale-ltspice sh -c '
    b=$(basename "$1"); s=${b%.*}
    xvfb-run -a timeout 1800 wine /opt/ltspice/LTspice.exe -b -ascii "$b" >/dev/null 2>&1 || true
    wineserver -k 2>/dev/null || true
    chown "$2" "$s".* 2>/dev/null || true' _ "$rel" "$(id -u):$(id -g)"
log="${net%.*}.log"
# o LTspice grava o .log em UTF-16 ou UTF-8 conforme a versão: deixa sempre em UTF-8
[ -f "$log" ] && python3 -c '
import sys; p = sys.argv[1]; d = open(p, "rb").read()
t = d.decode("utf-16") if d[:2] in (b"\xff\xfe", b"\xfe\xff") or d[1:2] == b"\0" else d.decode("utf-8", "replace")
open(p, "w", encoding="utf-8").write(t.replace("\r", ""))' "$log"
cat "$log" 2>/dev/null || { echo "LTspice não gerou o .log" >&2; exit 1; }
