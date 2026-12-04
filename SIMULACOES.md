# Simulações de arranjo das placas

Cada linha é uma branch `sim/*` gerada do zero por `python3 kicad/simular_arranjos.py` (roteamento, DRC e orçamento local da JLCPCB: 5 placas de cada, 2 montadas, sem frete e impostos).

Medidas por caixa: largura × comprimento das placas × altura interna da caixa (mm). Volume: soma das duas caixas.

| Branch | Completa | Medidas (traseira; frente) | Volume (cm³) | Preço (US$) |
|---|---|---|---:|---:|
| `sim/1andar-2camadas` | não | — | — | — |
| `sim/1andar-4camadas` | não | — | — | — |
| `sim/2andares-2camadas` | sim | traseira 86×74×36; frente 96×76×36 | 495 | 319.54 |
| `sim/2andares-4camadas` | sim | traseira 94×64×36; frente 100×71×36 | 476 | 361.93 |

**Escolha:** `sim/2andares-4camadas`: o menor volume (476 cm³) entre os arranjos que custam até 20% acima do mais barato (US$ 361.93).

## Conclusão (2026-12-04)

- **Placa única com peças nas duas faces não fecha o roteamento**, nem com 4 camadas: na traseira sobraram 81 a 145
  ligações sem rota nas quatro primeiras tentativas. A altura cairia de ~36 para ~29 mm, mas a disposição atual não
  deixa espaço para as trilhas. Voltar a ela só com outra disposição (peças mais espalhadas, placa maior em área).
- **4 camadas** encolheu pouco a área (−4 % de volume) por +13 % de preço, e o roteador passou trilhas de potência
  pelas camadas internas (cobre de 0,5 oz), justamente onde a verificação de corrente (`kicad/correntes.py`) mais
  reprova. Pela regra automática ficaria com 4 camadas; na prática a diferença de tamanho é pequena demais para o
  preço e para a perda de cobre nas redes de potência.
- **Fica: dois andares, 2 camadas** (`caixa-aluminio`). Reavaliar depois do cobre de reforço das redes de potência,
  que muda a ocupação das placas.
- Combinações não simuladas: um andar com peças numa face só (a traseira precisa de ~126 cm², mais que 100 × 100 mm)
  e dois andares com peças nas duas faces de cada placa (montagem padrão de duas faces nas quatro placas, mais cara e
  mais alta que a placa única).
