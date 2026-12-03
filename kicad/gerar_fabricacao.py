"""Arquivos para montagem na JLCPCB a partir da tabela PCB e da placa:
  fabricacao/bom-jlcpcb.csv  — Comment, Designator, Footprint, LCSC Part #, Montagem, Especificação
  fabricacao/cpl-jlcpcb.csv  — Designator, Mid X, Mid Y, Layer, Rotation (só peças SMD montadas pela JLCPCB)

Confirme a correspondência entre o código LCSC, a especificação elétrica e o footprint antes de pedir a montagem.
Peças de furo passante e módulos ficam como "manual" (soldar depois, ou montagem THT opcional da JLCPCB).
"""
import csv
import os
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from collections import defaultdict

import gerar_kicad as g
import gerar_pcb as gp

AQUI = os.path.dirname(os.path.abspath(__file__))
LCSC = {"2N7002BKS": "C68181", "BTS7008-1EPP": "C534828", "BTS7004-1EPP": "C534825", "BTG7007A-1EPW": "C22401264", "Fuse_1812_4532Metric": "C151168", "Fuseholder_Blade_Mini_Keystone_3568": "C5249699",
        # módulo e gravação USB (códigos a conferir no site da LCSC antes do pedido)
        "ESP32-S3-WROOM-1": "C2913202", "AP2112K-3.3": "C51118", "USBLC6-2SC6": "C7519", "USB_C_Receptacle_XKB_U262-16XN-4BVC11": "C319148",
        "ESP32-WROOM-32E": "C701341", "AMS1117-3.3": "C6186", "CH340C": "C84681",
        "USB_C_Receptacle_HRO_TYPE-C-31-M-12": "C165948", "MMBT3904": "C20526"}
MPN = {"BTS7008-2EPA": "BTS7008-2EPA", "PCA9685PW": "PCA9685PW,118", "TCA9555PWR": "TCA9555PWR", "TPS3823-33": "TPS3823-33DBVR", "BCP56": "BCP56,115", "AO3401A": "AO3401A", "YC164": "YC164-FR-0710KL", "2N7002BKS": "2N7002BKS,115", "BTS7008-1EPP": "BTS7008-1EPP", "BTS7004-1EPP": "BTS7004-1EPP", "BTG7007A-1EPW": "BTG7007A-1EPW",
       "LMR16006YQ5": "LMR16006YQ5DDCRQ1", "ESP32-S3-WROOM-1": "ESP32-S3-WROOM-1-N8", "AP2112K-3.3": "AP2112K-3.3",
       "USBLC6-2SC6": "USBLC6-2SC6", "TJA1051T-3": "TJA1051T/3", "Polyfuse": "1812L050/30PR",
       "NUP2105L": "NUP2105LT1G", "LMV331": "LMV331IDBVR", "MCP6001-OT": "MCP6001T-I/OT",
       "USB_C_Receptacle_USB2.0_16P": "U262-161N-4BVC11"}

FIACAO = {v for v in gp.FIOS.values() if v.startswith("Fios_")} | {"PinHeader_1x06_P2.54mm_Vertical"}   # não são peças: só pontos de solda / gravação
MANUAL = {"Potentiometer_Bourns_3296W_Vertical", "SW_PUSH_6mm", "Fuseholder_Blade_Mini_Keystone_3568",
          "Modulo_Buck_PROVISORIO", *(f"MiniFit_{n}v" for n in range(2, 13)), *(f"MicroFit_{n}v" for n in range(2, 13))}


def manual(fp):
    """Peças soldadas à mão (furo passante): fora do pedido de montagem SMT."""
    return fp in MANUAL or fp.startswith(("PinHeader_2x", "PinSocket_2x"))


