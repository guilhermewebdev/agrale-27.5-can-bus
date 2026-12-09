"""Verificação de corrente nas placas roteadas: aquecimento das trilhas e vias (IPC-2221) e das chaves de potência.

Para cada rede de potência, as trilhas e vias da placa viram uma rede de resistores (cobre: largura, comprimento,
espessura); a fonte (conector ou saída da chave) fica a 0 V e cada carga puxa a sua corrente. A solução dá a corrente
em cada trecho, inclusive quando ela se divide entre caminhos ou vias em paralelo. Cada trecho tem de ficar abaixo de
DT_MAX de aquecimento com a corrente de projeto (carga estimada × MARGEM). O plano de terra não entra na conta: as
trilhas sozinhas têm de dar conta (o plano vira reforço).

As cargas são estimativas de peças típicas (lâmpadas halógenas, ventoinha de radiador de moto). Os testes de bancada
dizem o valor real: troque aqui e rode de novo. Regimes:
  continua   soma nos alimentadores (a rede que alimenta a chave dessa carga)
  pisca      setas: metade do tempo acesa; aquece como √0,5 da corrente (valor eficaz)
  ramo       só no próprio ramo: buzina (momentânea) e farol baixo (alterna com o alto); não soma nos alimentadores

    ./ferramentas.sh python3 kicad/correntes.py         # confere as placas já roteadas
"""
import math
import os
import sys

import numpy as np
import pcbnew

MARGEM = 1.25         # folga sobre a carga estimada (durabilidade: trilha e chave trabalham mais frias)
DT_MAX = 20.0         # aquecimento máximo de trilha/via com a corrente de projeto (°C, IPC-2221)
COBRE_OZ = 1.0        # cobre externo (1 oz = 35 µm); a JLCPCB faz 2 oz como opção
# traseira (4 camadas): 2 oz nas faces de fora. Com 1 oz o BAT+ (25 A) chegava a +538 °C e o IGN a +191 °C: o cobre de
# reforço não cabe entre as peças vizinhas (decisão de 2026-12-05). A frente segue com 1 oz (+27 °C no pior trecho)
COBRE_OZ_TRASEIRA = 1.0   # placa simples (2026-12-06): no site, 2 oz em 4 camadas custava R$ 237 a placa contra R$ 43 com
                          # 1 oz; as trilhas de potência são alargadas (pré-roteamento até 4 mm) em vez de engrossar o cobre


COBRE_OZ_FRENTE = 2.0    # a FRENTE_12V (6,5 A) passava de +45 °C com 1 oz; trilha mais larga não fecha a rota (2 camadas)
COBRE_OZ_TRASEIRA_CIMA = 1.0   # o andar de cima da traseira só tem sinais e 5/3,3 V: 2 oz ali era US$ 15 sem uso


def oz_de(frente, cima=False):
    if frente:
        return COBRE_OZ_FRENTE
    return COBRE_OZ_TRASEIRA_CIMA if cima else COBRE_OZ_TRASEIRA
METALIZACAO_MM = 0.018  # parede do furo metalizado (mínimo da JLCPCB)
RHO = 1.72e-8         # Ω·m, cobre a 20 °C
T_AMBIENTE = 60.0     # dentro da caixa, ao sol e perto do motor (°C)
TJ_MAX = 125.0        # junção das chaves com folga (o limite absoluto é 150 °C)
RTH_JA = {2: 55.0, 4: 40.0}   # K/W da PG-TSDSO-14 com a área de cobre destas placas (estimativa; 2s2p JEDEC ≈ 30)
# resistência de condução a quente (≈ 150 °C, ~1,8 × a de 25 °C; datasheets Infineon)
RDSON_QUENTE = {"BTS7008-2EPA": 0.016, "BTS7040-2EPA": 0.036, "BTS7004-1EPP": 0.0072, "BTS7008-1EPP": 0.0144, "BTG7007A-1EPW": 0.0126}

PISCA = math.sqrt(0.5)


# Tensão: as correntes da tabela são as nominais a 12 V (potência da lâmpada / 12 V). Com o motor ligado o
# regulador-retificador segura a bateria em ~14,2–14,4 V, e lâmpada, ventoinha e buzina puxam mais (carga resistiva:
# I ∝ V; o filamento esquenta e sobe um pouco a resistência, então isto fica do lado seguro). O dimensionamento usa
# 14,4 V. Regulador em curto (17–18 V) é falha: o firmware corta as cargas não essenciais em segundos (PROTECOES.md, 5).
TENSAO_NOMINAL = 12.0
TENSAO_PROJETO = 14.4


def carga(i, regime="continua", nome=""):
    return {"i": i * TENSAO_PROJETO / TENSAO_NOMINAL, "regime": regime, "nome": nome}


