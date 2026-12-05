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
