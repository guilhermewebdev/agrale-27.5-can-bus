# Revisão de proteções: cenários de falha

Revisão do projeto com a caixa da frente simples (branch `frente-simples`). Para cada cenário: o que acontece hoje, se
há dano e o que mudar. Prioridade: **alta** = dano provável num erro comum; **média** = dano num defeito plausível da
fiação; **baixa** = aceitável como está.

## O que já protege

| Proteção | Onde | Contra |
|---|---|---|
| Fusível principal 25 A | junto do borne + da bateria | curto no cabo da bateria e na placa traseira |
| PROFET+2 (U3–U7, U14, U22, U23 atrás; U203–U208 na frente) | todas as saídas de potência | curto à massa ou sobrecarga: limitam a corrente e desligam por temperatura, religando sozinhas |
| SMBJ33A (D9) | entrada de 12 V das duas caixas | surtos curtos da linha |
| 1N4007 (D1) + SMBJ18A (D3) | 12 V da lógica, nas duas caixas | bateria invertida (bloqueia) e picos na lógica |
| PTC 0,5 A (F7) | saída AUX | curto no AUX |
| Entradas com divisor + 2N7002 (Q50–Q55) | punhos, sensores, sinais da frente | simuladas até 33 V e com tensão invertida (porta no máximo ±20 V) |
| Divisor 100k + zener 12 V | sinal do estator | fase com dezenas de volts |
| USBLC6 (U21) | USB de gravação | descarga eletrostática |

## Cenários

### 1. Conector trocado na caixa da frente: **alta**

Os conectores J7 (farol), J9 (painel, ACC_F) e J11 (punho direito) são **todos do mesmo tamanho**: Mini-Fit Jr. de 4
posições (2 × 2), mesmo usando 3 ou 4 vias. Na hora de montar ou de mexer na moto, qualquer um encaixa no lugar do outro.

| Plugue → encaixado em | Resultado |
|---|---|
| farol → J9 | os dois filamentos (~115 W) ficam no ACC_F. A chave U208 aguenta, mas as **trilhas do ACC_F são dimensionadas para ~1 A**: aquecem muito antes de a chave limitar |
| farol → J11 | filamento no ACC_F (mesmo problema) e no fio de corte da CDI: o motor não pega |
| punho direito → J7 | o terra do punho cai na saída do farol baixo: curto, a chave limita (sem dano). O farol não acende |
| painel → J7 | o painel recebe as saídas do farol (sem dano) |

Os de 2 vias (J8 posição, J13 e J14 setas) também se trocam entre si, mas sem dano: a posição usa o pino 2 e as setas o
pino 1, então um plugue no lugar errado só deixa a lâmpada apagada. Na caixa traseira todos os conectores têm tamanhos
diferentes (12, 6 e 8 vias, mais o cabo da bateria soldado): não há troca possível.

**Proposta:** tamanhos diferentes para J7, J9 e J11 dentro da caixa da frente (por exemplo J9 com 2 vias, se o painel
aceitar juntar os fios, ou Micro-Fit em J9/J11, que não encaixa no Mini-Fit do farol), ou uma pinagem em que qualquer
troca entre eles fique inofensiva. A primeira opção é mais garantida.

### 2. Curto na fiação das luzes do painel: **média-alta**

As luzes de reserva, óleo, neutro e alerta são acionadas por transistores simples na traseira: Q41/Q42 (reserva, pelo
positivo) e Q31–Q33 (óleo, neutro, alerta, pelo negativo). **Nenhum deles tem proteção contra curto.**

- Fio de óleo, neutro ou alerta encostado no 12 V com a luz acesa: o transistor (AO3400) faz curto entre o 12 V e a
  massa. Só a chave ACC_F da frente limita a corrente, num valor que queima o AO3400.
- Fio da reserva encostado na massa: o Q42 liga o +12F da lógica direto na massa e queima o Q42 ou o D1. A lógica
  (ESP32) cai junto.

**Proposta:** chaves protegidas no lugar dos transistores simples, por exemplo HITFET (BSP76 ou similar, ~US$ 0,40) no
lado negativo, e uma chave PROFET pequena ou um PTC de 0,2 A na reserva. Custo baixo, e um curto no painel deixa de
derrubar a caixa traseira.

### 3. Fio do mostrador de combustível encostado no 12 V: **média**

O sensor virtual (MOST_SIG) é uma escada de resistores de 23,7 Ω com transistores (Q20–Q27) para a massa. Com o fio
encostado no 12 V e um degrau baixo ligado, a corrente passa de 0,5 A: queima o resistor de 0,5 W ou o AO3400.

**Proposta:** PTC de 0,1–0,2 A em série no MOST_SIG. A resistência do PTC (uns ohms) entra como desvio fixo da
escala, compensado no firmware.

### 4. Fio do termômetro encostado no 12 V: **média**

- **Hoje:** o sinal do sensor (NTC) vai direto à entrada do amplificador U9 (MCP6001, máximo 3,6 V). Com 12 V no fio,
  o U9 queima. Pelo R1 (220 Ω), uns 40 mA voltam para o 3,3 V, que pode subir e afetar o ESP32.
- **Encostado na massa** (o defeito mais comum): sem dano; o firmware lê "sensor em curto".
- **Por que não serve um PTC aqui:** o sensor tem só ~2 Ω a 100 °C, e o PTC estragaria a medida.

