#!/usr/bin/env python3
"""Gera a simulação LTspice da moto inteira direto do esquema do KiCad (placas + chicote) e roda os cenários.

Nada do circuito é redesenhado à mão: cada componente da netlist do KiCad vira um elemento SPICE, nos nós que o
esquema manda. O que não tem modelo SPICE entra como modelo comportamental declarado (reguladores, amplificador,
comparador), como fonte controlada pelo cenário (pinos de saída da ESP32 e dos 74HC595, que são firmware) ou fica de
fora (ignição: CDI, estator, bobinas, vela; sensores de marcha e de presença; USB). Cada .net gerado traz no topo a
lista do que é modelo oficial, genérico, comportamental ou ausente.

  python3 simulacao/ltspice/potencia.py                    # todos os cenários
  python3 simulacao/ltspice/potencia.py andando curto_SETA_E
  python3 simulacao/ltspice/potencia.py --listar
  python3 simulacao/ltspice/potencia.py --sem-rodar andando  # só gera o .net (para abrir no LTspice)

Saída em simulacao/ltspice/saida/<cenário>.net/.plt/.log/.raw e um resumo em <cenário>.json.
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

AQUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(AQUI, "..", ".."))
SAIDA = os.path.join(AQUI, "saida")
MODELOS = os.path.join(AQUI, "modelos-infineon")

# ---------------------------------------------------------------- modelos
PROFET = {  # subcircuito oficial da Infineon, arquivo e ordem dos pinos (dos .asy da Infineon)
    "BTS7008-1EPP": ("BTS7008_1EPP", "BTS7008_1EPP_encrypted.lib", "DEN GND IN IS OUT TAMB TJ VS TCASE", True),
    "BTS7004-1EPP": ("BTS7004_1EPP", "BTS7004_1EPP_encrypted.lib", "DEN GND IN IS OUT TAMB TJ VS TCASE", True),
    "BTG7007A-1EPW": ("BTG7007A_1EPW", "BTG7007A-1EPW_encrypted.lib", "VS GND IN DEN IS I2t IDL OCT OUT TAMB TJ", False),
}
DIODOS = {  # valor do KiCad -> (modelo, origem)
    "1N4007": (".model 1N4007 D(Is=90p Rs=40m Cjo=30p N=1.4 TT=5u Iave=1 Vpk=1000 type=silicon)",
               "biblioteca padrão do LTspice (Diodes Inc.)"),
    "BAT54": (".model BAT54 D(Is=.1u Rs=2.2 N=1 Cjo=12p M=.3 Eg=.69 Xti=2 Iave=300m Vpk=30 type=Schottky)",
              "biblioteca padrão do LTspice (Vishay)"),
    "SS14": (".model SS14 D(Is=20u Rs=40m N=1.1 Cjo=110p M=.4 BV=40 IBV=.5m Iave=1 Vpk=40 type=Schottky)",
             "genérico ajustado ao datasheet (1 A, 40 V, Vf≈0,5 V)"),
    "SS56": (".model SS56 D(Is=60u Rs=15m N=1.2 Cjo=300p M=.4 BV=60 IBV=.5m Iave=5 Vpk=60 type=Schottky)",
             "genérico ajustado ao datasheet (5 A, 60 V, Vf≈0,7 V @ 5 A)"),
    "SMBJ18A": (".model SMBJ18A D(Ron=.4 Roff=50Meg Vfwd=.8 epsilon=.5 Vrev=21 revepsilon=.5 Vpk=18 type=TVS)",
                "genérico ajustado ao datasheet (VBR 20–22 V, VC 29,2 V @ 20,5 A)"),
    "SMBJ33A": (".model SMBJ33A D(Ron=1.47 Roff=50Meg Vfwd=.8 epsilon=.5 Vrev=36.7 revepsilon=.5 Vpk=33 type=TVS)",
                "genérico ajustado ao datasheet (VBR 36,7 V, VC 53,3 V @ 11,3 A)"),
    "SMBJ36A": (".model SMBJ36A D(Ron=1.76 Roff=50Meg Vfwd=.8 epsilon=.5 Vrev=40 revepsilon=.5 Vpk=36 type=TVS)",
                "genérico ajustado ao datasheet (VBR 40 V, VC 58,1 V @ 10,3 A)"),
    "MMSZ5254B": (".model MMSZ5254B D(Ron=35 Roff=1G Vfwd=.7 epsilon=.1 Vrev=27 revepsilon=.2 type=Zener)",
                  "genérico ajustado ao datasheet (27 V, Zzt 35 Ω)"),
    "BZT52C12": (".model BZT52C12 D(Ron=20 Roff=1G Vfwd=.7 epsilon=.1 Vrev=12 revepsilon=.2 type=Zener)",
                 "genérico ajustado ao datasheet (12 V, Zzt 25 Ω)"),
    "1N4148W": (".model 1N4148W D(Is=2.5n Rs=.6 N=1.9 Cjo=2p BV=100 IBV=100n Iave=150m Vpk=75 type=silicon)",
                "genérico ajustado ao datasheet (75 V, Vf≈0,75 V @ 10 mA)"),
    "B5819W": (".model B5819W D(Is=3u Rs=50m N=1.05 Cjo=100p BV=45 IBV=1m Iave=1 Vpk=40 type=Schottky)",
               "genérico ajustado ao datasheet (1 A, 40 V, Vf≈0,45 V @ 0,1 A)"),
    "BZT52C8V2": (".model BZT52C8V2 D(Ron=15 Roff=1G Vfwd=.7 epsilon=.1 Vrev=8.2 revepsilon=.2 type=Zener)",
                  "genérico ajustado ao datasheet (8,2 V, Zzt 15 Ω)"),
    "LED": (".model LEDG D(Is=1e-20 N=1.7 Rs=8 Cjo=20p type=LED)", "LED genérico (Vf≈2 V a 10 mA)"),
}
MOSFETS = {
    "AO3400A": ".model AO3400A VDMOS(Vto=1.05 Kp=60 Rd=8m Rs=6m Rg=3 Rb=10m Cgdmax=400p Cgdmin=40p Cgs=500p Cjo=100p Is=1p Vds=30 Ron=30m)",
    "2N7002": ".model 2N7002 VDMOS(Vto=2.1 Kp=.5 Rd=.6 Rs=.4 Rg=3 Cgdmax=10p Cgdmin=2p Cgs=30p Cjo=20p Is=1p Vds=60 Ron=1.2)",
    "AO3401A": ".model AO3401A VDMOS(pchan Vto=-.9 Kp=30 Rd=15m Rs=15m Rg=5 Cgdmax=300p Cgdmin=50p Cgs=600p Cjo=150p Is=1p Vds=-30 Ron=60m)",
    "BSS138": ".model BSS138 VDMOS(Vto=1.2 Kp=.5 Rd=.5 Rs=.5 Rg=3 Cgdmax=10p Cgdmin=2p Cgs=25p Cjo=15p Is=1p Vds=50 Ron=1.4)",
    "SI2319CDS": ".model SI2319CDS VDMOS(pchan Vto=-1.6 Kp=12 Rd=30m Rs=30m Rg=5 Cgdmax=300p Cgdmin=50p Cgs=500p Cjo=150p Is=1p Vds=-40 Ron=110m)",
    "DMP3099L": ".model DMP3099L VDMOS(pchan Vto=-1.6 Kp=8 Rd=20m Rs=20m Rg=5 Cgdmax=300p Cgdmin=50p Cgs=600p Cjo=200p Is=1p Vds=-30 Ron=65m)",
}
LAMPADAS = [  # (trecho do nome, potência nominal em W): o esquema não guarda a potência; valores da moto original
    ("Ind.", 1.7), ("Iluminação do painel", 1.7), ("Farol", 35), ("Seta", 10), ("Luz de freio", 21),
    ("Lanterna", 5), ("Luz de placa", 5), ("Luz de posição", 5),
]
# comprimento estimado dos fios do chicote (m): caixa traseira sob o banco, caixa da frente atrás do farol
FIO_M = {"_traseira": 0.8, "_frente": 0.5, "_tronco": 1.5, "COOLER": 1.3, "BUZINA": 1.5, "BAT+": 0.5, "BAT_DIR": 0.3}
RHO_FIO = 1.72e-8   # Ω·m (cobre)
IGNORADOS = {  # componentes do chicote/placa sem modelo: ficam de fora, com o motivo
    "Agrale:Caixa_Bobina_de_fa_sca": "ignição", "Agrale:Caixa_CDI": "ignição", "Agrale:Caixa_Estator": "ignição",
    "Agrale:Caixa_Vela": "ignição", "Agrale:Caixa_Regulador_retificador": "carga da bateria (motor ligado = VBAT maior)",
    "Agrale:Caixa_Sensor_de_marcha": "sensor de marcha", "Agrale:Caixa_Sensor_de_presen_a": "sensor de presença",
    "Agrale:Caixa_Mostrador_de_marcha": "mostrador de marcha (consumo próprio desconhecido)",
    "Agrale:Caixa_Mostrador_de_combust_vel": "mostrador de combustível (consumo próprio desconhecido)",
    "Power_Protection:USBLC6-2SC6": "proteção do USB", "Connector:USB_C_Receptacle_USB2.0_16P": "USB (só gravação)",
}

# ---------------------------------------------------------------- cenários
# chaves do chicote: ignicao (E23 fecha, E24 abre), corta (E10), freio_d (E9), freio_t (E46), buzina (E8), oleo (E37),
# farol: "baixo"/"alto" (E6), seta: "esq"/"dir"/None (E7). Valor fixo, ou lista [(t, valor), ...].
# esp: pinos de saída da ESP32 e dos 74HC595 (o firmware), pelo nome da rede; 1 = ligado; ("pisca", t0) = 1,5 Hz.
# curto: rede em curto com o GND a partir de t (s), com resistência r (Ω).
BASE = dict(vbat=12.8, tamb=25, tfim=0.6, chaves=dict(ignicao=1, corta=0, freio_d=0, freio_t=0, buzina=0, oleo=0,
                                                     farol="baixo", seta=None, motor=1), esp={}, curto=None)
CENARIOS = {
    "andando": dict(descricao="Moto ligada (14,2 V do regulador-retificador): farol baixo, seta esquerda pedida aos 0,20 s, freio aos 0,30 s, buzina aos 0,45 s, ventoinha",
                    vbat=14.2, chaves=dict(seta=[(0, None), (0.20, "esq")], freio_d=[(0, 0), (0.30, 1)], buzina=[(0, 0), (0.45, 1)]), tfim=1.5,
                    esp=dict(FREIO_CTL="segue:ENT_FREIO_D",
                             FAN_CTL=1, BUZ_CTL="segue:ENT_BUZINA")),
    "tudo_ligado": dict(descricao="Pior caso de consumo: farol alto, freio, as duas setas acesas, buzina e ventoinha juntas, 14,4 V",
                        vbat=14.4, chaves=dict(farol="alto", freio_d=1, buzina=1, seta="esq"),
                        esp=dict(FREIO_CTL=1, FAN_CTL=1, BUZ_CTL=1)),
    "bateria_fraca": dict(descricao="Bateria a 9 V com farol e ventoinha: reguladores e chaves continuam funcionando?",
                          vbat=9.0, esp=dict(FAN_CTL=1)),
    "desligada": dict(descricao="Chave desligada: consumo em repouso (fuga) puxado da bateria",
                      chaves=dict(ignicao=0, motor=0), tfim=0.2),
}
# variante "seletiva": U23 vira BTS7004 (setas, freio, buzina e a lógica já saem do IGN desde 2026-12-05)
SELETIVA = dict(trocar={"U23": "BTS7004-1EPP"})
# as quatro setas piscam pelo TLC555 da traseira, que acende na hora em que a seta é pedida
for _rede, _ctl in [("LUZ_FREIO", dict(FREIO_CTL=1)), ("COOLER", dict(FAN_CTL=1)),
                    ("BUZINA", dict(BUZ_CTL=1)), ("ACC", {}), ("FRENTE_12V", {}), ("FAROL_BAIXO", {}), ("SETA_E", {}),
                    ("IGN", {})]:
    CENARIOS["curto_" + _rede] = dict(descricao=f"Curto de {_rede} com o chassi aos 0,10 s (10 mΩ): quem protege e em quanto tempo?",
                                      esp=dict(_ctl, FAN_CTL=1), curto=(_rede, 0.10, 0.01), tfim=0.3,
                                      chaves=dict(seta="esq" if _rede == "SETA_E" else None))
CENARIOS["pisca_alerta"] = dict(descricao="Pisca-alerta pelo ESP32 (GPIO11), sem seta pedida: as quatro piscam juntas",
                                esp=dict(PISCA_ALERTA=1), tfim=1.5)
CENARIOS["pisca_rapido"] = dict(descricao="Seta esquerda com o pisca rápido de lâmpada queimada (GPIO12 em zero)",
                                chaves=dict(seta="esq"), esp=dict(PISCA_NORMAL=0), tfim=1.5)


TLC555B = """.subckt TLC555B GND TRIG OUT RST CONT THRES DISCH VCC
Rd1 VCC CONT 100k
Rd2 CONT lo 100k
Rd3 lo GND 100k
Bs s 0 V=if(V(TRIG,GND)<V(lo,GND),1,0)*if(V(RST,GND)<1.1,0,1)
Br r 0 V=max(if(V(THRES,GND)>V(CONT,GND),1,0),if(V(RST,GND)<1.1,1,0))
Bq qn 0 V=if(V(r)>0.5,0,if(V(s)>0.5,1,if(V(q)>0.5,1,0)))
Rq qn q 1k
Cq q 0 1n
Bo o 0 V=V(q)*V(VCC,GND)+V(GND)
Ro o OUT 50
Bqb qb 0 V=1-V(q)
Sd DISCH GND qb 0 SDIS
.model SDIS SW(Ron=10 Roff=1G Vt=0.5)
.ends TLC555B"""


# ---------------------------------------------------------------- netlist do KiCad
def exportar(pasta_kicad):
    """Exporta a netlist XML do esquema com os componentes do chicote incluídos (eles são 'fora da placa')."""
    raiz = os.path.dirname(os.path.abspath(pasta_kicad))
    tmp = os.path.join(pasta_kicad, ".rota", "sim")
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    for f in os.listdir(pasta_kicad):
        if f.endswith((".kicad_sch", ".kicad_pro", ".kicad_sym")) or f == "sym-lib-table":
            t = open(os.path.join(pasta_kicad, f), encoding="utf-8").read()
            open(os.path.join(tmp, f), "w", encoding="utf-8").write(t.replace("(on_board no)", "(on_board yes)"))
    xml = os.path.join(tmp, "agrale.xml")
    subprocess.run([os.path.join(raiz, "ferramentas.sh"), "kicad-cli", "sch", "export", "netlist", "--format", "kicadxml",
                    "-o", os.path.relpath(xml, raiz), os.path.relpath(os.path.join(tmp, "agrale.kicad_sch"), raiz)],
                   cwd=raiz, check=True, capture_output=True, stdin=subprocess.DEVNULL)
    return xml


def ler(xml):
    r = ET.parse(xml).getroot()
    nomes = {}
    for lp in r.find("libparts"):
        nomes[lp.get("lib") + ":" + lp.get("part")] = {p.get("num"): p.get("name") for p in lp.iter("pin")}
    comps = {}
    for c in r.find("components"):
        ls = c.find("libsource")
        lib = ls.get("lib") + ":" + ls.get("part")
        comps[c.get("ref")] = dict(lib=lib, valor=c.findtext("value") or "", pinos={}, nomes=nomes.get(lib, {}))
    for n in r.find("nets"):
        for nd in n.iter("node"):
            if nd.get("ref") in comps:
                comps[nd.get("ref")]["pinos"][nd.get("pin")] = n.get("name")
    return comps


def no(rede):
    if rede == "GND":
        return "0"
    pre = ""
    m = re.match(r"/Caixa (traseira|da frente) \(PCB\)/(.*)", rede)
    if m:
        pre, rede = ("t_" if m.group(1) == "traseira" else "f_"), m.group(2)
    rede = re.sub(r"^Net-\((.*)\)$", r"n_\1", rede)
    rede = re.sub(r"^unconnected-\((.*)\)$", r"nc_\1", rede)
    rede = rede.replace("+", "p").replace("~", "")
    rede = re.sub(r"[^A-Za-z0-9_]", "_", rede).strip("_")
    return pre + rede


def valor(txt):
    """'4.7k', '4k7', '220', '10µF', '100nF', 'YC164-FR-0710KL' -> número (SI)."""
    t = txt.replace("µ", "u").replace("Ω", "").replace(",", ".")
    m = re.search(r"(\d+(?:\.\d+)?)\s*([pnumkKMR]?)(\d*)", t)
    if not m:
        return None
    mult = dict(p=1e-12, n=1e-9, u=1e-6, m=1e-3, k=1e3, K=1e3, M=1e6, R=1).get(m.group(2), 1)
    frac = m.group(3) if m.group(2) and "." not in m.group(1) else ""   # '4k7', mas não '23.7k 1%'
    num = float(m.group(1) + ("." + frac if frac else ""))
    return num * mult


def fmt(x):
    return f"{x:.6g}"


# ---------------------------------------------------------------- tradução
class Gerador:
    def __init__(self, comps, cen):
        self.c, self.cen = comps, cen
        self.linhas, self.modelos, self.libs, self.origem, self.fora = [], set(), set(), {}, {}
        self.nos, self.sensores, self.chaves_usadas = set(), [], set()

    def n(self, rede):
        # variante de projeto em teste: {"ref": {"rede antiga": "rede nova"}} (antes de mudar o KiCad)
        rede = self.cen.get("religar", {}).get(self.ref_atual, {}).get(rede, rede)
        x = self.fio_no.get((self.ref_atual, rede)) or no(rede)
        self.nos.add(x); return x

    def chicote(self):
        """Fios do chicote: cada rede do chicote.json que liga grupos diferentes (placa traseira, placa da frente,
        peças do chicote) vira R + L entre eles, pela bitola dos dados e um comprimento estimado (o chicote.json não
        guarda comprimentos). O retorno pelo terra/chassi fica ideal."""
        self.fio_no, self.ref_atual = {}, None
        try:
            dados = json.load(open(os.path.join(REPO, "dados", "chicote.json"), encoding="utf-8"))
        except OSError:
            return
        def grupo(ref):
            if ref.startswith("E"):
                return "h"
            if ref.startswith(("J", "P", "X_")):
                return None
            num = int(re.sub(r"\D", "", ref) or 0)
            return "f" if num >= 200 else "r"
        for rede, r in dados["redes"].items():
            b = r.get("bitola")
            if rede == "GND" or not isinstance(b, (int, float)):
                continue
            membros = {}
            for ref, c in self.c.items():
                for nome_rede in c["pinos"].values():
                    if nome_rede == rede and grupo(ref):
                        membros.setdefault(grupo(ref), set()).add(ref)
            if len(membros) < 2:
                continue
            base = "r" if "r" in membros else "f"
            for gr, refs in membros.items():
                if gr == base:
                    continue
                comp = FIO_M.get(rede, FIO_M["_tronco"] if gr == "f" else FIO_M["_frente"] if base == "f" else FIO_M["_traseira"])
                sec = r.get("bitola_tronco", b) if gr == "f" else b
                novo = f"{no(rede)}_{'fr' if gr == 'f' else 'ch'}"
                for ref in refs:
                    self.fio_no[(ref, rede)] = novo
                self.nos.update([novo, f"w_{novo}"])
                self.L(f"Rfio_{novo} {no(rede)} w_{novo} {fmt(RHO_FIO * comp / (sec * 1e-6))}")
                self.L(f"Lfio_{novo} w_{novo} {novo} {fmt(comp * 0.8e-6)} Rpar=20")   # perdas do fio (amortece)
                self.fios.append((rede, gr, comp, sec))

    def L(self, s):
        self.linhas.append(s)

    def org(self, chave, txt):
        self.origem.setdefault(txt, []).append(chave)

    def por_nome(self, ref):
        self.ref_atual = ref
        c = self.c[ref]
        return {c["nomes"].get(p, p): self.n(r) for p, r in c["pinos"].items()}

    def onda(self, v, alto=1.0):
        """valor fixo, lista [(t, v)] ou ('pisca', t0) -> fonte SPICE."""
        if isinstance(v, (list, tuple)) and v and v[0] == "pisca":
            return f"PULSE(0 {fmt(alto)} {v[1]} 1m 1m 332m 667m)"
        if isinstance(v, list):
            pts = []
            for t, y in v:
                if pts:
                    pts.append(f"{fmt(t)} {fmt(pts_last)}")
                    pts.append(f"{fmt(t + 1e-4)} {fmt(y * alto)}")
                else:
                    pts.append(f"0 {fmt(y * alto)}")
                pts_last = y * alto
            return "PWL(" + " ".join(pts) + ")"
        return fmt(float(v) * alto)

    def chave(self, ref, a, b, v, nome):
        self.chaves_usadas.add(nome)
        self.L(f"S{ref} {a} {b} ctl_{ref} 0 CHAVE")
        self.L(f"Vctl_{ref} ctl_{ref} 0 {self.onda(v)}")

    def gerar(self):
        cen, ch = self.cen, self.cen["chaves"]
        self.modelos.add(".model CHAVE SW(Ron=5m Roff=100Meg Vt=.5 Vh=-.1)")
        self.fios = []
        self.chicote()
        for ref in sorted(self.c, key=lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))):
            c = self.c[ref]; lib, v = c["lib"], c["valor"]
            self.ref_atual = ref
            P = c["pinos"]
            if not P:
                continue
            if lib in IGNORADOS:
                self.fora[ref] = IGNORADOS[lib]; continue
            if lib.startswith(("Connector", "Agrale:Conector_")) or ref.startswith(("J", "P", "X_")):
                continue
            nm = self.por_nome(ref)
            if lib == "Device:R":
                r = valor(v) or 0
                self.L(f"R{ref} {self.n(P['1'])} {self.n(P['2'])} {fmt(max(r, 1e-3))}"); self.org(ref, "resistor (valor do esquema)")
            elif lib == "Agrale:YC164":
                r = 10e3 if "10K" in v.upper() else valor(v)
                for k, (a, b) in enumerate([("1", "8"), ("2", "7"), ("3", "6"), ("4", "5")]):
                    self.L(f"R{ref}_{k + 1} {self.n(P[a])} {self.n(P[b])} {fmt(r)}")
                self.org(ref, "resistor (valor do esquema)")
            elif lib in ("Device:Thermistor_NTC",):
                if ref.startswith("R"):
                    r = 10e3 * math.exp(3950 * (1 / (cen["tamb"] + 273.15) - 1 / 298.15))
                    txt = "NTC da placa na temperatura ambiente do cenário"
                else:
                    # sensor do motor medido: ~127 Ω a 13 °C e ~2,2 Ω a 100 °C (B ≈ 5000); cenário "tmotor" (padrão 101 °C)
                    tm = float(cen.get("tmotor", 101))   # quente: ventoinha ligada (liga a ~98 °C desde 2026-12-10)
                    r = 127 * math.exp(5000 * (1 / (tm + 273.15) - 1 / 286.15))
                    txt = f"sensor do motor a {tm:g} °C pela curva medida ({r:.1f} Ω)"
                self.L(f"R{ref} {self.n(P['1'])} {self.n(P['2'])} {fmt(r)}")
                self.org(ref, txt)
            elif lib == "Device:R_Variable":
                self.L(f"R{ref} {self.n(P['1'])} {self.n(P['2'])} 95"); self.org(ref, "sensor de combustível a meio tanque (95 Ω)")
            elif lib in ("Device:C", "Device:C_Polarized"):
                cv = valor(v)
                esr = "300m" if lib == "Device:C_Polarized" else "5m"
                self.L(f"C{ref} {self.n(P['1'])} {self.n(P['2'])} {fmt(cv)} Rser={esr}"); self.org(ref, "capacitor (valor do esquema, ESR típica)")
            elif lib == "Device:L":
                lv = valor(v)
                if lv is None:
                    self.fora[ref] = "indutor sem valor (ignição)"; continue
                self.L(f"L{ref} {self.n(P['1'])} {self.n(P['2'])} {fmt(lv)} Rser=50m"); self.org(ref, "indutor (valor do esquema)")
            elif lib == "Device:FerriteBead":
                self.L(f"R{ref} {self.n(P['1'])} {self.n(P['2'])} 30m"); self.org(ref, "ferrite como resistência DC (30 mΩ)")
            elif lib == "Device:NetTie_2":
                self.L(f"R{ref} {self.n(P['1'])} {self.n(P['2'])} 1m")
            elif lib == "Device:Polyfuse":
                ih = valor(v)
                self.L(f"V{ref} {self.n(P['1'])} s_{ref} 0")
                self.L(f"R{ref} s_{ref} {self.n(P['2'])} {fmt(0.25 / ih)}")
                self.sensores.append(("polyfuse", ref, f"I(V{ref})", ih))
                self.org(ref, "PTC como resistência fixa; o disparo é conferido pela corrente (> 2× a de manutenção)")
            elif lib == "Device:Fuse":
                self.L(f"V{ref} {self.n(P['1'])} s_{ref} 0")
                self.L(f"R{ref} s_{ref} {self.n(P['2'])} 3m")
                self.sensores.append(("fusivel", ref, f"I(V{ref})", valor(v)))
                self.org(ref, "fusível como resistência (3 mΩ); a queima é conferida pela corrente e pelo tempo")
            elif lib == "Device:Battery":
                self.L(f"V{ref} b_{ref} {self.n(P['2'])} PWL(0 0 10u 0 1m {{VBAT}})")  # rampa, como nas bancadas da Infineon
                self.L(f"R{ref} b_{ref} {self.n(P['1'])} 15m")
                self.sensores.append(("bateria", ref, f"-I(V{ref})", None))
                self.org(ref, "bateria ideal + 15 mΩ de resistência interna")
            elif lib in ("Device:D", "Device:D_Schottky", "Device:D_Zener", "Device:D_TVS", "Device:LED"):
                mod = "LEDG" if lib == "Device:LED" else v.split()[0]
                defn, txt = DIODOS["LED" if lib == "Device:LED" else mod]
                if defn:
                    self.modelos.add(defn)
                k, a = (nm.get("A1"), nm.get("A2")) if lib == "Device:D_TVS" else (nm["K"], nm["A"])
                if lib == "Device:LED" and ref.startswith("E"):
                    # LED de painel 12 V: traz o resistor dentro
                    self.L(f"D{ref} {a} r_{ref} {mod}"); self.L(f"R{ref} r_{ref} {k} 1k")
                    txt += " + 1 kΩ interno (LED de painel 12 V)"
                else:
                    self.L(f"D{ref} {a} {k} {mod}")
                self.org(ref, txt)
            elif lib.startswith("Transistor_FET:") or lib == "Agrale:2N7002BKS":
                mod = "2N7002" if "2N7002" in lib else re.sub(r"A?$", "", v) if v.startswith("AO") else v
                mod = {"AO3400": "AO3400A", "AO3401": "AO3401A"}.get(mod, mod)
                self.modelos.add(MOSFETS[mod])
                if lib == "Agrale:2N7002BKS":
                    for i in "12":
                        self.L(f"M{ref}_{i} {nm['D' + i]} {nm['G' + i]} {nm['S' + i]} {nm['S' + i]} 2N7002")
                else:
                    self.L(f"M{ref} {nm['D']} {nm['G']} {nm['S']} {nm['S']} {mod}")
                self.org(ref, "MOSFET genérico (VDMOS) com Vth, Rds(on) e capacitâncias do datasheet")
            elif lib in ("Agrale:BTS7008-2EPA", "Agrale:BTS7040-2EPA"):
                # BTS7040-2EPA: sem modelo aqui (baixar na Infineon); entra como a 7008, o que subestima a resistência
                # (19 contra 8 mΩ) e superestima o desarme (40–52 contra 77–99 A): os testes de curto dela são por conta
                # sem modelo do chip de dois canais: cada canal é o da BTS7008-1EPP (mesmo transistor de 8 mΩ, mesma
                # proteção), com VS, GND e DEN em comum. A junção é uma só no chip real: aqui cada canal aquece sozinho
                sub, arq, ordem, tem_term = PROFET["BTS7008-1EPP"]
                self.libs.add(arq)
                for k in "01":
                    pinos = dict(VS=nm["VS"], GND=nm["GND"], DEN=nm["DEN"], IN=nm["IN" + k], OUT=f"o_{ref}_{k}",
                                 IS=f"nc_{ref}_IS{k}", TAMB="tamb", TJ=f"tj_{ref}_{k}", TCASE=f"tc_{ref}_{k}")
                    self.nos.update([pinos["IS"], pinos["TJ"], pinos["TCASE"]])
                    term = " thermal={TERM_T}" if tem_term else ""
                    self.L(f"X{ref}_{k} " + " ".join(pinos[p] for p in ordem.split()) + f" {sub}{term}")
                    self.L(f"Vi_{ref}_{k} o_{ref}_{k} {nm['OUT' + k]} 0")
                    self.sensores.append(("profet", f"{ref}_{k}", f"I(Vi_{ref}_{k})", "BTS7008-1EPP"))
                self.org(ref, "dois canais, cada um pelo modelo oficial Infineon da BTS7008-1EPP (criptografado)"
                         + (" [peça real: BTS7040-2EPA, sem modelo: curto aproximado]" if "7040" in lib else ""))
            elif lib.startswith("Agrale:BT"):
                v = self.cen.get("trocar", {}).get(ref, v)
                sub, arq, ordem, tem_term = PROFET[v]
                self.libs.add(arq)
                pinos = dict(nm)
                pinos["OUT"] = f"o_{ref}"
                pinos.update(TAMB="tamb", TJ=f"tj_{ref}", TCASE=f"tc_{ref}")
                for p in ordem.split():
                    if p not in pinos:
                        pinos[p] = f"nc_{ref}_{p}"; self.nos.add(pinos[p])
                self.nos.update([f"tj_{ref}", f"tc_{ref}"])
                term = " thermal={TERM_" + ("F" if ref.startswith("U2") and len(ref) == 4 else "T") + "}" if tem_term else ""
                self.L(f"X{ref} " + " ".join(pinos[p] for p in ordem.split()) + f" {sub}{term}")
                self.L(f"Vi_{ref} o_{ref} {nm['OUT']} 0")
                self.sensores.append(("profet", ref, f"I(Vi_{ref})", v))
                self.org(ref, "modelo oficial Infineon (criptografado, LTspice)")
            elif lib == "Device:Lamp":
                w = next((w for k, w in LAMPADAS if k in v), 5)
                rq = 12.8 ** 2 / w
                a, b = nm["+"], nm["-"]
                tau = 0.02 + 0.002 * w  # filamento grande demora mais a esquentar
                self.L(f"B{ref} {a} {b} I=V({a},{b})/({fmt(rq)}*(0.1+0.9*V(th_{ref})))")
                self.L(f"Bth_{ref} pw_{ref} 0 V=min(1.2,V({a},{b})*V({a},{b})/({fmt(rq)}*(0.1+0.9*V(th_{ref})))/{fmt(w)})")
                self.L(f"Rth_{ref} pw_{ref} th_{ref} 1\nCth_{ref} th_{ref} 0 {fmt(tau)}")
                self.sensores.append(("lampada", ref, f"I(B{ref})", w))
                self.org(ref, f"lâmpada incandescente aproximada: quente = 12,8²/P, fria = 1/10 disso (corrente de partida)")
            elif lib == "Device:Buzzer":
                lb = float(self.cen.get("l_buzina", 0) or 0)     # indutância da bobina (H): desligamento indutivo
                if lb > 0:
                    self.L(f"R{ref} {nm['+']} m_{ref} 3\nL{ref} m_{ref} {nm['-']} {fmt(lb)} Rpar=1k")
                    self.org(ref, f"buzina como resistência de 3 Ω + {lb * 1e3:g} mH (bobina; o interruptor interno não entra)")
                else:
                    self.L(f"R{ref} {nm['+']} {nm['-']} 4"); self.org(ref, "buzina como resistência (≈3 A em 12 V, típico)")
            elif lib == "Motor:Fan":
                self.L(f"R{ref} {nm['+']} m_{ref} 4.7\nL{ref} m_{ref} {nm['-']} 2m"); self.sensores.append(("carga", ref, f"I(L{ref})", 35))
                self.org(ref, "ventoinha 35 W como resistência + indutância (sem força contraeletromotriz: partida otimista)")
            elif lib in ("Switch:SW_SPST", "Switch:SW_Push", "Switch:SW_Push_Open"):
                nome = {"E9": "freio_d", "E46": "freio_t", "E8": "buzina", "E10": "corta", "E37": "oleo", "E23": "ignicao",
                        "E24": "ignicao"}.get(ref)
                val = ch.get(nome, 0)
                if lib == "Switch:SW_Push_Open":  # NF: abre quando acionado
                    val = [(t, 1 - y) for t, y in val] if isinstance(val, list) else 1 - val
                a, b = list(nm.values())[:2]
                self.chave(ref, a, b, val, nome); self.org(ref, "chave do chicote (estado pelo cenário)")
            elif lib == "Agrale:Caixa_Seletor_de_farol":
                self.chave(ref + "A", nm["COM"], nm["ALTO"], 1 if ch["farol"] == "alto" else 0, "farol")
                self.chave(ref + "B", nm["COM"], nm["BAIXO"], 1 if ch["farol"] == "baixo" else 0, "farol")
                self.org(ref, "chave do chicote (estado pelo cenário)")
            elif lib == "Agrale:Caixa_Comando_de_seta":
                lado = lambda x, v: [(t, int(y == x)) for t, y in v] if isinstance(v, list) else int(v == x)
                self.chave(ref + "E", nm["COM"], nm["ESQ"], lado("esq", ch["seta"]), "seta")
                self.chave(ref + "D", nm["COM"], nm["DIR"], lado("dir", ch["seta"]), "seta")
                self.org(ref, "chave do chicote (estado pelo cenário)")
            elif lib == "RF_Module:ESP32-S3-WROOM-1":
                self.esp32(ref, nm)
            elif lib == "74xx:74HC595":
                for p in "ABCDEFGH":
                    rede = nm.get("Q" + p)
                    if rede and not rede.startswith("nc_"):
                        self.saida_firmware(ref + "_Q" + p, rede, nm["VCC"])
                self.L(f"R{ref}_cons {nm['VCC']} 0 33k")
                self.org(ref, "74HC595: saídas como fontes controladas pelo cenário (é o firmware que escolhe), 50 Ω")
            elif lib == "Regulator_Switching:LMR16006YQ5":
                vin, en, vo = nm["VIN"], nm["~{SHDN}"], nm["FB"]
                self.L(f"B{ref}_o x_{ref} 0 V=5*min(1,max(0,(V({vin})-4.3)/.6))*min(1,max(0,(V({en})-1)/.4))*min(1,time/1m)")  # partida suave interna
                self.L(f"R{ref}_o x_{ref} s_{ref} 20m\nV{ref}_o s_{ref} {vo} 0")
                self.L(f"B{ref}_i {vin} 0 I=V({vo})*I(V{ref}_o)/(0.85*max(V({vin}),3))+0.1m")
                self.sensores.append(("regulador", ref, f"I(V{ref}_o)", 0.6))
                self.org(ref, "LMR16006 comportamental: 5 V ideal acima de ~4,9 V na entrada, 85 % de rendimento (sem chaveamento)")
            elif lib == "Regulator_Linear:AP2112K-3.3":
                vin, en, vo = nm["VIN"], nm["EN"], nm["VOUT"]
                self.L(f"B{ref}_o x_{ref} 0 V=min(3.3,max(0,V({vin})-.25))*min(1,max(0,(V({en})-1)/.4))*min(1,time/2m)")
                self.L(f"R{ref}_o x_{ref} s_{ref} 50m\nV{ref}_o s_{ref} {vo} 0")
                self.L(f"B{ref}_i {vin} 0 I=max(0,I(V{ref}_o))+55u")
                self.sensores.append(("regulador", ref, f"I(V{ref}_o)", 0.6))
                self.org(ref, "AP2112 comportamental: 3,3 V com queda de 250 mV, limite 600 mA conferido pela corrente")
            elif lib == "Agrale:LM393":
                self.modelos.add(".model COMP SW(Ron=50 Roff=1G Vt=0 Vh=1m)")
                for u in "AB":
                    out = nm.get("OUT" + u)
                    if not out or out.startswith("nc_"):
                        continue
                    self.L(f"B{ref}{u}_c c_{ref}{u} 0 V=V({nm['IN' + u + '-']})-V({nm['IN' + u + '+']})")
                    self.L(f"S{ref}{u} {out} 0 c_{ref}{u} 0 COMP")
                self.L(f"R{ref}_cons {nm['VCC']} 0 7k")
                self.org(ref, "LM393 comportamental: dois comparadores de coletor aberto ideais, ~0,7 mA de consumo")
            elif lib == "Regulator_Linear:L78L05_SOT89":
                vin, vo = nm["IN"], nm["OUT"]
                self.L(f"B{ref}_o x_{ref} 0 V=min(5,max(0,V({vin})-1.7))*min(1,time/1m)")
                self.L(f"R{ref}_o x_{ref} s_{ref} 1\nV{ref}_o s_{ref} {vo} 0")
                self.L(f"B{ref}_i {vin} 0 I=max(0,I(V{ref}_o))+3m")
                self.sensores.append(("regulador", ref, f"I(V{ref}_o)", 0.1))
                self.org(ref, "78L05 comportamental: 5 V com queda de 1,7 V, 3 mA de consumo próprio, limite 100 mA")
            elif lib == "Device:R_Potentiometer_Trim":
                rt = valor(v) or 1e3
                self.L(f"R{ref}_a {self.n(P['1'])} {self.n(P['2'])} {fmt(rt / 2)}")
                self.L(f"R{ref}_b {self.n(P['2'])} {self.n(P['3'])} {fmt(rt / 2)}")
                self.org(ref, "trimpot no meio do curso")
            elif lib == "Comparator:LMV331":
                self.L(f"B{ref}_c c_{ref} 0 V=V({nm['-']})-V({nm['+']})")
                self.L(f"S{ref} {self.n(P['4'])} 0 c_{ref} 0 COMP")
                self.modelos.add(".model COMP SW(Ron=50 Roff=1G Vt=0 Vh=1m)")
                self.org(ref, "LMV331 comportamental: saída coletor aberto ideal")
            elif lib == "Reference_Voltage:TL431DBZ":
                # referência em paralelo: puxa corrente de K para A quando REF passa de 2,495 V (ganho ~20 A/V)
                self.L(f"B{ref} {nm['K']} {nm['A']} I=10u+max(0,(V({nm['REF']})-V({nm['A']})-2.495)*20)")
                self.L(f"C{ref} {nm['K']} {nm['A']} 1n")
                self.org(ref, "TL431 comportamental (2,495 V)")
            elif lib == "Amplifier_Operational:MCP6001-OT":
                out = self.n(P["1"])
                self.L(f"B{ref} a_{ref} 0 V=min(V({nm['V+']}),max(0,1e4*(V({nm['+']})-V({nm['-']}))))")
                self.L(f"R{ref}_a a_{ref} b_{ref} 1k\nC{ref}_a b_{ref} 0 10n")
                self.L(f"E{ref} e_{ref} 0 b_{ref} 0 1\nR{ref}_o e_{ref} {out} 30")
                self.org(ref, "MCP6001 comportamental: ganho 80 dB, saída rail-to-rail, 30 Ω")
            elif lib == "Timer:TLC555xD":
                # o LTspice não traz TLC555: modelo comportamental CMOS (limiares 1/3 e 2/3 pelo CONT, RESET ~1,1 V
                # com corrente desprezível, saída rail-to-rail ~50 Ω, descarga ~10 Ω)
                o = "GND TRIG OUT ~{RST} CONT THRES DISCH VCC".split()
                self.L(f"X{ref} " + " ".join(nm[p] for p in o) + " TLC555B")
                self.modelos.add(TLC555B)
                self.org(ref, "TLC555 comportamental (CMOS)")
            elif lib == "Timer:NE555D":
                o = "GND TRIG OUT ~{RST} CONT THRES DISCH VCC".split()
                self.L(f"X{ref} " + " ".join(nm[p] for p in o) + " NE555")
                self.libs.add("NE555.sub")
                self.org(ref, "NE555 da biblioteca do LTspice")
            else:
                self.fora[ref] = f"sem tradução ({lib})"
        # estator (a peça fica de fora): com o motor girando, uma fase do regulador shunt (−0,7 a 15 V, 60 Hz) no fio que
        # a placa lê em J2.16 para liberar o farol (2026-12-10). Chave "motor" do cenário (padrão: girando)
        if any(x == "ESTATOR_A" for c in self.c.values() for x in c["pinos"].values()):
            x = no("ESTATOR_A")
            self.nos.add(x)
            self.L(f"Vctl_motor ctl_motor 0 {self.onda(ch.get('motor', 1))}")
            self.L("Bestator e_est 0 V=V(ctl_motor)*max(-0.7,min(15,40*sin(6.2832*60*time)))")
            self.L(f"Restator e_est {x} 1")
            self.org("estator", "fase do estator: fonte do cenário (motor girando)")
        if cen.get("curto"):
            rede, t, r = cen["curto"]
            # o curto fica na ponta do fio (na peça), se a rede for do chicote: é onde um fio costuma encostar no chassi;
            # para curto no conector da caixa, peça a rede pelo nome exato com "!" no fim (ex.: "SETA_E!")
            todos = {no(x) for c in self.c.values() for x in c["pinos"].values()} | self.nos
            if rede.endswith("!"):
                alvo = rede[:-1] if rede[:-1] in todos else None
            else:
                alvo = next((x for x in (rede + "_ch", rede + "_fr", rede, "t_" + rede, "f_" + rede) if x in todos), None)
            assert alvo, rede
            # 1 µH ≈ 1 m de fio do chicote até o ponto do curto (sem isso a corrente sobe num passo só, o que não existe)
            self.L(f"Scurto {alvo} k_curto ctl_curto 0 CURTO\nLcurto k_curto 0 1u Rpar=20\nVctl_curto ctl_curto 0 PWL(0 0 {fmt(t)} 0 {fmt(t + 1e-6)} 1)")
            self.modelos.add(f".model CURTO SW(Ron={fmt(r)} Roff=100Meg Vt=.5)")
            self.sensores.append(("curto", "curto", "I(Lcurto)", rede))
        return self

    def esp32(self, ref, nm):
        """A ESP32 não tem modelo: as saídas viram fontes (o firmware), as entradas ficam soltas e são medidas."""
        saidas = {"PISCA_ALERTA", "PISCA_NORMAL", "FREIO_CTL", "FAN_CTL", "SR_DADOS", "SR_CLK", "SR_LATCH", "LED_ST"}
        v33 = nm["3V3"]
        for p, n in nm.items():
            nome = n[2:] if n[:2] in ("t_", "f_") else n
            if nome in saidas:
                self.saida_firmware(ref + "_" + nome, n, v33)
            elif p.startswith("IO") and not n.startswith("nc_"):
                self.sensores.append(("entrada_esp", p, f"V({n})", nome))
        self.L(f"B{ref}_cons {v33} 0 I=0.08*min(1,max(0,(V({v33})-2.5)/.5))")
        self.L(f"R{ref}_en {nm['EN']} 0 100k")
        self.org(ref, "ESP32 sem modelo: consumo fixo de 80 mA no 3,3 V; saídas = fontes do cenário; entradas medidas")

    def saida_firmware(self, nome, rede, vcc):
        rede_nome = rede[2:] if rede[:2] in ("t_", "f_") else rede
        v = self.cen["esp"].get(rede_nome, 1 if rede_nome == "PISCA_NORMAL" else 0)   # PISCA_NORMAL tem pull-up
        if isinstance(v, str) and v.startswith("segue:"):
            # regra do firmware (domain/signaling.rs): a saída copia uma entrada ativa em 0 (ex.: a seta traseira segue
            # a dianteira, que pisca pelo NE555 da frente); o atraso do ciclo do firmware (~10 ms) fica de fora
            ent = self.n("/Caixa traseira (PCB)/" + v.split(":", 1)[1])
            self.L(f"Bfw_{nome} bw_{nome} 0 V=V({vcc})*0.5*(1-tanh((V({ent})-1.65)*20))\nRfw_{nome} bw_{nome} {rede} 50")
            return
        self.L(f"Vfw_{nome} fw_{nome} 0 {self.onda(v)}")
        self.L(f"Bfw_{nome} bw_{nome} 0 V=V(fw_{nome})*V({vcc})\nRfw_{nome} bw_{nome} {rede} 50")

    def texto(self, nome):
        cen = self.cen
        cab = [f"* Agrale 27.5 — cenário '{nome}': {cen['descricao']}",
               "* Gerado por simulacao/ltspice/potencia.py a partir da netlist do KiCad. Não edite: rode o gerador de novo.",
               "* Origem dos modelos:"]
        for txt, refs in sorted(self.origem.items(), key=lambda kv: -len(kv[1])):
            cab.append(f"*   {txt}: " + " ".join(refs))
        if self.fios:
            cab.append("* Fios do chicote (R + 0,8 µH/m, comprimento estimado): " + "; ".join(
                f"{r} {'tronco' if g == 'f' else 'até as peças'} {c} m {sec} mm²" for r, g, c, sec in self.fios))
        if self.fora:
            cab.append("* Fora da simulação: " + "; ".join(f"{r} ({m})" for r, m in sorted(self.fora.items())))
        # modelos da Infineon pelo caminho relativo à pasta do netlist (saida/ ou saida/painel/)
        rel = os.path.relpath(MODELOS, getattr(self, "pasta", SAIDA)).replace(os.sep, "/")
        corpo = [f".lib {(rel + '/' + a) if a.endswith('_encrypted.lib') else a}" for a in sorted(self.libs)]
        corpo += sorted(self.modelos)
        corpo += [f".param VBAT={cen['vbat']} TAMB={cen['tamb']} TERM_T=4 TERM_F=2 thermal_model=4",
                  "Vtamb tamb 0 PWL(0 0 1u 0 6u {TAMB})"]
        corpo += self.linhas
        # todo nó com um caminho DC para o GND (pinos soltos de CI, como os IS/OCT abertos)
        corpo += [f"Rfuga_{i} {x} 0 100Meg" for i, x in enumerate(sorted(self.nos - {"0"}))]
        tfim = cen["tfim"]
        corpo += [f".tran 0 {fmt(tfim)} 0 200u uic", ".options reltol=2m abstol=10n vntol=10u gmin=1e-10 method=gear",
                  ".save V(*) I(V*) I(B*) I(L*) I(S*)"]
        for tipo, ref, expr, _ in self.sensores:
            if tipo in ("profet", "polyfuse", "fusivel", "bateria", "regulador", "lampada", "carga", "curto"):
                # reguladores: o modelo comportamental carrega os capacitores de saída sem limite na partida; mede depois
                ini = f" FROM 5m TO {fmt(tfim)}" if tipo == "regulador" else ""
                corpo.append(f".meas tran {ref}_imax MAX {expr}{ini}")
                corpo.append(f".meas tran {ref}_imed AVG {expr} FROM {fmt(tfim * 0.6)} TO {fmt(tfim)}")
            if tipo == "profet":
                corpo.append(f".meas tran {ref}_tj MAX V(tj_{ref})")
                corpo.append(f".meas tran {ref}_i2t INTEG ({expr})*({expr})")   # A²s: aquecimento das trilhas no evento
            if tipo == "entrada_esp":
                # o primeiro 1 ms é a partida numérica (uic: tudo começa em 0 V de uma vez), não um evento do circuito
                corpo.append(f".meas tran esp_{ref}_vmax MAX {expr} FROM 1m TO {fmt(tfim)}")
                corpo.append(f".meas tran esp_{ref}_vmin MIN {expr} FROM 1m TO {fmt(tfim)}")
        for x in ("t_p5V", "t_p3V3", "t_IGN", "ACC", "FRENTE_12V", "f_p12F", "BATp"):
            if x in self.nos:
                corpo.append(f".meas tran v_{x}_min MIN V({x}) FROM 5m TO {fmt(tfim)}")
                corpo.append(f".meas tran v_{x}_max MAX V({x})")
        return "\n".join(cab + corpo + [".end", ""])


def plt(nos):
    """Curvas que o LTspice abre junto com o .net: tensões principais e correntes das chaves."""
    v = [x for x in ("BATp", "t_IGN", "ACC", "FRENTE_12V", "t_p5V", "t_p3V3") if x in nos]
    tr = " ".join(f'{{524290,0,"V({x})"}}' for x in v)
    return ("[Transient Analysis]\n{\n   Npanes: 1\n   {\n      traces: %d %s\n      X: ('m',0,0,0.05,0.5)\n"
            "      Y[0]: (' ',0,0,2,16)\n      Y[1]: ('_',0,1e+308,0,-1e+308)\n      Volts: (' ',0,0,0,0,2,16)\n"
            "      Log: 0 0 0\n      GridStyle: 1\n   }\n}\n" % (len(v), tr))


def mesclar(nome, e=None):
    """Cenário completo: BASE + o cenário com esse nome (ou o dicionário e, vindo da página)."""
    c = json.loads(json.dumps(BASE))
    e = CENARIOS[nome] if e is None else e
    for k, v in e.items():
        if isinstance(v, dict) and isinstance(c.get(k), dict):
            c[k].update(v)
        else:
            c[k] = v
    return c


def ler_log(caminho):
    res = {}
    for l in open(caminho, encoding="utf-8", errors="replace"):
        m = re.match(r"(\w+): .*?=(-?[\d.eE+-]+)", l)
        if m:
            res[m.group(1).lower()] = float(m.group(2))
    return res


def rodar(nome, comps, executar=True, cen=None, pasta=SAIDA):
    cen = cen or mesclar(nome)
    g = Gerador(comps, cen).gerar()
    g.pasta = pasta
    os.makedirs(pasta, exist_ok=True)
    net = os.path.join(pasta, nome + ".net")
    open(net, "w", encoding="utf-8").write(g.texto(nome))
    open(os.path.join(pasta, nome + ".plt"), "w").write(plt(g.nos))
    if not executar:
        return net, None
    subprocess.run([os.path.join(AQUI, "ltspice.sh"), net], stdout=subprocess.DEVNULL, check=False)
    log = net[:-4] + ".log"
    res = ler_log(log) if os.path.exists(log) else {}
    erros = [l.strip() for l in open(log, encoding="utf-8", errors="replace")
             if re.search(r"error|singular|timestep too small|failed", l, re.I)] if os.path.exists(log) else ["sem .log"]
    json.dump(dict(cenario=nome, descricao=cen["descricao"], medidas=res, erros=erros, sensores=g.sensores,
                   fora=g.fora), open(net[:-4] + ".json", "w"), ensure_ascii=False, indent=1)
    return net, (res, erros, g)


def relatorio(nome, res, erros, g):
    print(f"\n=== {nome}: {mesclar(nome)['descricao']}")
    for e in erros[:5]:
        print("  ERRO:", e)
    for tipo, ref, _, lim in g.sensores:
        k = ref.lower()
        if tipo == "profet" and k + "_imax" in res:
            print(f"  {ref:5} {lim:14} I máx {res[k + '_imax']:8.2f} A   I final {res[k + '_imed']:7.2f} A   Tj máx {res.get(k + '_tj', float('nan')):6.1f} °C")
        elif tipo in ("fusivel", "polyfuse", "bateria", "regulador", "curto") and k + "_imax" in res:
            extra = f"(nominal {lim} A)" if isinstance(lim, float) else ""
            print(f"  {ref:5} {tipo:14} I máx {res[k + '_imax']:8.2f} A   I final {res[k + '_imed']:7.3f} A  {extra}")
    for x in ("t_p5V", "t_p3V3", "t_IGN", "ACC", "FRENTE_12V", "f_p12F"):
        k = f"v_{x.lower()}"
        if k + "_min" in res:
            print(f"  {x:12} {res[k + '_min']:6.2f} … {res[k + '_max']:6.2f} V")
    fora = [(ref, lim, res.get(f"esp_{ref.lower()}_vmin"), res.get(f"esp_{ref.lower()}_vmax")) for t, ref, _, lim in g.sensores
            if t == "entrada_esp"]
    ruins = [f for f in fora if f[2] is not None and (f[2] < -0.3 or f[3] > 3.6)]
    print(f"  entradas da ESP32: {len(fora)} medidas, {len(ruins)} fora de −0,3…3,6 V" + "".join(f"\n    {r[0]} {r[1]}: {r[2]:.2f}…{r[3]:.2f} V" for r in ruins))


for _k in [k for k in CENARIOS if k.startswith("curto_")] + ["andando", "tudo_ligado"]:
    CENARIOS[_k + "+sel"] = dict(CENARIOS[_k], **SELETIVA, descricao=CENARIOS[_k]["descricao"] + " [variante seletiva]")


def main(args):
    if "--listar" in args:
        for k, v in CENARIOS.items():
            print(f"{k:18} {v['descricao']}")
        return
    executar = "--sem-rodar" not in args
    pasta = os.path.join(REPO, "kicad")
    if "--kicad" in args:
        pasta = args[args.index("--kicad") + 1]
    nomes = [a for a in args if a in CENARIOS] or list(CENARIOS)
    falta = [a for p in PROFET.values() for a in [p[1]] if not os.path.exists(os.path.join(MODELOS, a))]
    if falta:
        sys.exit(f"faltam os modelos da Infineon em {MODELOS}: {falta} (ver README.md)")
    comps = ler(exportar(pasta))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(int(os.environ.get("LTSPICE_PARALELO", "3"))) as ex:   # cada LTspice usa ~8 núcleos
        for n, (net, r) in zip(nomes, ex.map(lambda n: rodar(n, comps, executar), nomes)):
            if r:
                relatorio(n, *r)
            else:
                print("gerado:", os.path.relpath(net, REPO))


if __name__ == "__main__":
    main(sys.argv[1:])
