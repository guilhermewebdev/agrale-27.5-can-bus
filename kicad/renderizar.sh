#!/usr/bin/env bash
# Gera as imagens da placa em kicad/renders: topo, baixo, 3D e trilhas.
# Os modelos 3D (biblioteca KiCad 9.0.9) são baixados uma vez para kicad/.rota/3d (fora do git).
# O PROFET (PG-TSDSO-14) não tem modelo na biblioteca: usa o PowerSSO-16, mesmo corpo 3,9 × 4,9 mm, só para a imagem.
#   ./kicad/renderizar.sh
set -euo pipefail
cd "$(dirname "$0")"
M=.rota/3d; URL=https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/9.0.9
grep -oE '\(model "[^"]+"' agrale.kicad_pcb | sed -E 's/\(model "//; s/"$//; s#\$\{KICAD9_3DMODEL_DIR\}/##' | sort -u |
while read -r m; do
    [ -s "$M/$m" ] && continue
    src=$m; [ "$m" = Package_SO.3dshapes/Infineon_PG-TSDSO-14-22.step ] && src=Package_SO.3dshapes/PowerSSO-16-1EP_3.9x4.9mm_P0.5mm_EP2.5x3.61mm.step
    curl -sf -o "$M/$m" --create-dirs "$URL/$src" || echo "sem modelo 3D: $m"
done
../ferramentas.sh sh -c '
R="kicad-cli pcb render --define-var KICAD9_3DMODEL_DIR=$PWD/.rota/3d --quality high"
$R -w 2400 --height 1300 -o renders/placa-topo.png agrale.kicad_pcb >/dev/null 2>&1
$R -w 2400 --height 1300 --side bottom -o renders/placa-baixo.png agrale.kicad_pcb >/dev/null 2>&1
$R -w 2000 --height 1200 --rotate "-35,0,-20" --perspective --zoom 0.9 -o renders/placa-3d.png agrale.kicad_pcb >/dev/null 2>&1
kicad-cli pcb export svg --layers F.Cu,B.Cu,Edge.Cuts,F.SilkS --mode-single --page-size-mode 2 --exclude-drawing-sheet \
    -o /tmp/trilhas.svg agrale.kicad_pcb >/dev/null 2>&1
rsvg-convert -w 2600 -b white /tmp/trilhas.svg -o renders/trilhas.png'
rm -f core.*
ls renders
