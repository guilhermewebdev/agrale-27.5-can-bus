# Simulação no LTspice (modelos oficiais da Infineon)

As chaves PROFET do projeto (BTS7008-1EPP, BTS7004-1EPP, BTG7007A-1EPW) só têm modelo de simulação da própria
Infineon, criptografado para LTspice. O LTspice (Analog Devices, gratuito) roda aqui num container com Wine, sem janela.

## Modelos (não vão para o git)

A licença da Infineon trata os modelos como confidenciais: cada um baixa os seus, logado em infineon.com, na página de
cada peça, aba **Documents → Simulation Models**, a versão **LTspice**:

- BTS7008-1EPP, BTS7004-1EPP, BTG7007A-1EPW

e copia os `*_encrypted.lib` de dentro de `Model/` para `simulacao/ltspice/modelos-infineon/`.

## Três jeitos de usar

**No navegador (nada para instalar):** o LTspice roda no servidor e a tela aparece numa página.

```sh
simulacao/ltspice/navegador.sh        # http://localhost:6080/vnc.html?autoconnect=1&resize=remote
```

De outro computador, abra antes o túnel: `ssh -L 6080:localhost:6080 <servidor>`. O repositório aparece no LTspice como
a unidade `Z:` (`Z:\r\simulacao\ltspice\exemplos\...`). Parar: `docker stop agrale-ltspice-web`.

**No seu Linux (Wine):** `simulacao/ltspice/instalar-linux.sh` (uma vez, numa sessão gráfica), depois `ltspice-agrale`
ou `ltspice-agrale simulacao/ltspice/exemplos/bancada_infineon_bts7008.net`. Ponha os modelos da Infineon em
`simulacao/ltspice/modelos-infineon/` da sua cópia do repositório.

**No Mac:** LTspice nativo (analog.com, versão 26 ou mais nova, lançada junto com a de Windows); mesmos modelos e
netlists.

## Uso automático (cenários)

```sh
docker build -t agrale-ltspice simulacao/ltspice      # uma vez (Wine + LTspice extraído do instalador)
simulacao/ltspice/ltspice.sh simulacao/ltspice/exemplos/bancada_infineon_bts7008.net
```

Os resultados de `.meas` saem no `.log` ao lado da netlist. A pasta `saida/` não vai para o git.

## Resultados (2026-12-05, esquema do KiCad com fios do chicote como R + L)

| Cenário | O que acontece |
|---|---|
| andando / tudo_ligado (14,4 V) | Tj máx 43 °C (U3); 5 V e 3,3 V firmes; partida a frio das lâmpadas: U3 até 63 A por ms |
| sincronia das setas | traseira acende 0,1 ms depois da dianteira e apaga 0,05 ms depois (mesmo sinal, por hardware) |
| curto_SETA_TE (seta acesa) | U4 limita (pico 93 A, Tj 115 °C) e desliga; U3/U22/U23 seguem; ESP32 segue ligado |
| curto_BUZINA | U14 desliga (Tj 135 °C); o resto segue |
| curto_COOLER | U6 (Wire Guard) desarma; o resto segue (simulado antes da mudança) |
| curto_ACC | U22 desarma (simulado antes da mudança, quando derrubava o ESP32; com a lógica no IGN o ESP32 deve seguir: rodar de novo) |
| curto_FAROL_BAIXO | U203 limita a 88 A, mas o pico passa do limite da Wire Guard U23 (OCT aberto = 61–84 A): U23 trava e a frente inteira apaga até desligar a chave |
| curto_FAROL_BAIXO+sel (U23 = BTS7004) | só o farol baixo apaga; mas o +12F da frente pula a 27,5 V por 1,5 ms (o TVS SMBJ18A segura; NE555 é de 18 V máx.) |

Antes (setas, freio, buzina e D1 no ACC): um curto numa seta ou na buzina travava a U22 e apagava lanterna, freio e o ESP32.
Pendente: decidir U23 (Wire Guard, que protege o fio do tronco por I²t, contra BTS7004, que deixa a frente seletiva).
