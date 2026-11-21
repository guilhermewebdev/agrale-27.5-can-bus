# Agrale — projeto elétrico

| O quê | Fonte (editar aqui) | Como gerar / verificar |
|---|---|---|
| PCB da Caixa de dispositivos (fusíveis, relés, ESP32-PICO-D4) | `caixa-dispositivos/gerar_esquema.py` | `python3 gerar_esquema.py` → `caixa-dispositivos.kicad_sch`; `kicad-cli sch erc caixa-dispositivos.kicad_sch` |
| Chicote (conectores, pinos, fios, emendas) | `chicote-wireviz/chicote.yml` | `wireviz chicote.yml` → `.html`, `.svg`, `.bom.tsv` |
| Visão geral, firmware e mapa de pinos | `Elétrica agrale.drawio` | abrir no draw.io |

Visualização no navegador (com o túnel SSH das portas 3000 e 3333): http://localhost:3000/agrale.html

`chicote/` é um projeto KiCad vazio criado antes da migração e não é usado.