**Proposta:** resistor de 1 kΩ entre o fio e a entrada do U9 (não muda a leitura: a entrada não puxa corrente) e um
supressor de 3,3 V na linha de 3,3 V para segurar a volta de corrente.

### 5. Regulador de tensão da moto com defeito (sobretensão contínua): **média**

Nas motos, o regulador-retificador costuma falhar deixando a tensão subir (17–25 V ou mais, por bastante tempo).

- O SMBJ18A (D3) da lógica começa a conduzir por volta de 20 V. Com sobretensão contínua ele esquenta e pode entrar em
  curto, o que derruba a lógica. A lógica sai do IGN (D1).
- O pisca (TLC555, na traseira) fica no +5 V do buck, fora do alcance da sobretensão.
- As chaves PROFET operam até 28 V.

**Proposta (sem custo de peças):** o firmware já mede a bateria (ADC_VBAT). Acima de ~16,5 V por mais de alguns
segundos, desligar as cargas não essenciais (ventoinha, buzina, frente) e acender a luz de alerta. Assim o dono
percebe o regulador ruim antes de perder a bateria e as lâmpadas.

### 6. Bateria ligada invertida: **baixa (aceitável)**

- O SMBJ33A (D9) de entrada conduz direto, e o fusível principal de 25 A queima: estado seguro e conhecido.
- A lógica das duas caixas fica protegida pelo D1, e as entradas aceitam tensão invertida.
- Depois de um evento desses, conferir o D9 e trocar se tiver entrado em curto.

**Não recomendado:** trocar o D9 por um bidirecional para não queimar o fusível. Assim a tensão invertida ficaria
alimentando as cargas pelos diodos internos das chaves (a ventoinha, com 8 A, esquentaria a U6).

### 7. Curtos nas saídas de potência: **baixa (protegido)**

Lâmpadas, ventoinha, buzina, setas, freio e o 12 V da frente:
- **Curto à massa:** a chave limita a corrente, desliga por temperatura e religa sozinha.
- **Na traseira:** o firmware lê o diagnóstico (DEN/IS) e pode avisar.
- **Na frente:** sem microcontrolador, a chave só fica ciclando, sem dano; a traseira percebe a seta da frente apagada
  pela entrada.
- **Saída encostada no 12 V:** sem dano.

### 8. Massa da caixa solta: **baixa**

- **Frente:** sem massa, as chaves PROFET desligam (proteção de perda de massa do próprio chip). As lâmpadas têm massa
  própria, fora da caixa.
- **Traseira:** sem o fio de massa do J3, a lógica procura massa pelos retornos dos sensores (NTC_RET, COMB_RET), que
  passam por resistores de 0 Ω em 0603. Eles aguentam a corrente da lógica (~0,2 A), mas por pouco.

**Proposta:** nenhuma peça; só caprichar no terminal de massa do J3.

### 9. Surtos e descarga eletrostática: **baixa**

- **Surtos:** o SMBJ33A (600 W) cobre os surtos de uma moto, cujo estator tem pouca energia comparado ao alternador de
  um carro.
- **Descarga eletrostática:** as entradas têm divisor e capacitor, e o USB tem o USBLC6.

## Resumo: aplicado em 2026-12-04

| # | Mudança | Custo aproximado | Situação |
|---|---|---|---|
| 1 | Punhos em Micro-Fit (J9 2 × 2, J11 2 × 3): o plugue do farol (Mini-Fit 2 × 2) não encaixa neles, e um não encaixa no outro | ~0 | aplicado |
| 2 | PTC 1206L035/48NR (0,35 A, 48 V) em cada luz do painel (F31–F34) | ~US$ 0,30 | aplicado |
| 3 | PTC 1206L035/48NR no MOST_SIG (F30); 0,25–1,5 Ω, menos de 7 % de um degrau da escada | ~US$ 0,07 | aplicado |
| 4 | 10 kΩ (R127) entre o fio do termômetro e o U9 (a entrada não puxa corrente; a leitura não muda) | ~US$ 0,01 | aplicado |
| 5 | Corte por sobretensão no firmware | 0 | nas pendências do firmware |
| 6–9 | Manter como está | 0 | — |

## Resistência mecânica (vibração)

| Ponto | Medida |
|---|---|
| Junções trilha–pad e trilha–via (onde a trinca começa) | gotas (teardrops) em todas as junções, geradas depois do roteamento (`rotear_pcb.gotas`) |
| Trilhas finas | mínimo de 0,3 mm em cobre de 35 µm (3× o mínimo da JLCPCB); não descolam sem aquecimento ou retrabalho |
| Cabo da bateria (J3) | terminais olhal M4 crimpados, parafusados nos bornes da placa (arruela de pressão e porca autotravante), no lugar de fio soldado, que cansa e quebra onde a solda termina; anel de vias em volta de cada borne |
| Conectores | encaixados no furo, com pino plástico de fixação; o chicote fica preso no prensa-cabo, para o puxão não chegar ao conector |
| Capacitores cerâmicos grandes (1206 ou maior) | furos de fixação a pelo menos 2 mm a mais de distância (trincam se a placa flexionar perto deles) |
| Placa inteira | ilhós de silicone nos furos (isola a vibração); verniz protetor depois da montagem (umidade e desgaste nos contatos) |
