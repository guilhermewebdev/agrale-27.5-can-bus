# Bluetooth (BLE): diagnóstico, parâmetros e manutenção

O ESP32 da **caixa da frente** é a porta de serviço da moto por Bluetooth Low Energy. Ele junta as informações das
duas caixas (a traseira chega pela rede CAN) e oferece três funções:

1. **Scanner de falhas**: falhas ativas, histórico e leituras ao vivo.
2. **Configuração de parâmetros**: os ajustes que antes seriam trimpots.
3. **Manutenção**: horímetro do motor, intervalos de manutenção e registro do que foi feito.

Nada disso exige hardware novo. A luz de alerta continua avisando sozinha, sem o celular
(ver "Alertas" em [REDE-CAN.md](REDE-CAN.md)).

## Ligar e desligar

O Bluetooth fica **desligado por padrão** e **não liga sozinho**: nem com a chave, nem com um celular já pareado
por perto. Só liga quando alguém faz a combinação abaixo de propósito, e desliga sozinho. A exceção é a opção
"ligar com a chave", que vem desligada e só o dono ativa pelo app (ver abaixo).

**Para ligar** (chave ligada, motor parado): **segure o manete do freio dianteiro e mova o seletor de farol
alto–baixo 3 vezes em até 5 segundos.**
- Usa só comandos que já existem nos punhos e são lidos pela caixa da frente: não precisa de fio nem botão novo.
- É uma combinação que não acontece sem querer (com o motor parado, ninguém alterna o farol segurando o freio).
- **Confirmação:** a luz de alerta (vermelha, no painel) mostra o estado do Bluetooth com piscadas que não se confundem
  com os avisos de falha (fixa = grave, piscando a cada 0,5 s = leve). Ver a tabela abaixo.

**Sinais da luz de alerta para o Bluetooth:**

| Momento | Luz |
|---|---|
| Bluetooth **ligou** | **3 piscadas rápidas** (0,1 s acesa, 0,1 s apagada) |
| Ligado, esperando celular (pareamento de celular novo aberto nos 2 primeiros minutos) | uma piscada curta (0,1 s) a cada **3 s** |
| **Celular conectou** | **2 piscadas rápidas**; depois a luz fica apagada enquanto o celular estiver conectado |
| Celular desconectou (Bluetooth continua ligado) | volta a piscada curta a cada 3 s |
| **Vai desligar sozinho** em 1 minuto (10 min sem celular) | **2 piscadas longas** (0,5 s); conectar um celular mantém ligado |
| Bluetooth **desligou** (pela combinação ou após 10 min sem celular) | **1 piscada longa** (1 s) |

- Os avisos de falha têm prioridade: se surgir uma falha, a luz mostra a falha e os sinais do Bluetooth param
  (o estado continua visível no app).
- Ao desligar a chave não há sinal, porque a luz se apaga junto com a moto.

**Desliga sozinho** em só dois casos:
- ao desligar a chave;
- depois de **10 minutos sem celular conectado** (com o celular conectado, fica ligado o tempo que for, inclusive andando).

Também dá para desligar na hora repetindo a combinação.

**Opção "ligar com a chave"** (no app, **desligada de fábrica**):
- Ativada, o Bluetooth liga sozinho ao ligar a chave, para o celular pareado conectar sem a combinação
  (registro de viagens e "onde estacionei" automáticos).
- Nesse modo **só celulares já pareados conectam**: o pareamento de celular novo continua exigindo a combinação.
- As regras de desligamento são as mesmas: desligar a chave ou 10 minutos sem celular conectado (depois disso só
  volta na próxima vez que ligar a chave, ou pela combinação).
- Sem o sinal de "ligou" (3 piscadas) a cada partida, para não incomodar. A luz só pisca ao conectar (2 piscadas rápidas).
- Ativar e desativar segue a regra de qualquer parâmetro: celular pareado e motor parado.

**Celular novo:** o pareamento de um celular que a moto ainda não conhece só é aceito nos **2 primeiros minutos**
depois de ligar o Bluetooth.

**Opcional, botão externo:** um botão pequeno à prova d'água (12 mm, IP67, de pulso) na parede da caixa da frente,
ligado **em paralelo com o botão CAL** da placa (o mesmo pino, sem pino novo do ESP32). Segurar 3 s liga ou desliga
o Bluetooth. Cuidado: segurar o botão **enquanto liga a chave** coloca o ESP32 em modo de gravação de firmware (o
farol baixo continua aceso pelo hardware); basta soltar e ligar a chave de novo. Como a caixa da frente fica atrás
do farol, a combinação nos punhos é mais prática; o botão é útil na bancada.

## Ideias das Yamaha conectadas

As Yamaha com Bluetooth (app Y-Connect, sendo trocado no Brasil pelo Yamaha Motor On) oferecem:
- aviso de manutenção (óleo) por km e por dias;
- aviso de falha com o código de erro, também por e-mail;
- consumo por dia, mês e ano;
- registro automático de cada viagem, com o trajeto;
- último local de estacionamento;
- ligações e mensagens no painel (exige tela);
- navegação curva a curva e ranking de condução.