def especificacao(c, fp):
    lib, val = c["lib"].split(":")[1], c["valor"]
    if fp.startswith("MicroFit_"):
        n = int(fp.split("_")[1][:-1]); m = n + n % 2
        return (f"Conector Molex Micro-Fit 3.0 {m} vias, ângulo reto, com trava e pino de fixação (43045-{m:02d}00)"
                + (f"; usa {n} vias" if n != m else "") + f"; plugue 43025-{m:02d}00 + terminais 43030 da bitola e isolação especificadas no rabicho")
    if fp.startswith("MiniFit_"):
        n = int(fp.split("_")[1][:-1]); m = n + n % 2
        return (f"Conector Molex Mini-Fit Jr. {m} vias, ângulo reto, com trava e pinos de fixação (5569-{m:02d}A2)"
                + (f"; usa {n} vias" if n != m else "") + f"; plugue 39-01-2{m:02d}0 + terminais HCS (16–24 AWG)")
    tam = fp.split("_")[1] if fp.startswith(("R_", "C_", "L_")) else ""
    if lib == "R":
        if "0.5W" in val:
            return f"Resistor {tam} {val.split()[0].replace('.', ',')} Ω 1 % 0,5 W (ou maior)"
        return f"Resistor {tam} {val} 1 %; conferir potência pelo circuito e pelo tamanho"
    if lib == "C":
        v = {"100nF": "100 nF 50 V X7R", "10nF": "10 nF 50 V X7R", "4.7nF": "4,7 nF 50 V X7R", "1nF": "1 nF 50 V X7R", "10µF": "10 µF 16 V X5R", "1µF": "1 µF 50 V X7R", "10µF 50V": "10 µF 50 V X7R", "47µF 10V": "47 µF 10 V X5R",
             "47nF": "47 nF 50 V X7R", "220pF": "220 pF 50 V C0G"}.get(val, f"{val} 50 V X7R")
        return f"Capacitor cerâmico {tam} {v}"
    return {
        "YC164": "Rede YAGEO 4 × 10 kΩ isolados, 1 %, 1206 (4 × 0603, passo 0,8 mm: dá para soldar à mão)",
        "2N7002BKS": "MOSFET duplo Nexperia 2N7002BKS,115, SOT-363",
        "C_Polarized": "Eletrolítico SMD 220 µF 50 V 105 °C, 10 × 10,2 mm, grau automotivo AEC-Q200 (ex.: Panasonic série FK EEE-FK1H221P; preferir a versão resistente a vibração se houver)",
        "D": "Diodo 1N4007 (M7), SMA", "D_Schottky": "Schottky SS14 (1 A, 40 V), SMA" if val.startswith("SS") else "Schottky BAT54WS, SOD-323", "FerriteBead": "Ferrite 1206 600 Ω @ 100 MHz, ≥ 2 A", "LED": "LED verde 0603",
        "2N7002": "MOSFET N 2N7002, SOT-23", "AO3400A": "MOSFET N AO3400A, SOT-23", "DMP3099L": "MOSFET P DMP3099L-7, SOT-23",
        "LMV331": "Comparador LMV331IDBVR, SOT-23-5", "NE555D": "Temporizador NE555DR, SOIC-8", "Thermistor_NTC": "Termistor NTC 10 kΩ B3950 1 %, 0603", "D_Zener": f"Zener {val} (500 mW), SOD-323", "MCP6001-OT": "Amp. op. MCP6001T-I/OT, SOT-23-5",
        "BTS7004-1EPP": "Chave automotiva Infineon BTS7004-1EPP, PG-TSDSO-14",
        "BTG7007A-1EPW": "Fusível eletrônico Infineon PROFET Wire Guard BTG7007A-1EPW (XUMA2 de preferência; conferir estoque), PG-TSDSO-14",
        "Polyfuse": ("Fusível rearmável PTC 1812 0,5 A hold / 1 A trip / 30 V (Littelfuse 1812L050/30PR)" if val.startswith("0.5A") else f"Fusível rearmável PTC 1812 {val}"),
        "BTS7008-2EPA": "Chave automotiva dupla Infineon BTS7008-2EPA (2 × 7,5 A), PG-TSDSO-14",
        "PCA9685PW": "Gerador de PWM I²C de 16 canais NXP PCA9685PW, TSSOP-28", "TCA9555PWR": "Expansor I²C de 16 pinos TI TCA9555PWR, TSSOP-24",
        "BCP56": "Transistor NPN BCP56 (1 A, 80 V), SOT-223", "AO3401A": "MOSFET P AO3401A, SOT-23",
        "TPS3823-33": "Supervisor com cão de guarda TI TPS3823-33DBVR, SOT-23-5", "BTS7008-1EPP": "Chave automotiva Infineon BTS7008-1EPP, PG-TSDSO-14",
        "Fuse": "Porta-fusível mini (ATM) Keystone 3568 + fusível " + val.replace(" ATM", ""),
        "R_Potentiometer_Trim": "Trimpot 10 kΩ multivoltas, Bourns 3296W (ou equivalente)", "SW_Push": "Botão táctil 6 × 6 mm THT",
        "TJA1051T-3": "Transceptor CAN TJA1051T/3 (NXP), SOIC-8", "74HC595": "Registrador 74HC595D, SOIC-16",
        "NUP2105L": "Protetor de barramento CAN NUP2105LT1G, SOT-23",
        "Buck_5V": "Módulo buck 5 V, entrada ≥ 40 V (provisório; trocar pelo MP2459 na placa)",
        "ESP32-S3-WROOM-1": "Módulo Espressif ESP32-S3-WROOM-1-N8 (8 MB, sem PSRAM, antena na placa), soldado na placa",
        "AP2112K-3.3": "Regulador linear de baixa queda AP2112K-3.3 (600 mA), SOT-23-5",
        "LMR16006YQ5": "Regulador chaveado TI LMR16006YQ5DDCRQ1 (4–40 V, 0,6 A, 5 V fixo), SOT-23-6",
        "L": "Indutor 10 µH ≥ 1 A, 4 × 4 mm (Sunlord SWPA4020S100MT ou equivalente)", "USBLC6-2SC6": "Protetor contra ESD do USB USBLC6-2SC6, SOT-23-6",
        "AMS1117-3.3": "Regulador linear AMS1117-3.3, SOT-223", "CH340C": "Conversor USB-serial WCH CH340C, SOIC-16",
        "USB_C_Receptacle_USB2.0_16P": "Conector USB-C 16 pinos, XKB U262-161N-4BVC11; confirmar orientação na caixa", "MMBT3904": "Transistor NPN MMBT3904, SOT-23",
    }.get(lib, val) if lib != "D_TVS" else (f"TVS {val}, SOD-123F" if fp == "D_SOD-123F" else f"TVS {val}, SMB (DO-214AA)")


