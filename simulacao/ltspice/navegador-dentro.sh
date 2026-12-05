#!/bin/sh
# Dentro do container: tela virtual, janelas, LTspice aberto na pasta do projeto e o noVNC servindo a tela na porta 6080.
export DISPLAY=:1
Xvfb :1 -screen 0 1680x1000x24 >/dev/null 2>&1 &
sleep 1
openbox >/dev/null 2>&1 &
x11vnc -display :1 -forever -shared -nopw -localhost -rfbport 5900 -quiet >/dev/null 2>&1 &
cd /r/simulacao/ltspice
# reabre o LTspice se for fechado
( while true; do wine /opt/ltspice/LTspice.exe >/dev/null 2>&1; sleep 1; done ) &
exec websockify --web /usr/share/novnc 6080 localhost:5900
