"""Pré-roteamento da potência: as trilhas grossas (fonte -> cada carga de corrente alta, correntes.faixas) são traçadas
aqui antes do Freerouting, por A* numa grade de GRADE mm nas faces de fora, e entram travadas no DSN. O Freerouting liga
o resto em volta delas.

Por quê (2026-12-05): roteadas pelo Freerouting, as redes de potência saíam em árvores longas (a IGN dava a volta na
placa passando pelo pino de interligação) e as faixas largas de cobre postas depois da rota eram picotadas pelas trilhas
de sinal. Rotear a potência primeiro, com caminho curto e largura certa, é a prática comum.

Obstáculos (conservadores): retângulo de cada pad de outra rede inflado pela meia largura + FOLGA, trilhas/vias já
existentes de outras redes, faixa da borda. Se a largura pedida não cabe (pinos finos, conectores), tenta larguras
menores; o que faltar de largura o reforço de cobre depois da rota completa."""
import heapq
import math

import numpy as np
import pcbnew

import correntes

GRADE = 0.25          # mm
FOLGA = 0.25          # mm entre cobre de redes diferentes (a regra da placa é 0,2)
BORDA = 1.0           # mm da borda até o cobre
LARGURA_MAX = 4.0     # mm (3,0 deixou o J3 -> U3 com 12,2 A a +21 °C; onde não cabe, as larguras de reserva)
LARGURAS_RESERVA = (5.0, 4.0, 3.0, 2.0, 1.5, 1.0)
ALARGAR_ACIMA = 3.0   # mm: só redes que pedem mais que isso têm os trechos alargados
MARGEM = 1.1          # sobre a corrente de projeto, na escolha da largura
CUSTO_VIA = 120       # em células (30 mm): só troca de face se for muito mais curto
VIA_D, VIA_FURO, VIA_PASSO = 0.8, 0.4, 1.1
I_VIA = 1.2           # A por via de 0,4 mm (estimativa conservadora, a conferência de corrente recalcula)
CAMADAS = (pcbnew.B_Cu, pcbnew.F_Cu)
CUSTO_CAMADA = (1.0, 1.15)