# rede -> (fonte, {pino ou peça da carga: carga(...) ou "REDE" (a corrente que essa rede puxa)})
# fonte/carga: "J1.12" = pino 12 do J1; "U6" = todos os pinos da peça nessa rede
FRENTE = {}             # placa simples: sem caixa na frente (faróis e setas dianteiras saem da caixa pelo J2)
TRASEIRA = {
    # U1: o seletor do punho alterna baixo e alto (Q1 apaga o baixo com o alto ligado): baixo como "ramo"
    "FAROL_BAIXO": ("U1", {"J1.1": carga(2.9, "ramo", "farol baixo 35 W (alterna com o alto)")}),
    "FAROL_ALTO":  ("U1", {"J1.2": carga(2.9, nome="farol alto 35 W")}),
    # cada canal das setas alimenta a traseira (J1) e a dianteira (J2) do mesmo lado
    "SETA_E":      ("U2", {"J1.6": carga(0.85, "pisca", "seta traseira 10 W"), "J1.3": carga(0.85, "pisca", "seta dianteira 10 W")}),
    "SETA_D":      ("U2", {"J1.7": carga(0.85, "pisca", "seta traseira 10 W"), "J1.4": carga(0.85, "pisca", "seta dianteira 10 W")}),
    "LUZ_FREIO":   ("U3", {"J1.9": carga(1.75, nome="luz de freio 21 W")}),
    "BUZINA":      ("U3", {"J1.10": carga(4.2, "ramo", "buzina Bosch de moto ~50 W (momentânea)")}),
    "COOLER":      ("U4", {"J1.11": carga(2.9, nome="ventoinha do radiador 35 W")}),
    "ACC":         ("U4", {"J1.8": carga(0.55, nome="lanterna (ilumina também a placa) e mostrador"),
                           "J1.5": carga(0.5, nome="posição 5 W, painel e o comum dos punhos")}),
    # cada chip puxa da BAT+ (pad exposto) a soma dos seus dois canais
    "BAT+":        ("J3.1", {"U1": ("FAROL_BAIXO", "FAROL_ALTO"), "U2": ("SETA_E", "SETA_D"), "U3": ("LUZ_FREIO", "BUZINA"),
                             "U4": ("COOLER", "ACC"), "F1": carga(0.5, nome="AUX")}),
}
CHAVES = {"U1": "BTS7008-2EPA", "U2": "BTS7040-2EPA", "U3": "BTS7008-2EPA", "U4": "BTS7040-2EPA"}


def i_alim(tabela, c, outras=None):
    """Quanto a carga c puxa do alimentador (eficaz, sem a margem); "ramo" não soma."""
    if isinstance(c, tuple):              # chip de dois canais: soma das duas redes de saída
        return sum(i_alim(tabela, x, outras) for x in c)
    if isinstance(c, str):
        return i_rede(outras, "FRENTE_12V") if c == "@FRENTE" else i_rede(tabela, c, outras)
    if c["regime"] == "ramo":
        return 0.0
    return c["i"] * (PISCA if c["regime"] == "pisca" else 1.0)


def i_rede(tabela, rede, outras=None):
    """Corrente eficaz (sem a margem) que a rede puxa da fonte."""
    return sum(i_alim(tabela, c, outras) for c in tabela[rede][1].values()) if tabela else 0.0


def i_proprio(tabela, c, outras=None):
    """Corrente no ramo da carga quando ela mesma está no máximo (buzina tocando, farol baixo aceso)."""
    if isinstance(c, tuple):
        return sum(i_proprio(tabela, x, outras) for x in c)
    if isinstance(c, str):
        if c == "@FRENTE":
            return i_rede(outras, "FRENTE_12V")
        return max([i_rede(tabela, c, outras)] + [i_proprio(tabela, x, outras) for x in tabela[c][1].values()])
    return c["i"] * (PISCA if c["regime"] == "pisca" else 1.0)


def dt_ipc2221(i, area_mil2, interna=False):
    k = 0.024 if interna else 0.048
    return (i / (k * area_mil2 ** 0.725)) ** (1 / 0.44) if area_mil2 > 0 else float("inf")


def i_ipc2221(dt, area_mil2, interna=False):
    return (0.024 if interna else 0.048) * dt ** 0.44 * area_mil2 ** 0.725


MIL = 0.0254  # mm


def espessura_mm(board, camada):
    if camada in (pcbnew.F_Cu, pcbnew.B_Cu):
        nome = os.path.basename(board.GetFileName())
        return 0.035 * oz_de("frente" in nome, "cima" in nome)
    return 0.0175          # internas: 0,5 oz (padrão da JLCPCB em 4 camadas)


def distancia_seg(pt, t):
    """Distância (mm) do ponto à linha central da trilha."""
    ax, ay, bx, by = t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y
    dx, dy = bx - ax, by - ay
    f = max(0.0, min(1.0, ((pt.x - ax) * dx + (pt.y - ay) * dy) / (dx * dx + dy * dy))) if dx or dy else 0.0
    return pcbnew.ToMM(int(math.hypot(pt.x - (ax + f * dx), pt.y - (ay + f * dy))))


