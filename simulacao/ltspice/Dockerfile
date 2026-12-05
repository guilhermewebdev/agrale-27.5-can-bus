# LTspice (Analog Devices, gratuito) no Wine, sem janela: roda os modelos criptografados da Infineon (PROFET),
# que só abrem no LTspice. Uso: simulacao/ltspice/ltspice.sh arquivo.net  (gera .log e .raw ao lado)
# O instalador .msi trava no Wine (ação personalizada de 32 bits), então os arquivos são extraídos do pacote com o
# msiextract, sem instalar. Na primeira abertura o LTspice pergunta se pode mandar dados de uso (respondido "não" no
# LTspice.ini abaixo) e desempacota a biblioteca padrão; isso é feito aqui, uma vez, para o modo -b não travar.
FROM debian:bookworm-slim
RUN dpkg --add-architecture i386 && apt-get update && \
    apt-get install -y --no-install-recommends wine wine64 wine32:i386 xvfb xauth ca-certificates curl msitools \
        python3 python3-numpy && \
    rm -rf /var/lib/apt/lists/*
# mscoree/mshtml desligados: sem isso o wineboot abre a janela que oferece instalar o Mono/Gecko e fica esperando
ENV WINEPREFIX=/opt/wine WINEDEBUG=-all WINEARCH=win64 WINEDLLOVERRIDES="mscoree,mshtml="
RUN mkdir -p /tmp/x && cd /tmp/x && \
    curl -fsSL -o /tmp/LTspice64.msi https://ltspice.analog.com/software/LTspice64.msi && \
    msiextract /tmp/LTspice64.msi >/dev/null && rm /tmp/LTspice64.msi && \
    mv "/tmp/x/APPDIR:." /opt/ltspice && rm -rf /tmp/x && \
    xvfb-run -a sh -c 'timeout 300 wineboot -u; timeout 60 wineserver -w' && \
    mkdir -p /opt/wine/drive_c/users/root/AppData/Roaming && \
    printf '[Options]\r\nCaptureAnalytics=false\r\n' > /opt/wine/drive_c/users/root/AppData/Roaming/LTspice.ini && \
    xvfb-run -a sh -c 'wine /opt/ltspice/LTspice.exe >/dev/null 2>&1 & sleep 150; wineserver -k; true' && \
    ls /opt/wine/drive_c/users/root/AppData/Local/LTspice