O que dá para trazer para cá **sem peça nova**, usando o GPS do celular e o que as caixas já medem. Como o Bluetooth
só liga quando o piloto faz a combinação, essas funções valem **só nas vezes em que ele conectou de propósito**: não há
registro automático de cada viagem nem localização sem conexão.

| Função | Como | Onde |
|---|---|---|
| **Onde estacionei** | se o celular estava conectado, o app grava a posição quando a conexão cai ao desligar a chave | app |
| **Registro de viagens** (com o celular conectado) | trajeto pelo GPS do celular + dados da moto (rotação, temperatura da água, tensão da bateria e horas de motor) | app; resumo na moto |
| **Quilometragem** | soma dos km do GPS nas viagens com o celular conectado; é parcial, porque a moto não tem sensor de velocidade | app |
| **Consumo e autonomia** | nível do sensor de combustível + km do GPS das viagens registradas: km/l médio e quantos km restam | app |
| **Manutenção por km** | estimada pelos km registrados; o confiável continua sendo por **horas de motor** e por dias (contados pela moto, sem celular) | app e moto |
| **Falhas no celular** | ao conectar, o app mostra as falhas novas desde a última conexão (a moto guarda o histórico); e-mail opcional | app |

As funções que dependem de tela no painel (ligações, mensagens, navegação) ficam de fora.

## Horímetro

- **Hora de motor** = tempo com pulsos da fase do estator (motor girando). É a mesma medida dos horímetros de
  motor de popa e de máquinas, e é a medida certa para um 2 tempos, cuja manutenção do topo do motor se conta em horas.
- **A caixa traseira conta**, porque o sinal do estator chega nela. A frente recebe o valor pela rede e o mostra pelo Bluetooth.
- **Rotação** também é registrada, num histograma de tempo por faixa (até 3000, 3000–6000, 6000–8000 e acima de 8000 rpm).
  Ele mostra quanto o motor trabalhou em giro alto. O número de pulsos do estator por volta é um parâmetro, conferido com um
  conta-giros na primeira vez.
- **Gravação na memória do ESP32 (NVS):**
  - a cada 5 minutos de motor girando;
  - ao desligar a chave: a queda da tensão no ACC é vista pela medição da bateria, e o capacitor de entrada da fonte
    (2 × 220 µF) segura o ESP32 por ~40 ms, tempo de sobra para gravar;
  - perde-se no máximo alguns segundos se faltar energia de outro jeito;
  - a memória flash aguenta essas gravações por décadas.
- O horímetro só pode ser **ajustado** pelo app, com confirmação. Isso serve, por exemplo, para começar do valor
  estimado do motor atual ou após trocar a caixa traseira, e o ajuste fica registrado no histórico.

## Manutenção

- **Itens com intervalo**, por horas de motor e/ou por tempo (dias), com aviso ao chegar perto:

| Item (valores iniciais, ajustar pelo manual e pelo seu uso) | Por horas | Por tempo |
|---|---|---|
| Vela de ignição | 25 h | — |
| Óleo da caixa de câmbio | 25 h | 6 meses |
| Filtro de ar (limpar e lubrificar) | 10 h | — |
| Carburador (limpeza e regulagem) | 50 h | — |
| Descarbonização do escapamento e da janela de escape | 50 h | — |
| Topo do motor (pistão, anéis, folga no cilindro de Nikasil) | 100 h | — |
| Líquido de arrefecimento | — | 12 meses |
| Termostato (teste na panela) | — | 12 meses |
| Corrente, coroa e pinhão (folga e lubrificação) | 10 h | — |
| Bateria (tensão em repouso e terminais) | — | 3 meses |

- **Registro de manutenção:** cada entrada guarda a data (vinda do celular, porque a moto não tem relógio),
  as horas de motor no momento, os itens feitos e uma observação curta. Fazer um item zera o contador dele.
- **Onde fica guardado:**
  - **na moto** (memória do ESP32): horímetro, histograma de rotação, histórico de falhas e o registro de manutenção resumido.
    Os dados ficam com a moto, mesmo trocando de celular;
  - **no app**: o mesmo, sincronizado, mais observações longas e fotos (notas fiscais, peças).

## Scanner de falhas

- **Falhas ativas** com a gravidade (as mesmas da luz de alerta) e os valores do momento.
- **Histórico** na moto: as últimas ~200 falhas, com o horímetro no início e no fim, os valores no momento e quantas vezes
  se repetiu. Mostra inclusive as falhas que sumiram sozinhas (mau contato), que a luz não deixa ver.
- **Leituras ao vivo:**
  - temperatura da água e das caixas;
  - tensão da bateria, estado da carga e rotação;
  - ventoinha e válvula termostática (se instalada);
  - luzes, setas e comandos dos punhos;
  - rede CAN: mensagens e erros.
- **Testes de saída**, só com o motor parado e confirmação no app: acender cada luz e ligar a ventoinha.
  Servem para testar o chicote na garagem.

## Parâmetros