def largura_cobre(polys, t):
    """Largura (mm) do cobre preenchido atravessando a trilha t, medida na perpendicular a 25, 50 e 75 % do
    comprimento; fica a menor. 0 se não há cobre sobre a linha central."""
    if not polys:
        return 0.0
    ax, ay, bx, by = t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y
    L = math.hypot(bx - ax, by - ay)
    if L == 0:
        return 0.0
    nx, ny = -(by - ay) / L, (bx - ax) / L
    passo = pcbnew.FromMM(0.1)
    dentro = lambda x, y: any(p.Contains(pcbnew.VECTOR2I(int(x), int(y))) for p in polys)
    medidas = []
    for f in (0.25, 0.5, 0.75):
        cx, cy = ax + (bx - ax) * f, ay + (by - ay) * f
        if not dentro(cx, cy):
            return 0.0
        total = 0
        for sinal in (1, -1):
            k = 1
            while k < 100 and dentro(cx + sinal * nx * passo * k, cy + sinal * ny * passo * k):
                k += 1
            total += k - 1
        medidas.append(pcbnew.ToMM(passo) * (total + 1))
    return min(medidas)


def resolver_laplaciano(n, a, b, g, I, livre, tol=1e-10):
    """Resolve G·V = I só nos nós livres (os outros ficam em 0 V), G = Laplaciano dos ramos (a, b, condutância g).
    Gradiente conjugado com pré-condicionador de Jacobi: memória proporcional ao número de ramos."""
    d = np.bincount(a, g, n) + np.bincount(b, g, n)
    m = livre.astype(float)

    def mult(x):
        return m * (d * x - np.bincount(a, g * x[b], n) - np.bincount(b, g * x[a], n))
    if livre.sum() <= 2000:               # pequeno: solução direta (exata)
        idx = np.flatnonzero(livre)
        pos = -np.ones(n, int); pos[idx] = np.arange(len(idx))
        G = np.zeros((len(idx), len(idx)))
        for x, y, gg in zip(a, b, g):
            px, py = pos[x], pos[y]
            if px >= 0: G[px, px] += gg
            if py >= 0: G[py, py] += gg
            if px >= 0 and py >= 0: G[px, py] -= gg; G[py, px] -= gg
        V = np.zeros(n); V[idx] = np.linalg.solve(G, I[idx]); return V
    inv = np.where(livre, 1.0 / np.where(d > 0, d, 1.0), 0.0)
    rhs = m * I
    x = np.zeros(n); r = rhs.copy(); z = inv * r; p = z.copy(); rz = r @ z
    alvo = tol * max(np.linalg.norm(rhs), 1e-30)
    for _ in range(20 * n):
        Ap = mult(p)
        alfa = rz / (p @ Ap)
        x += alfa * p; r -= alfa * Ap
        if np.linalg.norm(r) < alvo:
            break
        z = inv * r; rz2 = r @ z; p = z + (rz2 / rz) * p; rz = rz2
    return x


