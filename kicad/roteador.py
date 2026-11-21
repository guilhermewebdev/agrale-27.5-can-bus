"""Roteador ortogonal em grade (passo 2,54 mm) para a folha do chicote.

Regras (para o KiCad não ligar redes diferentes e o desenho ficar legível):
- fios de redes diferentes nunca correm sobrepostos nem dobram/terminam no mesmo ponto;
- só podem se cruzar em linha reta (cruzamento sem ligação);
- corpos de símbolos e textos são obstáculos; cada bloco (região) só aceita as redes autorizadas;
- os pinos dos conectores são atravessados pelo "canal" do próprio pino (o fio passa pelo conector).
"""
import heapq

DIRS = {(1, 0): "h", (-1, 0): "h", (0, 1): "v", (0, -1): "v"}


class SemRota(Exception):
    pass


class Grade:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.bloq = set()
        self.regiao = {}  # célula -> id do bloco
        self.canal = {}  # célula -> (rede, eixo)
        self.uso = {}  # célula -> {"h": set(redes), "v": set(redes)}
        self.no = {}  # célula -> rede (pino, dobra, ponta, emenda)
        self.perto = set()  # células vizinhas a obstáculos (custo extra)
        self.moldura = {}  # células logo fora das molduras dos blocos (custo extra)

    def bloquear(self, x0, y0, x1, y1, regiao=None):
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                if regiao is None:
                    self.bloq.add((x, y))
                else:
                    self.regiao[(x, y)] = regiao

    def salvar(self):
        return ({c: {"h": set(u["h"]), "v": set(u["v"])} for c, u in self.uso.items()}, dict(self.no))

    def restaurar(self, est):
        self.uso = {c: {"h": set(u["h"]), "v": set(u["v"])} for c, u in est[0].items()}
        self.no = dict(est[1])

    def preparar(self):
        self.perto = {(x + dx, y + dy) for (x, y) in self.bloq for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - self.bloq
        borda = {c for c in self.regiao if any(self.regiao.get((c[0] + dx, c[1] + dy)) != self.regiao[c]
                                               for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))}
        self.moldura = {}
        for dist, custo in ((3, 1.0), (2, 2.0), (1, 3.0)):
            for (x, y) in borda:
                for dx in range(-dist, dist + 1):
                    for dy in range(-dist, dist + 1):
                        c = (x + dx, y + dy)
                        if c not in self.regiao:
                            self.moldura[c] = custo

    def estrangeiro(self, c, rede, eixo=None):
        u = self.uso.get(c)
        if not u:
            return False
        eixos = (eixo,) if eixo else ("h", "v")
        return any(r != rede for e in eixos for r in u[e])

    def marcar(self, caminho, rede):
        for a, b in zip(caminho, caminho[1:]):
            e = DIRS[(b[0] - a[0], b[1] - a[1])]
            for c in (a, b):
                self.uso.setdefault(c, {"h": set(), "v": set()})[e].add(rede)
        nos = [caminho[0], caminho[-1]]
        for a, b, c in zip(caminho, caminho[1:], caminho[2:]):
            if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
                nos.append(b)
        for c in nos:
            assert self.no.get(c, rede) == rede, ("nó de outra rede", c, rede, self.no.get(c))
            self.no[c] = rede

    def rotear(self, rede, origem, dir0, alvos, regioes_ok, custo_dobra=4.0, custo_cruz=4.0):
        """origem: célula de partida, saindo obrigatoriamente na direção dir0.
        alvos: {célula: direção de chegada exigida ou None}. Devolve a lista de células."""
        if not alvos:
            raise SemRota("sem alvos")
        xs = [c[0] for c in alvos]; ys = [c[1] for c in alvos]
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)

        def h(c):
            return max(bx0 - c[0], 0, c[0] - bx1) + max(by0 - c[1], 0, c[1] - by1)

        ini = (origem, dir0)
        dist = {ini: 0.0}
        veio = {ini: None}
        fila = [(h(origem), 0.0, 0, origem, dir0)]
        cont = 0
        while fila:
            _, d, _, c, dr = heapq.heappop(fila)
            if dist.get((c, dr)) != d:
                continue
            if c in alvos and c != origem:
                req = alvos[c]
                if req is None or req == dr:
                    cam = [c]; k = (c, dr)
                    while veio[k] is not None:
                        k = veio[k]; cam.append(k[0])
                    cam.reverse()
                    return [p for i, p in enumerate(cam) if i == 0 or p != cam[i - 1]]
            atravessa = c != origem and self.estrangeiro(c, rede)
            for nd in DIRS:
                if c == origem and nd != dir0:
                    continue
                if nd == (-dr[0], -dr[1]):
                    continue
                dobra = nd != dr
                if dobra and (atravessa or (c in self.canal and c != origem)):
                    continue
                n = (c[0] + nd[0], c[1] + nd[1])
                if not (0 <= n[0] < self.w and 0 <= n[1] < self.h):
                    continue
                eixo = DIRS[nd]
                if n in self.bloq:
                    if self.canal.get(n) != (rede, eixo):
                        continue
                if self.regiao.get(n) not in regioes_ok and n not in alvos:
                    continue
                if self.no.get(n, rede) != rede:
                    continue
                if self.estrangeiro(n, rede, eixo):
                    continue
                cruz = self.estrangeiro(n, rede)
                if cruz and n in alvos:
                    continue
                nd_ = d + 1.0 + (custo_dobra if dobra else 0) + (custo_cruz if cruz else 0) + (0.6 if n in self.perto else 0) + self.moldura.get(n, 0)
                k = (n, nd)
                if nd_ < dist.get(k, 1e18):
                    dist[k] = nd_; veio[k] = (c, dr); cont += 1
                    heapq.heappush(fila, (nd_ + h(n), nd_, cont, n, nd))
        raise SemRota(f"{rede}: sem caminho de {origem}")
