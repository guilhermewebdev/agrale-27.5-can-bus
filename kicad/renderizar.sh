#!/usr/bin/env bash
# Gera as imagens das placas: topo, baixo, 3D e trilhas (caixa traseira em kicad/renders, caixa da frente em kicad/frente/renders).
# Os modelos 3D (biblioteca KiCad 9.0.9) são baixados uma vez para kicad/.rota/3d (fora do git).
# O PROFET (PG-TSDSO-14) não tem modelo na biblioteca: usa o PowerSSO-16, mesmo corpo 3,9 × 4,9 mm, só para a imagem.
#   ./kicad/renderizar.sh
set -euo pipefail
cd "$(dirname "$0")"
if [ "${1:-}" = --andares ] || [ "${1:-}" = --placa-filha ]; then
    ../ferramentas.sh sh -ec '
        pasta=""
        opcao=""
        if [ "$1" = --placa-filha ]; then
            pasta="placa-filha/"
            opcao="--placa-filha"
        fi
        python3 kicad/estudar_andares.py $opcao
        cd kicad
        for caixa in frente agrale; do
            for andar in potencia logica; do
                base=".rota/andares/$pasta$caixa/$andar"
                mkdir -p "$base"
                kicad-cli pcb render --define-var "KICAD9_3DMODEL_DIR=$PWD/.rota/3d" --quality high \
                    -w 1800 --height 1200 -o "$base/placa-topo.png" "$base.kicad_pcb"
                kicad-cli pcb render --define-var "KICAD9_3DMODEL_DIR=$PWD/.rota/3d" --quality high \
                    -w 1800 --height 1200 --rotate "-35,0,-20" --perspective --zoom 0.72 \
                    -o "$base/placa-3d.png" "$base.kicad_pcb"
            done
        done
    ' render "$1"
    exit
fi
M=.rota/3d; URL=https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/9.0.9
cat agrale.kicad_pcb frente/frente.kicad_pcb | grep -oE '\(model "[^"]+"' | sed -E 's/\(model "//; s/"$//; s#\$\{KICAD9_3DMODEL_DIR\}/##' | sort -u |
while read -r m; do
    [ -s "$M/$m" ] && continue
    src=$m; [ "$m" = Package_SO.3dshapes/Infineon_PG-TSDSO-14-22.step ] && src=Package_SO.3dshapes/PowerSSO-16-1EP_3.9x4.9mm_P0.5mm_EP2.5x3.61mm.step
    curl -sf -o "$M/$m" --create-dirs "$URL/$src" || echo "sem modelo 3D: $m"
done
# as duas placas em paralelo (um contêiner para cada)
for P in agrale.kicad_pcb:renders frente/frente.kicad_pcb:frente/renders; do
    pcb=${P%%:*}; out=${P##*:}; mkdir -p "$out"
    ../ferramentas.sh sh -c "cd $PWD
R='kicad-cli pcb render --define-var KICAD9_3DMODEL_DIR=$PWD/.rota/3d --quality high'
\$R -w 2400 --height 1300 -o $out/placa-topo.png $pcb >/dev/null 2>&1
\$R -w 2400 --height 1300 --side bottom -o $out/placa-baixo.png $pcb >/dev/null 2>&1
\$R -w 2000 --height 1200 --rotate '-35,0,-20' --perspective --zoom 0.72 -o $out/placa-3d.png $pcb >/dev/null 2>&1
kicad-cli pcb export svg --layers F.Cu,In1.Cu,In2.Cu,B.Cu,Edge.Cuts,F.SilkS --mode-single --page-size-mode 2 --exclude-drawing-sheet \
    -o $out/trilhas.svg $pcb >/dev/null 2>&1
rsvg-convert -w 2600 -b white $out/trilhas.svg -o $out/trilhas.png && rm -f $out/trilhas.svg" &
done
wait
rm -f core.* frente/core.*
ls renders frente/renders