def resolver(board, rede, fonte, cargas):
    """Rede de resistores das trilhas/vias/pads da rede; devolve (elementos com corrente, cargas sem caminho)."""
    net = board.FindNet(rede)
    if net is None:
        return None, []
    nc = net.GetNetCode()
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    nos = {}

    def no(chave):
        return nos.setdefault(chave, len(nos))

    def pads_de(alvo):
        ref, _, pino = alvo.partition(".")
        fp = fps.get(ref)
        if fp is None:
            return []
        return [p for p in fp.Pads() if p.GetNetCode() == nc and (not pino or p.GetNumber() == pino)]

    elementos = []   # (a, b, R, descrição, área mil², interna, comprimento mm)
    todos_pads = [p for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetCode() == nc]
    # pads de uma mesma peça na mesma rede ficam ligados por dentro (resistência desprezível)
    por_peca = {}
    for p in todos_pads:
        por_peca.setdefault(p.GetParentFootprint().GetReference(), []).append(p)
    for ref, ps in por_peca.items():
        if ref.startswith("J"):         # conector: cada pino é um ponto separado (sem ligação interna entre pinos)
            continue
        for p in ps:
            elementos.append((no(("pad", ref, p.GetNumber())), no(("peca", ref)), 1e-6, None, 0, False, 0, 1.0))
    vias = [t for t in board.GetTracks() if t.GetNetCode() == nc and t.Type() == pcbnew.PCB_VIA_T]
    trilhas = [t for t in board.GetTracks() if t.GetNetCode() == nc and t.Type() == pcbnew.PCB_TRACE_T]

    def ponto(pt, camada):
        """Nó da ponta de trilha; se ela cai numa via e num pad ao mesmo tempo, os dois ficam ligados a ela."""
        aqui = no(("pt", camada, round(pt.x / 1000), round(pt.y / 1000)))
        for v in vias:
            if v.HitTest(pt):
                elementos.append((aqui, no(("via", v.m_Uuid.AsString(), camada)), 1e-6, None, 0, False, 0, 1.0))
        for p in todos_pads:
            if p.IsOnLayer(camada) and p.HitTest(pt):
                elementos.append((aqui, no(("pad", p.GetParentFootprint().GetReference(), p.GetNumber())), 1e-6, None, 0, False, 0, 1.0))
        return aqui

    # cobre de reforço (áreas da própria rede): largura medida em volta de cada trilha, na face dela e na outra
    # (a outra só conta se houver vias da rede ao longo da trilha ligando as faces)
    cheios = {}
    for z in board.Zones():
        if z.GetNetCode() == nc and not z.GetIsRuleArea():
            for cam in board.GetEnabledLayers().CuStack():      # faces e internas (plano de BAT+ na In2)
                if z.IsOnLayer(cam):
                    cheios.setdefault(cam, []).append(z.GetFilledPolysList(cam))
    meio_trilha = []                     # pontos intermediários das trilhas (ligam à malha)
    nos_trilha = []                      # (trilha, camada, [(nó, posição)]) para as ligações por sobreposição
    for t in trilhas:
        cam = t.GetLayer()
        L = pcbnew.ToMM(t.GetLength())
        w = pcbnew.ToMM(t.GetWidth())
        e = espessura_mm(board, cam)
        larg = [w]                       # o cobre das áreas em volta entra pela malha (abaixo), em paralelo
        W = sum(larg)
        area = (w / MIL) * (e / MIL)
        meio_ = pcbnew.VECTOR2I((t.GetStart().x + t.GetEnd().x) // 2, (t.GetStart().y + t.GetEnd().y) // 2)
        desc = f"trilha {w:.2f} mm em {board.GetLayerName(cam)} em ({pcbnew.ToMM(meio_.x):.0f}, {pcbnew.ToMM(meio_.y):.0f}) mm"
        # em pedaços de até 2 × MALHA_MM: cada ponto intermediário liga à malha da área de cobre em volta (a trilha fica
        # fundida com o preenchimento da própria rede ao longo de todo o comprimento)
        n_ = max(1, math.ceil(L / (2 * MALHA_MM)))     # sempre em pedaços: outra trilha pode encostar no meio
        a_, b_ = t.GetStart(), t.GetEnd()
        nos_t = [ponto(a_, cam)]
        for k in range(1, n_):
            q = pcbnew.VECTOR2I(int(a_.x + (b_.x - a_.x) * k / n_), int(a_.y + (b_.y - a_.y) * k / n_))
            kq = no(("seg", t.m_Uuid.AsString(), k))
            meio_trilha.append((kq, q, cam, t.GetWidth(), (b_.x - a_.x) / max(1, t.GetLength()), (b_.y - a_.y) / max(1, t.GetLength())))
            nos_t.append(kq)
        nos_t.append(ponto(b_, cam))
        pos_t = [a_] + [pcbnew.VECTOR2I(int(a_.x + (b_.x - a_.x) * k / n_), int(a_.y + (b_.y - a_.y) * k / n_))
                        for k in range(1, n_)] + [b_]
        nos_trilha.append((t, cam, list(zip(nos_t, pos_t))))
        Rp = RHO * (L / n_ / 1000) / (W / 1000 * e / 1000) if L > 0 else 1e-6
        for k0, k1 in zip(nos_t, nos_t[1:]):
            elementos.append((k0, k1, max(Rp, 1e-6), desc, area, cam not in (pcbnew.F_Cu, pcbnew.B_Cu), L / n_, 1.0))
    # via coberta pelo cobre de uma trilha (grupo de vias do pré-roteamento em volta da ponta): liga ao nó mais perto
    # dela; antes só a via exatamente na ponta contava e o grupo inteiro aparecia como uma via só (COOLER a +80 °C)
    for t, cam, nps in nos_trilha:
        for v in vias:
            if v.IsOnLayer(cam) and distancia_seg(v.GetPosition(), t) * 1e6 <= t.GetWidth() / 2:
                k2 = min(nps, key=lambda x: (x[1].x - v.GetPosition().x) ** 2 + (x[1].y - v.GetPosition().y) ** 2)[0]
                elementos.append((no(("via", v.m_Uuid.AsString(), cam)), k2, 1e-6, None, 0, False, 0, 1.0))
    # trilha que termina em cima de outra (sem ponta em comum): o Freerouting liga assim, por sobreposição do cobre.
    # A ponta liga ao nó mais perto da outra trilha (pedaços de até 1 mm); antes essa ligação não existia e a carga
    # aparecia "sem caminho por trilha" numa placa sem erro de DRC
    for t, cam, nps in nos_trilha:
        for kp, pt in (nps[0], nps[-1]):
            for t2, cam2, nps2 in nos_trilha:
                if t2 is t or cam2 != cam:
                    continue
                if distancia_seg(pt, t2) * 1e6 <= t2.GetWidth() / 2 + t.GetWidth() / 2 - 1000:
                    k2 = min(nps2, key=lambda x: (x[1].x - pt.x) ** 2 + (x[1].y - pt.y) ** 2)[0]
                    if k2 != kp:
                        elementos.append((kp, k2, 1e-6, None, 0, False, 0, 1.0))
    # áreas de cobre da rede como malha de condutores: células de MALHA_MM no preenchimento, cada uma ligada às vizinhas
    # (resistência de folha: ρ/espessura por quadrado); pads, vias e pontas de trilha ligam à célula onde caem. Antes
    # contava só o cobre colado em cada trilha, e uma faixa larga que não segue a trilha do roteador (J3 -> chaves)
    # não entrava no cálculo
    h = pcbnew.FromMM(MALHA_MM)
    for cam, polys in cheios.items():
        e = espessura_mm(board, cam)
        celulas = {}
        for pl in polys:
            if pl.OutlineCount() == 0:
                continue
            bb = pl.BBox()
            for gi in range(bb.GetLeft() // h, bb.GetRight() // h + 1):
                for gj in range(bb.GetTop() // h, bb.GetBottom() // h + 1):
                    if (gi, gj) not in celulas and pl.Contains(pcbnew.VECTOR2I(gi * h, gj * h)):
                        celulas[(gi, gj)] = no(("malha", cam, gi, gj))
        # o preenchimento cobre também o cobre das trilhas da rede (já contado na própria trilha): essas células saem
        # da malha, e a ponta de cada trilha liga à célula livre mais perto
        for t in trilhas:
            if t.GetLayer() != cam:
                continue
            a_, b_ = t.GetStart(), t.GetEnd()
            meia = t.GetWidth() / 2
            for gi in range(min(a_.x, b_.x) // h - 1, max(a_.x, b_.x) // h + 2):
                for gj in range(min(a_.y, b_.y) // h - 1, max(a_.y, b_.y) // h + 2):
                    if (gi, gj) in celulas and distancia_seg(pcbnew.VECTOR2I(gi * h, gj * h), t) * 1e6 <= meia:
                        del celulas[(gi, gj)]
        if not celulas:
            continue
        R_q = RHO / (e / 1000)                       # Ω por quadrado
        area_q = (MALHA_MM / MIL) * (e / MIL)
        for (gi, gj), k in celulas.items():
            for vi, vj in ((gi + 1, gj), (gi, gj + 1)):
                k2 = celulas.get((vi, vj))
                if k2 is not None:
                    elementos.append((k, k2, R_q, f"área de cobre em {board.GetLayerName(cam)} (malha {MALHA_MM:g} mm)",
                                      area_q, cam not in (pcbnew.F_Cu, pcbnew.B_Cu), MALHA_MM, 1.0))

        def perto(pt, alcance=4):
            gi, gj = round(pt.x / h), round(pt.y / h)
            for r_ in range(alcance + 1):
                for di in range(-r_, r_ + 1):
                    for dj in range(-r_, r_ + 1):
                        if max(abs(di), abs(dj)) == r_ and (gi + di, gj + dj) in celulas:
                            return celulas[(gi + di, gj + dj)]
            return None

        def em_volta(pt, raio, direcao=None):
            """Células até raio (nm) do ponto: a trilha/via encosta na área pela borda inteira, não por uma célula só
            (ligada a uma célula, a corrente se espremia nela e aparecia um ponto quente falso). Com direcao (vetor da
            trilha), só a faixa transversal de meia célula para cada lado: os pontos vizinhos da mesma trilha (1 mm)
            não podem dividir células, senão o trecho entre eles fica em curto pela ligação de resistência zero."""
            gi, gj = round(pt.x / h), round(pt.y / h)
            n_ = int(raio / h) + 1
            ux, uy = direcao if direcao else (0.0, 0.0)
            ks = [celulas[(gi + di, gj + dj)] for di in range(-n_, n_ + 1) for dj in range(-n_, n_ + 1)
                  if (gi + di, gj + dj) in celulas and math.hypot(di, dj) * h <= raio
                  and (not direcao or abs(((gi + di) * h - pt.x) * ux + ((gj + dj) * h - pt.y) * uy) <= 0.5 * h)]
            if not ks:
                k = perto(pt, n_ + 2)
                ks = [k] if k is not None else []
            return ks
        for v in vias:
            for k in em_volta(v.GetPosition(), v.GetWidth(cam) / 2 + 1.5 * h):
                elementos.append((no(("via", v.m_Uuid.AsString(), cam)), k, 1e-6, None, 0, False, 0, 1.0))
        def dir_(t):
            dx, dy = t.GetEnd().x - t.GetStart().x, t.GetEnd().y - t.GetStart().y
            L_ = math.hypot(dx, dy)
            return (dx / L_, dy / L_) if L_ else None
        for t in trilhas:
            if t.GetLayer() == cam:
                for pt in (t.GetStart(), t.GetEnd()):
                    for k in em_volta(pt, t.GetWidth() / 2 + 1.5 * h, dir_(t)):
                        elementos.append((no(("pt", cam, round(pt.x / 1000), round(pt.y / 1000))), k, 1e-6, None, 0, False, 0, 1.0))
        for kq, q, c_, w_, *d_ in meio_trilha:
            if c_ == cam:
                for k in em_volta(q, w_ / 2 + 1.5 * h, d_):
                    elementos.append((kq, k, 1e-6, None, 0, False, 0, 1.0))
        for p_ in todos_pads:
            if not p_.IsOnLayer(cam):
                continue
            kp = no(("pad", p_.GetParentFootprint().GetReference(), p_.GetNumber()))
            bbp = p_.GetBoundingBox()
            sob = [celulas[(gi, gj)] for gi in range(bbp.GetLeft() // h, bbp.GetRight() // h + 1)
                   for gj in range(bbp.GetTop() // h, bbp.GetBottom() // h + 1)
                   if (gi, gj) in celulas and p_.HitTest(pcbnew.VECTOR2I(gi * h, gj * h))]
            if not sob:
                k = perto(p_.GetPosition())
                sob = [k] if k is not None else []
            for k in sob:
                elementos.append((kp, k, 1e-6, None, 0, False, 0, 1.0))
    esp_placa = 1.6
    cobres = [c for c in board.GetEnabledLayers().CuStack()]
    for v in vias:
        d = pcbnew.ToMM(v.GetDrillValue())
        area_mm2 = math.pi * d * METALIZACAO_MM
        R = RHO * (esp_placa / 1000) / (area_mm2 / 1e6) / (len(cobres) - 1)
        for c0, c1 in zip(cobres, cobres[1:]):   # o corpo da via liga as camadas vizinhas, em série
            elementos.append((no(("via", v.m_Uuid.AsString(), c0)), no(("via", v.m_Uuid.AsString(), c1)), R,
                              f"via furo {d:.2f} mm", area_mm2 / MIL ** 2, False, esp_placa / (len(cobres) - 1), 1.0))
    # via dentro de um pad (via-in-pad): liga direto ao pad em cada face onde ele existe. Sem isto, uma trilha que
    # chega pela outra face e desce pela via sobre o pad (U2/U4 na face de baixo, 2026-12-09) não ligava a nada e a
    # rede saía do relatório como se não existisse
    for v in vias:
        for p_ in todos_pads:
            for c_ in cobres:
                if p_.IsOnLayer(c_) and v.IsOnLayer(c_) and p_.HitTest(v.GetPosition()):
                    elementos.append((no(("via", v.m_Uuid.AsString(), c_)),
                                      no(("pad", p_.GetParentFootprint().GetReference(), p_.GetNumber())), 1e-6, None, 0, False, 0, 1.0))
    # fonte e cargas
    fonte_nos = [no(("pad", p.GetParentFootprint().GetReference(), p.GetNumber())) for p in pads_de(fonte)]
    injecoes = {}
    sem_caminho = []
    for alvo, i in cargas.items():
        ps = pads_de(alvo)
        if not ps or i <= 0:
            if not ps and i > 0 and alvo.split(".")[0] in fps:   # a peça está na placa mas não nesta rede: erro da tabela
                sem_caminho.append(alvo + " (não está na rede)")
            continue
        alvo_no = no(("peca", alvo)) if "." not in alvo else no(("pad", alvo.split(".")[0], alvo.split(".")[1]))
        injecoes[alvo_no] = injecoes.get(alvo_no, 0.0) + i
    if not fonte_nos:
        return None, list(cargas)
    # Laplaciano esparso (lista de ramos) e solução com a fonte aterrada; todos os pinos da fonte viram um nó só.
    # Sem matriz densa: com dezenas de milhares de nós ela ocupava >10 GB de RAM.
    n = len(nos)
    terra = fonte_nos[0]
    rep = np.arange(n)
    rep[list(fonte_nos)] = terra
    I = np.zeros(n)
    for k, i in injecoes.items():
        I[rep[k]] -= i                    # a carga puxa corrente
    # nós sem ligação com a fonte deixam o sistema singular: acha os componentes ligados primeiro
    vizinhos = {k: set() for k in range(n)}
    for a, b, *_ in elementos:
        vizinhos[rep[a]].add(rep[b]); vizinhos[rep[b]].add(rep[a])
    visto, pilha = {terra}, [terra]
    while pilha:
        k = pilha.pop()
        for v in vizinhos[k] - visto:
            visto.add(v); pilha.append(v)
    for k in list(injecoes):
        if rep[k] not in visto:
            nome = next(c for c, v in nos.items() if v == k)
            sem_caminho.append(f"{nome[1]}" + (f".{nome[2]}" if len(nome) > 2 and nome[0] == "pad" else ""))
            I[rep[k]] = 0
    del vizinhos
    ram = [(rep[a], rep[b], 1.0 / R) for a, b, R, *_ in elementos if rep[a] != rep[b]]
    V = np.zeros(n)
    livre = np.zeros(n, bool)
    livre[list(visto)] = True
    livre[terra] = False
    if ram and livre.any():
        V = resolver_laplaciano(n, np.array([r[0] for r in ram]), np.array([r[1] for r in ram]),
                                np.array([r[2] for r in ram]), I, livre)
    V = V[rep]
    visto = {k for k in range(n) if rep[k] in visto}
    saida = []
    for a, b, R, desc, area, interna, L, frac in elementos:
        if desc is None or a not in visto:
            continue
        i = abs(V[a] - V[b]) / R
        saida.append({"desc": desc, "i": i, "dt": dt_ipc2221(i * frac, area, interna), "area": area, "interna": interna,
                      "comprimento": L, "queda_mv": abs(V[a] - V[b]) * 1000})
    return saida, sem_caminho


def verificar_placa(arq, tabela, outras=None):
    """Confere uma placa roteada; devolve (aprovada, linhas do relatório, detalhes)."""
    board = pcbnew.LoadBoard(arq)
    camadas = board.GetCopperLayerCount()
    redes_placa = {n.GetNetname() for n in board.GetNetsByName().values()}
    linhas, ok, detalhes = [], True, []
    for rede, (fonte, cargas) in tabela.items():
        nome_rede = rede if rede in redes_placa else next((r for r in redes_placa if r.endswith("/" + rede)), None)
        if nome_rede is None:
            continue
        base = {alvo: i_alim(tabela, c, outras) for alvo, c in cargas.items()}
        # buzina e farol baixo (regime "ramo"): um caso a mais com eles ligados, só na rede da própria carga
        casos = [base] + [{**base, alvo: i_proprio(tabela, c)} for alvo, c in cargas.items()
                          if isinstance(c, dict) and c["regime"] == "ramo"]
        pior = []
        for caso in casos:
            esc = MARGEM * max(1.0, MINIMO.get(rede, 0.0) / max(1e-9, sum(caso.values()) * MARGEM))
            res, sem = resolver(board, nome_rede, fonte, {k: v * esc for k, v in caso.items()})
            if res is None:
                break
            pior.append((res, sem))
        if not pior:
            continue
        total = max(max(sum(c.values()) for c in casos) * MARGEM, MINIMO.get(rede, 0.0))
        sem = sorted(set().union(*(set(x) for _, x in pior)))
        elems = {}
        for res, _ in pior:
            for k, e in enumerate(res):
                if k not in elems or e["i"] > elems[k]["i"]:
                    elems[k] = e
        elems = list(elems.values())
        if not elems:
            ok = False
            linhas.append(f"ATENÇÃO {rede}: nenhum caminho de cobre da fonte ({fonte}) às cargas ({', '.join(sem) or '?'})")
            continue
        quente = max(elems, key=lambda e: e["dt"])
        queda = sum(e["queda_mv"] for e in elems if e["i"] > 0.5 * total) if total else 0
        n_ruins = sum(1 for e in elems if e["dt"] > DT_MAX)
        aprovada = n_ruins == 0 and not sem
        ok &= aprovada
        detalhes.append({"rede": rede, "corrente_projeto": round(total, 2), "pior": quente["desc"],
                         "corrente_pior": round(quente["i"], 2), "dt_pior": round(quente["dt"], 1),
                         "trechos_acima": n_ruins, "sem_caminho": sem, "queda_mv": round(queda)})
        linhas.append(f"{'OK ' if aprovada else 'ATENÇÃO'} {rede}: {total:.1f} A de projeto; pior trecho {quente['desc']} com "
                      f"{quente['i']:.1f} A → +{min(quente['dt'], 999):.0f} °C" + (f"; {n_ruins} trechos acima de +{DT_MAX:.0f} °C" if n_ruins else "")
                      + (f"; sem caminho por trilha até {', '.join(sem)}" if sem else ""))
    # chaves de potência: dissipação e temperatura da junção
    fps = {fp.GetReference() for fp in board.GetFootprints()}
    for ref, parte in CHAVES.items():
        if ref not in fps:
            continue
        saidas = [r for r, (f, _) in tabela.items() if f == ref]
        if not saidas:
            continue
        # um chip pode ter dois canais: a junção é uma só, então soma a dissipação dos dois (pior caso: os dois no máximo)
        ii = [max([i_rede(tabela, rs, outras)] + [i_proprio(tabela, c, outras) for c in tabela[rs][1].values()]) * MARGEM
              for rs in saidas]
        p = sum(i ** 2 for i in ii) * RDSON_QUENTE[parte]
        tj = T_AMBIENTE + p * RTH_JA[camadas]
        aprovada = tj <= TJ_MAX
        ok &= aprovada
        detalhes.append({"chave": ref, "parte": parte, "corrente": round(max(ii), 2), "potencia_w": round(p, 2), "tj": round(tj)})
        linhas.append(f"{'OK ' if aprovada else 'ATENÇÃO'} {ref} ({parte}, {' + '.join(saidas)}): "
                      f"{' + '.join(f'{i:.1f}' for i in ii)} A → {p:.2f} W, junção ~{tj:.0f} °C")
    return ok, linhas, detalhes


def verificar(A):
    """Para o gerar.py: confere um andar (gerar_pcb.Andar) com a tabela da caixa dele."""
    frente = "frente" in A.nome
    tabela, outras = (FRENTE, None) if frente else (TRASEIRA, FRENTE)
    return verificar_placa(A.pcb, tabela, outras)


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    arqs = sys.argv[1:]
    if not arqs:
        aqui = os.path.dirname(os.path.abspath(__file__))
        arqs = [os.path.join(aqui, f) for f in ("agrale-baixo.kicad_pcb", "agrale-cima.kicad_pcb", "agrale-unica.kicad_pcb")] + \
               [os.path.join(aqui, "frente", f) for f in ("frente-baixo.kicad_pcb", "frente-cima.kicad_pcb", "frente-unica.kicad_pcb")]
        arqs = [a for a in arqs if os.path.exists(a)]
    print(f"Margem {MARGEM:.2f} × carga estimada; trilha/via até +{DT_MAX:.0f} °C (IPC-2221, cobre externo {COBRE_OZ_TRASEIRA:g} oz atrás, {COBRE_OZ:g} oz na frente); "
          f"chaves até {TJ_MAX:.0f} °C com {T_AMBIENTE:.0f} °C na caixa")
    tudo = True
    for arq in arqs:
        frente = "frente" in os.path.basename(arq)
        ok, linhas, _ = verificar_placa(arq, FRENTE if frente else TRASEIRA, None if frente else FRENTE)
        tudo &= ok
        print(f"\n{os.path.basename(arq)}:")
        print("\n".join("  " + l for l in linhas) or "  (sem redes de potência)")
    return 0 if tudo else 1



# Corrente mínima de projeto: o trecho da bateria (antes das chaves) só é limitado pelo fusível principal; a placa
# aguenta o fusível inteiro (troca de cargas no futuro), não só a soma das cargas de hoje
MINIMO = {"BAT+": 25.0}
MALHA_MM = 0.5           # mm: célula da malha que representa as áreas de cobre no cálculo
REFORCO_MAX = 10.0       # mm: largura máxima do corredor de cobre de reforço em volta das trilhas
SAIDA_MIN = 1.5          # mm, saídas das chaves na traseira (testes de energia, 2026-12-09): com 0,5 mm um curto de
                         # 0,3–1 Ω, abaixo do desarme, derretia a trilha antes de a chave cortar por temperatura
LARGURA_MAX_ROTA = 1.5   # mm: 2,0 e 3,0 deixaram 14-19 ligações sem rota no andar de baixo da traseira; a corrente que
                         # não cabe na trilha vai pelas faixas largas de cobre (correntes.faixas) e pelo reforço
LARGURA_MAX_FRENTE = 1.5  # mm: a frente (2 camadas, GND roteado por trilha) não fecha com a FRENTE_12V a 2 mm (~29 sem
                          # rota); fecha com 1,5. A corrente a mais vai pela faixa de cobre J5 -> U203/U204
VIA_POTENCIA = (1.2, 0.6)  # diâmetro e furo das vias das redes de potência (mm)


def largura_para(i, dt=None, oz=None):
    """Largura (mm) de trilha externa que leva i ampères com até dt de aquecimento (IPC-2221)."""
    dt = dt or DT_MAX
    area = (i / (0.048 * dt ** 0.44)) ** (1 / 0.725)            # mil²
    return area * MIL ** 2 / (0.035 * (oz or COBRE_OZ))


def corrente_max(tabela, rede, outras=None):
    """Maior corrente de projeto (com a margem) num trecho da rede: o tronco ou o ramo da maior carga."""
    cargas = tabela[rede][1]
    base = sum(i_alim(tabela, c, outras) for c in cargas.values())
    ramos = [i_proprio(tabela, c, outras) for c in cargas.values()]
    return max(max([base] + ramos) * MARGEM, MINIMO.get(rede, 0.0))


def faixas(frente, i_min=3.0):
    """Trechos de corrente alta para faixas largas de cobre: (rede, fonte, carga, corrente de projeto). fonte/carga como
    nas tabelas ("U3", "J5.1"); só cargas que puxam pelo menos i_min (com a margem)."""
    tabela, outras = (FRENTE, None) if frente else (TRASEIRA, FRENTE)
    saida = []
    for rede, (fonte, cargas) in tabela.items():
        for alvo, c in cargas.items():
            i = max(i_proprio(tabela, c, outras) * MARGEM, MINIMO.get(rede, 0.0) if alvo in CHAVES else 0.0)   # BAT+ -> chaves: até o fusível de 25 A abrir
            if i >= i_min:
                saida.append((rede, fonte, alvo, i))
    return saida


def larguras(frente, pre=False):
    """Rede -> (largura da trilha em mm, só numa camada?, corrente) para o roteamento. Só numa camada quando uma via
    sozinha não leva a corrente (o roteador põe uma via por troca de camada).
    pre=True (placa de 4 camadas, kicad/potencia_pre.py): o tronco e o ramo da maior carga já vão traçados e travados;
    o Freerouting só liga os outros ramos, então a classe segue o segundo maior ramo. Com a classe pela corrente da rede
    toda, os 21 pads da IGN (até capacitores) pediam 1,5 mm numa face só e sempre sobrava uma ligação sem rota."""
    tabela, outras = (FRENTE, None) if frente else (TRASEIRA, FRENTE)
    via = i_ipc2221(DT_MAX, math.pi * VIA_POTENCIA[1] * METALIZACAO_MM / MIL ** 2)
    saida = {}
    pre_ = {f[0] for f in faixas(frente)} if pre else set()
    for rede in tabela:
        if rede == "GND":
            continue                          # o terra segue a classe própria (trilhas finas + plano)
        i = corrente_max(tabela, rede, outras)
        if rede in pre_:
            ramos = sorted(i_proprio(tabela, c, outras) for c in tabela[rede][1].values())
            i = (ramos[-2] if len(ramos) > 1 else ramos[-1]) * MARGEM
        w = min(LARGURA_MAX_FRENTE if frente else LARGURA_MAX_ROTA, max(0.5, math.ceil(largura_para(i, oz=oz_de(frente)) * 4) / 4))   # 0,5 mm no mínimo: robustez
        # numa face só quando uma via não leva a corrente: o roteador põe as trocas de face em lugares apertados, onde
        # não cabem vias em paralelo. Com 3 mm de largura e o J3 longe das chaves a traseira não fechava; com 1,5 mm e
        # o J3 junto de U3/U6 os caminhos ficaram curtos
        if not frente and str(tabela[rede][0]).startswith("U"):
            w = max(w, SAIDA_MIN)
        saida[rede] = (w, i > via, i)
    return saida


if __name__ == "__main__":
    raise SystemExit(main())
