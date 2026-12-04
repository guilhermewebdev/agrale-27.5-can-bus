# Hipóteses para a caixa da frente

Estimativa com as peças reais (sem redesenhar nem rotear): área das peças × ocupação da placa atual de onde elas vêm; preço da JLCPCB pelo mesmo cálculo de `kicad/orcamento.py` (5 placas, 2 montadas). Itens fora da placa por preço típico de mercado. Gerado por `kicad/hipoteses_frente.py`.

| Hipótese | Placas (US$) | Fora da placa (US$) | Total (US$) | Caixas (placas, mm) | Fios na articulação |
|---|---:|---:|---:|---|---|
| Hoje: duas caixas com rede CAN | 319 | 113 | **432** | tras-baixo 71×87; tras-cima 70×91; frente-baixo 100×71; frente-cima 90×57 | 11 fios + cabo CAN |
| A: sem caixa na frente | 196 | 58 | **254** | traseira, andar de baixo (+ chaves da frente) 88×100; traseira, andar de cima (+ punhos e painel) 73×94 | ~25 (2 cabos multivias de 12 × 0,34 + 7 fios de potência + os 9 de hoje) |
| B: placa simples na frente | 219 | 67 | **286** | frente simples (um andar, sem ESP32) 97×69; traseira, andar de baixo 68×84; traseira, andar de cima (+ 4 entradas, reserva e alerta) 71×92 | ~15 fios (os 11 de hoje + 4 sinais), sem cabo CAN |

Por placa:

- **Hoje: duas caixas com rede CAN**: tras-baixo: 71×87 mm, US$ 75, 9 extended; tras-cima: 70×91 mm, US$ 101, 18 extended; frente-baixo: 100×71 mm, US$ 43, 2 extended; frente-cima: 90×57 mm, US$ 99, 18 extended
- **A: sem caixa na frente**: traseira, andar de baixo (+ chaves da frente): 88×100 mm, US$ 98, 10 extended; traseira, andar de cima (+ punhos e painel): 73×94 mm, US$ 98, 17 extended
- **B: placa simples na frente**: frente simples (um andar, sem ESP32): 97×69 mm, US$ 47, 3 extended; traseira, andar de baixo: 68×84 mm, US$ 75, 9 extended; traseira, andar de cima (+ 4 entradas, reserva e alerta): 71×92 mm, US$ 97, 17 extended

## Leitura (2026-12-04)

- **A (sem caixa na frente)** é a mais barata: −US$ 178 (−41 %) contra hoje. Mas o andar de baixo da traseira chega
  a ~88 × 100 mm, que **não cabe na 1590BB2** (a frente de 96 × 78 já precisou de cantos chanfrados): a traseira
  passa para uma caixa maior (ex.: Hammond 1590N1 ou 1590C, ~US$ 5–10 a mais, já sobrando no saldo). Firmware num
  ESP32 só, sem rede. A corrente dos faróis (~6 A) e das setas atravessa a articulação: 5 fios de potência de
  1,0 mm² a mais, e o terra das lâmpadas volta pelo tronco.
- **B (frente simples)** fica a −US$ 146 (−34 %): placa de um andar ~97 × 69 mm, sem ESP32, CAN, USB nem fonte de
  5 V; cabe numa caixa plástica pequena. A articulação ganha 4 fios finos e perde o cabo CAN. Perde-se o diagnóstico
  de lâmpada queimada na frente pelo firmware, o cancelamento automático das setas e a atualização da frente (não
  há firmware lá); o pisca da frente e o de trás ficam sincronizados por um fio de sinal.
- As duas tiram a rede CAN inteira (transceptores, cabo M12 e conectores de painel).
- Estimativa: as áreas saem das peças reais e da ocupação das placas atuais; roteamento, verificação de corrente e
  o cobre de reforço das redes de potência podem mudar as medidas. O próximo passo é redesenhar a escolhida e gerar
  as placas de verdade.