| Parâmetro | Padrão | Faixa aceita |
|---|---|---|
| Ventoinha: liga / desliga | 82 / 75 °C | 70–95 °C (abaixo do comparador de ~99 °C) |
| Alerta de temperatura alta | 92 °C | 85–98 °C |
| Aviso de motor frio (não acelerar forte) | abaixo de 45 °C | 35–55 °C |
| Sem carga: tensão mínima com o motor girando | 13,0 V | 12,5–13,5 V |
| Sobrecarga: tensão máxima | 15,2 V | 14,8–15,8 V |
| Pulsos do estator por volta | a definir | 1–12 |
| Intervalos de manutenção | tabela acima | por item |
| Calibração do mostrador de combustível (vazio, reserva, cheio) | medir | — |
| Calibração do termômetro | curva medida | — |
| Ligar o Bluetooth com a chave (só celulares pareados) | desligado | ligado / desligado |

- **Mudanças só com o motor parado**, e cada valor é conferido contra a faixa antes de gravar.
- As **proteções de hardware** não dependem de parâmetros: o comparador da ventoinha a ~99 °C, o farol baixo
  ligado por padrão e o corta-corrente direto no CDI.

## Atualização de firmware

- **Pelo app, sem abrir as caixas (OTA):** memória da ESP32 dividida em duas partições de programa. O firmware novo é
  gravado na partição livre enquanto o atual continua rodando, conferido (assinatura/hash) e só então ativado. Se o
  novo não iniciar direito ou não confirmar que está bem nos primeiros segundos, a placa **volta sozinha para o
  anterior** (rollback do ESP-IDF). Uma atualização interrompida não deixa a moto sem caixa.
  - **Caixa da frente:** recebe direto pelo Bluetooth.
  - **Caixa traseira:** o app manda o arquivo para a frente, que repassa pela rede CAN (cerca de 1–2 minutos).
  - Só com **motor parado**, chave ligada e tensão da bateria boa; a luz de alerta pisca durante a gravação.
- **Pela rede CAN (oficina e diagnóstico):** um adaptador USB-CAN (tipo CANable) ligado na rede por um "T" M12 padrão
  CANopen, entre o cabo e uma das caixas, fala com **as duas caixas** por um ponto só: diagnóstico e atualização do
  firmware (mesmo esquema de duas partições e volta automática). É como as centrais de fábrica são regravadas.
- **Primeira gravação (uma vez, na bancada):** o ESP32 vem vazio e só aceita a primeira gravação pela serial. Cada placa
  tem os **pontos de gravação J21**: 6 furos no passo de 2,54 mm, **sem conector** (1 GND, 2 TX, 3 RX, 4 EN, 5 IO0,
  6 3V3), como as centrais de fábrica. Com a placa alimentada com 12 V (J3 na traseira, J5 na frente), encosta-se uma
  garra de pinos de mola de 6 vias ligada a um adaptador USB-serial com auto-reset (tipo ESP-Prog) e grava-se com
  `cargo espflash flash --monitor`. Os mesmos furos servem para recuperar uma caixa travada (raro, com a volta
  automática para a versão anterior).

## Segurança

- **Pareamento com senha** (BLE "LE Secure Connections" com código de 6 dígitos mostrado ou definido na primeira
  configuração). Só celulares pareados leem dados ou mudam parâmetros.
- **Manutenção não fica exposta:** sem pareamento, a moto anuncia só o nome.
- **Escrever exige pareamento e motor parado:** parâmetros, testes de saída, ajuste do horímetro e apagar histórico.

## Protocolo

- **Serviço "serial" BLE** (Nordic UART Service), com mensagens de texto em **JSON, uma por linha**:
  - funciona desde o primeiro dia com qualquer app de terminal Bluetooth (Serial Bluetooth Terminal, nRF Connect);
  - o app próprio usa o mesmo protocolo depois.
- Exemplos:

```
→ {"cmd":"falhas"}
← {"ativas":[{"cod":"SEM_CARGA","grav":"leve","vbat":12.6,"rpm":4200,"desde_h":512.4}]}
→ {"cmd":"ao_vivo","periodo_ms":500}
← {"agua":82,"vbat":14.1,"carga":"ok","rpm":3900,"ventoinha":0,"cx_tras":41,"cx_frente":38}
→ {"cmd":"set","param":"ventoinha_liga","valor":80}
← {"ok":true}
→ {"cmd":"manut_add","data":"2026-12-01","itens":["vela","oleo_cambio"],"obs":"NGK B8ES"}
← {"ok":true,"horimetro":512.7}
```

## App

O app vem depois do firmware. Opções, da mais simples para a mais completa:

1. **Página web com Web Bluetooth (PWA):**
   - abre no Chrome do Android, sem loja de apps, e pode ficar hospedada de graça (por exemplo, no GitHub Pages);
   - no iPhone o Safari não tem Web Bluetooth (precisa de um navegador como o Bluefy).
2. **App Flutter ou React Native:** Android e iPhone, publicado nas lojas ou instalado direto.

Em qualquer caso, os dados principais ficam na moto. O app sincroniza e acrescenta observações e fotos.