def gerar(P=None):
    P = P or gp.TRASEIRA
    SAIDA = getattr(P, "saida", os.path.join(P.pasta, "fabricacao"))
    os.makedirs(SAIDA, exist_ok=True)
    grupos = defaultdict(list)
    for c in P.tabela:
        if c["ref"].startswith("#") or c.get("dnp"):        # "não montar": fica fora da lista
            continue
        fp = gp.footprint_de(c)
        if fp in FIACAO:
            continue
        grupos[(c["valor"], fp, c["lib"])].append(c)
    linhas = []
    for (val, fp, lib), cs in sorted(grupos.items(), key=lambda kv: (manual(kv[0][1]), kv[0][1], kv[0][0])):
        c = cs[0]
        refs = ",".join(sorted((x["ref"] for x in cs), key=lambda r: (r.rstrip("0123456789"), int(r[len(r.rstrip("0123456789")):] or 0))))
        simbolo = lib.split(":")[1]
        mpn = MPN.get(simbolo, "")
        if fp.startswith(("MicroFit_", "MiniFit_")):
            n = int(fp.split("_")[1][:-1])
            vias = n + n % 2
            mpn = f"43045-{vias:02d}00" if fp.startswith("MicroFit_") else f"5569-{vias:02d}A2"
        linhas.append({"Comment": val, "Designator": refs, "Footprint": fp, "LCSC Part #": LCSC.get(fp) or LCSC.get(simbolo, ""),
                       "MPN": mpn,
                       "Montagem": "manual" if manual(fp) else "SMT (JLCPCB)", "Especificação": especificacao(c, fp)})
    with open(os.path.join(SAIDA, "bom-jlcpcb.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader(); w.writerows(linhas)
    # posicionamento (pick and place) a partir da placa
    tmp = os.path.join(SAIDA, "_pos.csv")
    subprocess.run(["kicad-cli", "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both",
                    "-o", tmp, P.pcb], check=True, capture_output=True)
    manuais = {c["ref"] for c in P.tabela if manual(gp.footprint_de(c)) or gp.footprint_de(c) in FIACAO or c.get("dnp")}
    with open(tmp, encoding="utf-8") as f, open(os.path.join(SAIDA, "cpl-jlcpcb.csv"), "w", newline="", encoding="utf-8") as o:
        w = csv.writer(o)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        n = 0
        for r in csv.DictReader(f):
            if r["Ref"] in manuais:
                continue
            w.writerow([r["Ref"], f'{float(r["PosX"]):.3f}mm', f'{float(r["PosY"]):.3f}mm',
                        "Top" if r["Side"] == "top" else "Bottom", f'{float(r["Rot"]):.0f}'])
            n += 1
    os.remove(tmp)
    exportar_placa(P.pcb, SAIDA)
    smt = sum(len(x["Designator"].split(",")) for x in linhas if x["Montagem"].startswith("SMT"))
    print(f"Fabricação ({P.titulo}): {len(linhas)} itens na lista ({smt} peças SMT pela JLCPCB, {len(manuais)} manuais); posicionamento de {n} peças")


def exportar_placa(pcb, saida):
    internas = "In1.Cu,In2.Cu," if '"In1.Cu"' in open(pcb, encoding="utf-8").read() else ""
    camadas = f"F.Cu,{internas}B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,B.Paste,Edge.Cuts"
    with tempfile.TemporaryDirectory(dir=saida) as temp:
        pasta = Path(temp)
        for parametros in (["gerbers", "--layers", camadas, "--no-protel-ext"], ["drill", "--format", "excellon", "--excellon-separate-th"]):
            subprocess.run(["kicad-cli", "pcb", "export", *parametros, "-o", temp + os.sep, pcb], check=True)
        zip_temporario = pasta / "gerbers-e-furacao.zip"
        arquivos = sorted(pasta.iterdir())
        if not any(f.suffix == ".drl" for f in arquivos) or not any(f.suffix == ".gbr" for f in arquivos):
            raise RuntimeError("KiCad não gerou os Gerbers e a furação esperados")
        with ZipFile(zip_temporario, "w", compression=ZIP_DEFLATED) as pacote:
            for arquivo in arquivos:
                pacote.write(arquivo, arquivo.name)
        zip_temporario.replace(Path(saida) / zip_temporario.name)


if __name__ == "__main__":
    gerar()