def pre_rotear(board, P):
    """Traça e trava as trilhas de potência; devolve a lista de textos para o relatório."""
    FM, mm = pcbnew.FromMM, pcbnew.ToMM
    frente = "frente" in P.nome
    oz = correntes.oz_de(frente)
    bb = board.GetBoardEdgesBoundingBox()
    x0, y0 = bb.GetLeft(), bb.GetTop()
    h = FM(GRADE)
    nx, ny = bb.GetWidth() // h + 1, bb.GetHeight() // h + 1
    cx = x0 + np.arange(nx) * h            # centro de cada célula (nm)
    cy = y0 + np.arange(ny) * h
    nets = {str(nome).split("/")[-1]: n for nome, n in board.GetNetsByName().items()}
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    feitos = []                             # (código da rede, trilha/via) já postos
    relatorio = []

    def celula(pt):
        return int(round((pt.y - y0) / h)), int(round((pt.x - x0) / h))

    def bloqueio(nc, r):
        """Mapa [camada, y, x] de células onde um condutor de raio r (nm) da rede nc encostaria em outra rede."""
        r = int(r)
        m = np.zeros((len(CAMADAS), ny, nx), bool)
        b = int(math.ceil((FM(BORDA) + r) / h))
        m[:, :b, :] = m[:, -b:, :] = True
        m[:, :, :b] = m[:, :, -b:] = True
        for p in pads:
            if p.GetNetCode() == nc and nc > 0:
                continue
            for k, cam in enumerate(CAMADAS):
                if not p.IsOnLayer(cam) and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                    continue
                pb = p.GetBoundingBox()
                f = r + FM(FOLGA)
                i0, i1 = max(0, (pb.GetTop() - f - y0) // h), min(ny, (pb.GetBottom() + f - y0) // h + 1)
                j0, j1 = max(0, (pb.GetLeft() - f - x0) // h), min(nx, (pb.GetRight() + f - x0) // h + 1)
                m[k, i0:i1, j0:j1] = True
        itens = [t for t in board.GetTracks() if t.GetNetCode() != nc]
        for t in itens:
            for k, cam in enumerate(CAMADAS):
                if not t.IsOnLayer(cam):
                    continue
                if t.Type() == pcbnew.PCB_VIA_T:
                    a = b_ = t.GetPosition(); meia = t.GetWidth(cam) / 2
                else:
                    a, b_ = t.GetStart(), t.GetEnd(); meia = t.GetWidth() / 2
                f = int(r + meia + FM(FOLGA))
                i0, i1 = max(0, (min(a.y, b_.y) - f - y0) // h), min(ny, (max(a.y, b_.y) + f - y0) // h + 1)
                j0, j1 = max(0, (min(a.x, b_.x) - f - x0) // h), min(nx, (max(a.x, b_.x) + f - x0) // h + 1)
                if i0 >= i1 or j0 >= j1:
                    continue
                X, Y = np.meshgrid(cx[j0:j1], cy[i0:i1])
                dx, dy = b_.x - a.x, b_.y - a.y
                L2 = dx * dx + dy * dy
                u = np.clip(((X - a.x) * dx + (Y - a.y) * dy) / L2, 0, 1) if L2 else 0
                d = np.hypot(X - (a.x + u * dx), Y - (a.y + u * dy))
                m[k, i0:i1, j0:j1] |= d < f
        return m

    def pads_de(nc, alvo):
        if "|" in alvo:                              # qualquer um destes (o A* vai ao mais perto)
            return [p for a in alvo.split("|") for p in pads_de(nc, a)]
        ref, _, pino = alvo.partition(".")
        fp = fps.get(ref)
        if fp is None:
            return []
        ps = [p for p in fp.Pads() if p.GetNetCode() == nc and (not pino or p.GetNumber() == pino)]
        if ps and not ref.startswith("J"):           # chave: o pad exposto, ou a fileira de pinos iguais
            area = lambda p: p.GetSize(pcbnew.F_Cu).x * p.GetSize(pcbnew.F_Cu).y
            amax = max(area(p) for p in ps)
            ps = [p for p in ps if area(p) == amax]
        return ps

    def celulas_pad(p, livre):
        """Células livres dentro do pad, por camada."""
        out = []
        pb = p.GetBoundingBox()
        for k, cam in enumerate(CAMADAS):
            if not p.IsOnLayer(cam):
                continue
            for i in range(max(0, (pb.GetTop() - y0) // h), min(ny, (pb.GetBottom() - y0) // h + 1)):
                for j in range(max(0, (pb.GetLeft() - x0) // h), min(nx, (pb.GetRight() - x0) // h + 1)):
                    if livre[k, i, j] and p.HitTest(pcbnew.VECTOR2I(int(cx[j]), int(cy[i]))):
                        out.append((k, i, j))
        return out

    def astar(inicio, fim, livre, via_ok):
        alvo = set(fim)
        ti = np.array([c[1] for c in fim]); tj = np.array([c[2] for c in fim])
        ci, cj = ti.mean(), tj.mean()
        raio = max(np.hypot(ti - ci, tj - cj).max(), 0)

        def heur(i, j):
            return max(0.0, math.hypot(i - ci, j - cj) - raio)
        dist = {}
        pai = {}
        fila = []
        for s in inicio:
            dist[s] = 0.0; pai[s] = None
            heapq.heappush(fila, (heur(s[1], s[2]), 0.0, s))
        passos = [(di, dj, math.hypot(di, dj)) for di in (-1, 0, 1) for dj in (-1, 0, 1) if di or dj]
        while fila:
            _, g, s = heapq.heappop(fila)
            if g > dist.get(s, 1e18):
                continue
            if s in alvo:
                caminho = []
                while s is not None:
                    caminho.append(s); s = pai[s]
                return caminho[::-1]
            k, i, j = s
            viz = []
            for di, dj, c in passos:
                i2, j2 = i + di, j + dj
                if 0 <= i2 < ny and 0 <= j2 < nx and livre[k, i2, j2]:
                    viz.append(((k, i2, j2), c * CUSTO_CAMADA[k]))
            if via_ok[i, j]:
                viz.append(((1 - k, i, j), CUSTO_VIA))
            for s2, c in viz:
                g2 = g + c
                if g2 < dist.get(s2, 1e18):
                    dist[s2] = g2; pai[s2] = s
                    heapq.heappush(fila, (g2 + heur(s2[1], s2[2]), g2, s2))
        return None

    def visivel(a, b, livre, k):
        n = int(max(abs(a[0] - b[0]), abs(a[1] - b[1])) * 2) + 1
        for t in np.linspace(0, 1, n):
            if not livre[k, int(round(a[0] + (b[0] - a[0]) * t)), int(round(a[1] + (b[1] - a[1]) * t))]:
                return False
        return True

    def ponto(i, j):
        return pcbnew.VECTOR2I(int(cx[j]), int(cy[i]))

    arvore = {}                              # rede -> células já cobertas por trilha dela
    # o primeiro ramo de cada rede sai da fonte e vira o tronco: leva a corrente da rede toda, não só a da carga dele
    total = {rede: i for rede, (_, _, i) in correntes.larguras(frente).items()}
    # P.pre_gnd: retornos de terra traçados antes da potência (2026-12-10: o GND da bateria, J3.2, ficava cercado pelas
    # saídas dos faróis, ACC e BAT+ e não se ligava ao resto do terra); (fonte, alvos "A.n|B.m", corrente)
    primeiro = [("GND", f, a, i) for f, a, i in getattr(P, "pre_gnd", ())]
    fila = primeiro + sorted(correntes.faixas(frente), key=lambda f: -f[3])
    # P.pre_extra: ligações pequenas da mesma rede (capacitor de desacoplamento do BAT+) logo depois do tronco dela,
    # antes das saídas largas, que senão as cercavam (2026-12-10: C1.1 ficou entre o FAROL_BAIXO e o GND)
    for rede, fonte, alvo, i in getattr(P, "pre_extra", ()):
        k = max([n for n, f in enumerate(fila) if f[0] == rede], default=len(fila) - 1)
        fila.insert(k + 1, (rede, fonte, alvo, i))
    for rede, fonte, alvo, i_ in fila:
        net = nets.get(rede)
        if net is None:
            continue
        nc = net.GetNetCode()
        if nc not in arvore:
            i_ = max(i_, total.get(rede, 0.0))
        # 10 % a mais de corrente na conta da largura: a largura exata saía a +20,x °C (arredondamento do traçado)
        precisa = min(correntes.largura_para(i_ * MARGEM, oz=oz), getattr(P, "pre_largura_max", LARGURA_MAX))
        if (precisa <= correntes.LARGURA_MAX_ROTA and not getattr(P, "pre_todas", False)) or not pads_de(nc, fonte):
            continue          # o Freerouting já dá essa largura (com vias onde precisar); pré-rotear só ocupa espaço
            # (P.pre_todas: pré-rota toda saída de corrente alta; com 1 oz o Freerouting deixava a da ventoinha sem rota)
        n_vias = max(1, math.ceil(i_ / I_VIA))
        lado = math.ceil(math.sqrt(n_vias))
        meio_via = ((lado - 1) * VIA_PASSO + VIA_D) / 2
        feito = False
        livres = {}                          # largura -> mapa livre (alargamento dos trechos)
        for w in [precisa] + [x for x in LARGURAS_RESERVA if x < precisa]:
            livre = ~bloqueio(nc, FM(w) / 2)
            mv = bloqueio(nc, FM(meio_via * math.sqrt(2)))
            via_ok = ~mv[0] & ~mv[1]
            ini = [c for p in pads_de(nc, fonte) for c in celulas_pad(p, livre)] + \
                [c for c in arvore.get(nc, []) if livre[c]]
            fim = [c for p in pads_de(nc, alvo) for c in celulas_pad(p, livre)]
            if not ini or not fim:
                continue
            cam_ = astar(ini, fim, livre, via_ok)
            if cam_ is None:
                continue
            # trechos por camada; dentro de cada um, só os cantos que a linha reta não consegue pular
            trechos, atual = [], [cam_[0]]
            for s in cam_[1:]:
                if s[0] != atual[-1][0]:
                    trechos.append(atual); atual = [s]
                else:
                    atual.append(s)
            trechos.append(atual)
            novos = []
            for t_ in trechos:
                k = t_[0][0]
                pts = [t_[0]]
                a = 0
                while a < len(t_) - 1:
                    b = len(t_) - 1
                    while b > a + 1 and not visivel(t_[a][1:], t_[b][1:], livre, k):
                        b -= 1
                    pts.append(t_[b]); a = b
                finos = [pts[0]]                         # pedaços de até ~2 mm: o meio de um trecho longo alarga
                for s0, s1 in zip(pts, pts[1:]):
                    n_p = max(1, math.ceil(math.hypot(s1[1] - s0[1], s1[2] - s0[2]) * GRADE / 2.0))
                    finos += [(k, round(s0[1] + (s1[1] - s0[1]) * q / n_p), round(s0[2] + (s1[2] - s0[2]) * q / n_p))
                              for q in range(1, n_p)] + [s1]
                for s0, s1 in zip(finos, finos[1:]):
                    if s0[1:] == s1[1:]:
                        continue
                    # alarga cada trecho até onde cabe: o caminho sai na largura que passa entre os pads (perto das
                    # chaves e do conector), mas longe deles a trilha pode ter a largura que a corrente pede
                    w_seg = w
                    # só a rede que pede mais que 3 mm (BAT+): alargar todas as saídas tirou o espaço do roteador e a
                    # placa de baixo deixou de fechar em 2 camadas
                    for w_c in [x for x in [precisa] + list(LARGURAS_RESERVA) if x > w and precisa > ALARGAR_ACIMA]:
                        if w_c not in livres:
                            livres[w_c] = ~bloqueio(nc, FM(w_c) / 2)
                        if visivel(s0[1:], s1[1:], livres[w_c], k):
                            w_seg = w_c
                            break
                    tr = pcbnew.PCB_TRACK(board)
                    tr.SetStart(ponto(*s0[1:])); tr.SetEnd(ponto(*s1[1:]))
                    tr.SetWidth(FM(w_seg)); tr.SetLayer(CAMADAS[k]); tr.SetNet(net); tr.SetLocked(True)
                    novos.append(tr)
            for t0, t1 in zip(trechos, trechos[1:]):     # troca de face: grupo de vias no ponto
                i, j = t1[0][1], t1[0][2]
                for a in range(lado):
                    for b in range(lado):
                        if a * lado + b >= n_vias:
                            continue
                        v = pcbnew.PCB_VIA(board)
                        v.SetPosition(pcbnew.VECTOR2I(int(cx[j] + FM((a - (lado - 1) / 2) * VIA_PASSO)),
                                                      int(cy[i] + FM((b - (lado - 1) / 2) * VIA_PASSO))))
                        v.SetWidth(FM(VIA_D)); v.SetDrill(FM(VIA_FURO)); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                        v.SetNet(net); v.SetLocked(True)
                        novos.append(v)
                if t0[-1][1:] != (i, j):               # o trecho anterior terminou na célula vizinha: liga até as vias
                    tr = pcbnew.PCB_TRACK(board)
                    tr.SetStart(ponto(*t0[-1][1:])); tr.SetEnd(ponto(i, j))
                    tr.SetWidth(FM(w)); tr.SetLayer(CAMADAS[t0[-1][0]]); tr.SetNet(net); tr.SetLocked(True)
                    novos.append(tr)
                for k in (0, 1):                       # cobre em volta das vias nas duas faces
                    tr = pcbnew.PCB_TRACK(board)
                    tr.SetStart(ponto(i, j)); tr.SetEnd(pcbnew.VECTOR2I(int(cx[j]) + FM(0.01), int(cy[i])))
                    tr.SetWidth(FM(2 * meio_via)); tr.SetLayer(CAMADAS[k]); tr.SetNet(net); tr.SetLocked(True)
                    novos.append(tr)
            L = sum(math.hypot(s1[1] - s0[1], s1[2] - s0[2]) for s0, s1 in zip(cam_, cam_[1:])) * GRADE
            reta = math.hypot(cam_[-1][1] - cam_[0][1], cam_[-1][2] - cam_[0][2]) * GRADE
            if L > 3 * reta + 15:   # volta grande: fica com o Freerouting (2× + 10 descartou a IGN U3 -> U23, 50 mm para 19)
                relatorio.append(f"{rede} {fonte}->{alvo}: caminho de {L:.0f} mm para {reta:.0f} em linha reta, fica com o Freerouting")
                feito = True
                break
            for it in novos:
                board.Add(it)
            arvore.setdefault(nc, []).extend(cam_)
            n_trocas = len(trechos) - 1
            relatorio.append(f"{rede} {fonte}->{alvo}: {w:.2f} mm, ~{L:.0f} mm" + (f", {n_trocas} troca(s) de face" if n_trocas else ""))
            feito = True
            break
        if not feito:
            relatorio.append(f"{rede} {fonte}->{alvo}: sem caminho (fica com o Freerouting)")
    return relatorio
