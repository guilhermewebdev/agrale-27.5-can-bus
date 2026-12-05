#!/bin/sh
# Instala o LTspice (Analog Devices, gratuito) no seu Linux com Wine, num prefixo separado (não mexe no seu ~/.wine),
# e cria o comando "ltspice-agrale". O instalador .msi oficial trava no Wine, então os arquivos são extraídos do pacote
# com o msiextract, como na imagem Docker do projeto.
#
#   simulacao/ltspice/instalar-linux.sh          # instala (uma vez)
#   ltspice-agrale                               # abre o LTspice
#   ltspice-agrale simulacao/ltspice/exemplos/bancada_infineon_bts7008.net
#
# Precisa de: wine (64 bits), msiextract (pacote msitools) e curl. Os modelos da Infineon vão em
# simulacao/ltspice/modelos-infineon/ (ver README.md); as netlists do projeto apontam para lá.
set -e
falta=""
for c in wine msiextract curl; do command -v $c >/dev/null 2>&1 || falta="$falta $c"; done
if [ -n "$falta" ]; then
    echo "Faltam:$falta. Instale com, por exemplo:"
    echo "  Debian/Ubuntu: sudo apt install wine64 wine msitools curl"
    echo "  Fedora:        sudo dnf install wine msitools curl"
    echo "  Arch:          sudo pacman -S wine msitools curl"
    echo "  NixOS:         nix-shell -p wineWowPackages.stable msitools curl --run $0"
    exit 1
fi
if [ -z "$DISPLAY" ] && [ -z "$WAYLAND_DISPLAY" ]; then
    # sem tela o Wine cria o prefixo sem o driver de vídeo e o LTspice fecha sozinho depois
    echo "Rode numa sessão gráfica (terminal do desktop), não por SSH sem tela."; exit 1
fi
BASE=${XDG_DATA_HOME:-$HOME/.local/share}/agrale-ltspice
export WINEPREFIX="$BASE/wine" WINEARCH=win64 WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml="
mkdir -p "$BASE"
echo "Baixando o LTspice (~140 MB)…"
curl -fL -o "$BASE/LTspice64.msi" https://ltspice.analog.com/software/LTspice64.msi
rm -rf "$BASE/x" "$BASE/ltspice"; mkdir -p "$BASE/x"
(cd "$BASE/x" && msiextract "$BASE/LTspice64.msi" >/dev/null)
mv "$BASE/x/APPDIR:." "$BASE/ltspice"; rm -rf "$BASE/x" "$BASE/LTspice64.msi"
wineboot -u >/dev/null 2>&1 || true
# responde "não" ao pedido de envio de dados de uso que aparece na primeira abertura
u=$(wine cmd /c echo %USERNAME% 2>/dev/null | tr -d '\r')
mkdir -p "$WINEPREFIX/drive_c/users/$u/AppData/Roaming"
ini="$WINEPREFIX/drive_c/users/$u/AppData/Roaming/LTspice.ini"
[ -f "$ini" ] || printf '[Options]\r\nCaptureAnalytics=false\r\n' > "$ini"
mkdir -p "$HOME/.local/bin"
cat > "$HOME/.local/bin/ltspice-agrale" <<EOS
#!/bin/sh
export WINEPREFIX="$WINEPREFIX" WINEARCH=win64 WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml="
# arquivos viram caminhos do Windows (Z:\...); opções como -b passam como estão
for a in "\$@"; do shift; if [ -e "\$a" ]; then set -- "\$@" "\$(winepath -w "\$a")"; else set -- "\$@" "\$a"; fi; done
exec wine "$BASE/ltspice/LTspice.exe" "\$@"
EOS
chmod +x "$HOME/.local/bin/ltspice-agrale"
echo "Pronto. Abra com: ltspice-agrale   (se o comando não for achado, ponha ~/.local/bin no PATH)"
echo "Na primeira abertura o LTspice desempacota a biblioteca padrão (alguns segundos)."
