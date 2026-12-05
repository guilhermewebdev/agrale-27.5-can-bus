# Simulação no LTspice (modelos oficiais da Infineon)

As chaves PROFET do projeto (BTS7008-1EPP, BTS7004-1EPP, BTG7007A-1EPW) só têm modelo de simulação da própria
Infineon, criptografado para LTspice. O LTspice (Analog Devices, gratuito) roda aqui num container com Wine, sem janela.

## Modelos (não vão para o git)

A licença da Infineon trata os modelos como confidenciais: cada um baixa os seus, logado em infineon.com, na página de
cada peça, aba **Documents → Simulation Models**, a versão **LTspice**:

- BTS7008-1EPP, BTS7004-1EPP, BTG7007A-1EPW

e copia os `*_encrypted.lib` de dentro de `Model/` para `simulacao/ltspice/modelos-infineon/`.

## Uso

```sh
docker build -t agrale-ltspice simulacao/ltspice      # uma vez (Wine + LTspice extraído do instalador)
simulacao/ltspice/ltspice.sh simulacao/ltspice/saida/bancada_infineon_bts7008.net
```

Os resultados de `.meas` saem no `.log` ao lado da netlist. A pasta `saida/` não vai para o git.
