"""Roteia as trilhas da placa com o Freerouting (num contêiner Java, via Docker) e grava na placa (agrale.kicad_pcb ou frente/frente.kicad_pcb).

1. define classes de circuito (largura das trilhas): sinais 0,3 mm; potência 1,0 mm; alimentação principal 1,5 mm
2. exporta a placa em Specctra DSN, roda o Freerouting sem interface e importa o resultado (SES)
O resultado fica guardado em kicad/.rota/<impressão digital do DSN>.ses: se a disposição não mudou, reaproveita.
"""
import hashlib
import json
import os
import shutil
import subprocess
import urllib.request

import pcbnew

AQUI = os.path.dirname(os.path.abspath(__file__))
ROTA = os.path.join(AQUI, ".rota")
MEMORIA_GB = int(os.environ.get("FREEROUTING_GB", "2"))       # teto de memória do Java de cada roteamento
# 2: as duas caixas e os dois andares de cada uma ao mesmo tempo (até 4 Freerouting, ~8 GB, 16 núcleos); 1 poupa a RAM
PARALELO = int(os.environ.get("FREEROUTING_PARALELO", "2"))
# rotas ao mesmo tempo (rápidas das candidatas e sementes da completa; ~1 núcleo, teto MEMORIA_GB cada)
# quantas rotas ao mesmo tempo: dinâmico (_executar_fila), pela RAM livre e pelos núcleos; FREEROUTING_PARALELO_TESTE
# fixa um teto (0 = sem teto). RESERVA_GB fica acima do alerta do vigia de RAM (8 GB); cada rota rodando ainda pode
# crescer (medido ~0,6 GB, teto MEMORIA_GB), então cada uma soma CRESCIMENTO_GB à reserva
PARALELO_TESTE = int(os.environ.get("FREEROUTING_PARALELO_TESTE", "0"))
RESERVA_GB = float(os.environ.get("FREEROUTING_RESERVA_GB", "9"))
CRESCIMENTO_GB = 0.5
_FILA = None        # durante a preparação: rotas rápidas que faltam [(chave, passes, args)]
_CHAVES = None      # chaves (e se tem plano) das rotas de cada candidata
IMAGEM = "eclipse-temurin:25-jre"
# ajustes do Freerouting medidos no andar de baixo da frente (2026-12-04): custo de via 150 tira ~14 % das vias (80 → 69)
# com trilhas ~13 % mais longas; 300 já deixa ligação sem rota. O limite do otimizador é fração (0.005 = 0,5 %) e não
# ajudou; a direção preferida por camada não mudou nada.
# automatic_neckdown: o Freerouting 2.6 afina a trilha para 0,15 mm onde a largura da classe não passa; em rede de
# potência isso é inaceitável (a trilha vira fusível), então fica desligado. Além disso a última estratégia de
# recuperação padrão ("continue-auto-neck") religa o afinamento a 0,15 mm sozinha quando sobra ligação sem rota
# (visto em 2026-12-04: COOLER com 115 mm a 0,15 mm); a lista abaixo é a padrão sem ela, e o que não passar fica sem
# rota para o laço de folga resolver
AJUSTES = ["--router.scoring.via_costs=150", "--router.optimizer.max_threads=4", "--router.automatic_neckdown=false",
           "--router.autorouter.start_necked=false",   # sem isso a rede inteira sai afinada se encosta num pad pequeno
           "--router.autorouter.fallback_strategies=direct-first,fanout-retry,short-escape,open-escape,no-fanout"]
# tentativa rápida (escolha da disposição): sem otimizador (ele só encurta trilhas e tira vias de uma rota que já
# fechou) e parando depois de 8 passadas sem melhora; a rota completa fica só para a disposição vencedora
# (docs do Freerouting 2.6: settings.md; estratégia de "rota rápida de cada candidata, fica a melhor" do
# KiCadRoutingTools/py_placer)
PASSES_TESTE = 40
AJUSTES_TESTE = ["--router.optimizer.enabled=false", "--router.autorouter.stagnation_pass_limit=8"]
# rota final: se sobrar ligação sem rota, novas tentativas com outra ordem das redes (item_order_seed) em vez de
# só mais passadas
SEMENTES = (None, 1, 2)



def classes(board, P):
    ns = board.GetDesignSettings().m_NetSettings
    board.GetDesignSettings().m_CopperEdgeClearance = pcbnew.FromMM(0.5)   # cobre a ≥ 0,5 mm da borda
    padrao = ns.GetDefaultNetclass()
    padrao.SetTrackWidth(pcbnew.FromMM(0.3)); padrao.SetClearance(pcbnew.FromMM(0.2))
    padrao.SetViaDiameter(pcbnew.FromMM(0.6)); padrao.SetViaDrill(pcbnew.FromMM(0.3))
    # redes de potência: largura pela corrente de projeto (kicad/correntes.py); as que não cabem numa via só ficam
    # numa camada (ver restringir_camadas)
    import correntes
    grupos = {}
    for rede, (larg, _, _) in correntes.larguras("frente" in P.nome, pre=board.GetCopperLayerCount() >= 4).items():
        grupos.setdefault(larg, []).append(rede)
    via_p = correntes.VIA_POTENCIA
    for nome, larg, (via, furo), redes in ([(f"Potencia_{int(w * 100)}", w, via_p, r) for w, r in sorted(grupos.items())]
                                           + [("Terra", 0.5, (0.6, 0.3), ["GND"])]):
        nc = pcbnew.NETCLASS(nome)
        nc.SetTrackWidth(pcbnew.FromMM(larg)); nc.SetClearance(pcbnew.FromMM(0.2 if nome == "Terra" else 0.3))
        nc.SetViaDiameter(pcbnew.FromMM(via)); nc.SetViaDrill(pcbnew.FromMM(furo))
        ns.SetNetclass(nome, nc)
        for r in redes:
            for n in (r, P.prefixo + r):
                ns.SetNetclassPatternAssignment(n, nome)
    ns.RecomputeEffectiveNetclasses()
    board.SynchronizeNetsAndNetClasses(True)


def freerouting():
    jar = os.path.join(ROTA, "freerouting.jar")
    if not os.path.exists(jar):
        rel = json.load(urllib.request.urlopen("https://api.github.com/repos/freerouting/freerouting/releases/latest"))
        url = next(a["browser_download_url"] for a in rel["assets"] if a["name"].endswith(".jar"))
        urllib.request.urlretrieve(url, jar)
    return jar


MAIS_CANDIDATAS = 3     # rotas completas no máximo, quando a melhor candidata não fecha


def rotear(P=None, passes=300, tentativas=(600, 1200), folgas=None):
    """Disposição dos dois andares + trilhas de cada um, em duas fases: rota rápida (PASSES_TESTE, sem otimizador) de
    cada candidata (espaçamento entre peças × as ESCOLHAS disposições de menor comprimento ponderado), parando na
    primeira que fechar; depois a rota completa (com otimizador e outras ordens das redes) só da melhor.
    Devolve (violações, ligações sem rota) somadas dos dois andares."""
    import contextlib
    import io
    import gerar_pcb
    P = P or gerar_pcb.TRASEIRA
    fixa = getattr(P, "rota_fixa", None)
    if fixa:
        # rota escolhida e conferida à mão (folga, disposição, camadas): a rota rápida dessa candidata, do cache, vai
        # direto para a placa, sem rodar o Freerouting de novo; quem aprova é o DRC (as "violações" que o Freerouting
        # conta somem na limpeza e no plano refeito)
        folga, escolha, camadas = fixa[:3]
        if "completa" in fixa[3:]:   # só a rota completa dessa candidata (o esquema mudou e a rápida não fecha)
            nota = _rotear_caixa(P, passes, tentativas, folga, (camadas,), escolha)
            print(f"  rota fixa ({P.titulo}): folga {folga}, disposição {escolha + 1}, {camadas} camadas (rota completa) -> {nota}")
            return (0, nota[1])   # as "violações" do Freerouting somem na limpeza; quem aprova é o DRC
        os.environ["IMPORTAR_TESTE"] = "1"
        try:
            _rotear_caixa(P, PASSES_TESTE, (), folga, (camadas,), escolha, teste=True)
        finally:
            os.environ.pop("IMPORTAR_TESTE", None)
        print(f"  rota fixa ({P.titulo}): folga {folga}, disposição {escolha + 1}, {camadas} camadas (rota rápida do cache)")
        return (0, 0)
    folgas = folgas or getattr(P, "folgas", None) or gerar_pcb.FOLGAS or (1.2, 1.5, 1.8, 2.2, 1.35, 1.65, 2.0)
    # primeiro só 2 camadas em todos os espaçamentos; se nenhum fechar, as placas que precisarem vão para 4
    fases = ((gerar_pcb.CAMADAS_FORCADAS,),) if gerar_pcb.CAMADAS_FORCADAS else ((2,), gerar_pcb.CAMADAS_TENTATIVAS)
    fases = getattr(P, "fases_camadas", None) or fases
    # 1) rota rápida de cada candidata (espaçamento × disposição); 2) rota completa só da melhor
    global _FILA, _CHAVES
    for camadas in fases:
        # preparação: disposição e DSN de cada candidata; as rotas rápidas que faltam rodam juntas (PARALELO_TESTE)
        _FILA, chaves_de = [], {}
        for folga in folgas:
            for escolha in range(gerar_pcb.ESCOLHAS):
                _CHAVES = []
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        _rotear_caixa(P, PASSES_TESTE, (), folga, camadas, escolha, teste=True)
                except gerar_pcb.SemDisposicao:
                    break
                chaves_de[(folga, escolha)] = _CHAVES
        fila, _FILA, _CHAVES = _FILA, None, None
        if fila:
            print(f"  rota rápida ({P.titulo}, {camadas} camadas): {len(fila)} candidatas, em paralelo pela RAM livre", flush=True)
            _executar_fila(fila)
        notas = []
        for (folga, escolha), chs in chaves_de.items():
            nota = tuple(map(sum, zip(*[_nota_log(ch, plano) for ch, plano in chs]))) if chs else (0, 0)
            notas.append((nota, len(notas), folga, escolha))
            print(f"  tentativa ({P.titulo}): folga {folga}, disposição {escolha + 1}, {camadas} camadas -> "
                  f"violações {nota[0]}, sem rota {nota[1]}", flush=True)
        if notas and min(notas)[0] == (0, 0):
            break
    # rota completa da melhor candidata; se sobrar ligação (o Freerouting tem sorte: a mesma disposição fecha numa rodada
    # e deixa uma sem rota na outra), tenta as próximas até MAIS_CANDIDATAS e fica com a melhor
    melhor = None
    for nota_t, _, folga, escolha in sorted(notas)[:MAIS_CANDIDATAS]:
        nota = _rotear_caixa(P, passes, tentativas, folga, camadas, escolha)
        if melhor is None or nota < melhor[0]:
            melhor = (nota, folga, escolha)
        if nota == (0, 0):
            return nota
        print(f"  rota completa ({P.titulo}): folga {folga}, disposição {escolha + 1} -> {nota}; tentando a próxima", flush=True)
    nota, folga, escolha = melhor
    return _rotear_caixa(P, passes, tentativas, folga, camadas, escolha)


def _nota_log(chave, plano):
    import re
    arq = os.path.join(ROTA, chave + ".log")
    log = open(arq).read() if os.path.exists(arq) else ""
    fim = re.findall(r"\((\d+) unrouted and (\d+) violations?\)", log)
    return (int(fim[-1][1]), _sem_rota(log, plano)) if fim else (0, 0)


def _ram_livre_gb():
    """RAM disponível da máquina (o /proc/meminfo do contêiner mostra a do computador)."""
    for linha in open("/proc/meminfo"):
        if linha.startswith("MemAvailable:"):
            return int(linha.split()[1]) / 1048576
    return 0.0


def _executar_fila(fila, peso=1):
    """Rotas pendentes, cada uma no seu DSN (ROTA/<chave>.dsn), quantas couberem: uma nova só começa se, depois dela, a
    RAM livre continuar acima de RESERVA_GB (mais CRESCIMENTO_GB por rota rodando) e sobrarem 2 núcleos (peso = núcleos
    de cada rota: 1 na rápida, 4 na completa com otimizador). Rota parada pelo vigia de RAM volta para a fila (2 vezes)."""
    import time
    from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
    freerouting()

    def uma(job):
        chave, np, args = job
        cmd = ["docker", "run", "--rm", "-v", f"{ROTA}:/w", "-w", "/w", IMAGEM, "java", f"-Xmx{MEMORIA_GB}g", "-jar",
               "freerouting.jar", "-de", chave + ".dsn", "-do", chave + "-saida.ses",
               "--router.autorouter.max_passes=" + str(np), "--gui.enabled=false", *AJUSTES, *args]
        r = subprocess.run(cmd, capture_output=True, text=True)
        open(os.path.join(ROTA, chave + ".log"), "w").write(r.stdout + r.stderr)
        saida = os.path.join(ROTA, chave + "-saida.ses")
        assert r.returncode == 0 and os.path.exists(saida), f"Freerouting falhou (ver {ROTA}/{chave}.log)"
        shutil.move(saida, os.path.join(ROTA, chave + ".ses"))
        os.remove(os.path.join(ROTA, chave + ".dsn"))
    nucleos = os.cpu_count() or 4
    teto = PARALELO_TESTE or nucleos
    pend, rodando, falhas, pico = list(fila), {}, {}, 0
    with ThreadPoolExecutor(max_workers=max(1, nucleos)) as ex:
        while pend or rodando:
            while pend and len(rodando) < teto and (len(rodando) + 1) * peso <= max(peso, nucleos - 2) and \
                    (not rodando or _ram_livre_gb() - MEMORIA_GB - CRESCIMENTO_GB * len(rodando) >= RESERVA_GB):
                job = pend.pop(0)
                rodando[ex.submit(uma, job)] = job
                pico = max(pico, len(rodando))
                time.sleep(2)                  # o Java pega a memória inicial antes da próxima medida
            if not rodando:                    # sem RAM nem para uma: espera liberar
                time.sleep(10)
                continue
            feitos, _ = wait(rodando, timeout=10, return_when=FIRST_COMPLETED)
            for f in feitos:
                job = rodando.pop(f)
                try:
                    f.result()
                except AssertionError:
                    falhas[job[0]] = falhas.get(job[0], 0) + 1
                    if falhas[job[0]] > 2:
                        raise
                    print(f"  rota {job[0]} interrompida (RAM?); volta para a fila", flush=True)
                    pend.append(job)
    print(f"  {len(fila)} rotas, até {pico} ao mesmo tempo", flush=True)


def _rotear_caixa(P, passes, tentativas, folga, camadas_tentativas=None, escolha=0, teste=False):
    import gerar_pcb
    from concurrent.futures import ThreadPoolExecutor
    gerar_pcb.gerar(P, folga, escolha)     # parte sempre da disposição limpa (sem trilhas), os dois andares juntos

    def andar(A):
        """Cada placa tenta primeiro 2 camadas (mais barata, mais fabricantes); se não fechar, 4."""
        origem = os.path.join(ROTA, A.nome + "-disposicao.kicad_pcb")
        shutil.copy(A.pcb, origem)
        for camadas in camadas_tentativas or gerar_pcb.CAMADAS_TENTATIVAS:
            nota = _rotear_uma(A, passes, tentativas, camadas, origem, teste)
            if nota == (0, 0):
                break
        return nota
    with ThreadPoolExecutor(PARALELO) as ex:   # um Freerouting por andar; em paralelo só se FREEROUTING_PARALELO=2
        notas = list(ex.map(andar, P.andares()))
    return tuple(map(sum, zip(*notas)))


def _rotear_uma(P, passes, tentativas, camadas=4, origem=None, teste=False):
    """Trilhas de um andar (P é um gerar_pcb.Andar) com o número de camadas pedido, sobre a disposição gravada."""
    os.makedirs(ROTA, exist_ok=True)
    import gerar_pcb
    PLACA = P.pcb
    board = pcbnew.LoadBoard(origem or PLACA)
    board.SetCopperLayerCount(camadas)
    classes(board, P)
    # o GND é roteado por trilhas (não depende do plano, que as trilhas do lado de baixo podem dividir em ilhas);
    # o plano volta depois da importação, como reforço
    gnd = next(z.GetNet() for z in board.Zones() if not z.GetIsRuleArea())
    # (com "for z in list(...): board.Remove(z)" o objeto da placa no Python se corrompia e GetDrawings() falhava)
    planos = [z for z in board.Zones() if not z.GetIsRuleArea()]     # a área da antena (regra) fica
    for z in planos:
        board.Remove(z)
    # faixa proibida para trilhas e vias junto da borda (o Freerouting não usa a folga cobre–borda do KiCad)
    faixas = []
    bb = board.GetBoardEdgesBoundingBox()
    L, T, Rr, B = bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()
    f = pcbnew.FromMM(0.8)
    for x0, y0, x1, y1 in ((L, T, Rr, T + f), (L, B - f, Rr, B), (L, T, L + f, B), (Rr - f, T, Rr, B)):
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        z.SetLayerSet(pcbnew.LSET.AllCuMask(board.GetCopperLayerCount()))
        ol = z.Outline(); ol.NewOutline()
        for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ol.Append(px, py)
        board.Add(z); faixas.append(z)
    pontes_usb(board)
    plano = camadas >= 4
    if plano or getattr(P, "pre_potencia", False):
        # potência primeiro, travada (kicad/potencia_pre.py); depois as vias de GND, que desviam dela. Só usa as faces
        # de fora: serve também à placa simples de 2 camadas (P.pre_potencia)
        import potencia_pre
        rel = potencia_pre.pre_rotear(board, P)
        if not teste:
            print(f"  potência pré-roteada ({P.titulo}): " + "; ".join(rel))
    if plano:
        vias_terra(board, gnd)
    dsn = os.path.join(ROTA, P.nome + ".dsn")
    assert pcbnew.ExportSpecctraDSN(board, dsn), "falha ao exportar DSN"
    restringir_camadas(board, P, dsn)
    plano_pot = _plano_potencia(board, P) if plano else None
    if plano:
        _in1_so_terra(dsn, sem_in2=bool(plano_pot))
    import re
    # potência primeiro em todas as passadas, sem ser arrancada pelos sinais (priority_net_classes)
    prio = sorted(set(re.findall(r"\(class (Potencia_\w+)", open(dsn).read())))
    extra = ([f"--router.autorouter.priority_net_classes={','.join(prio)}"] if prio else []) + (AJUSTES_TESTE if teste else []) \
        + (["--router.autorouter.ignore_net_classes=Terra"] if plano else [])
    melhor = None
    rodadas = [(passes, None)] if teste else [(passes, s) for s in SEMENTES]
    if not teste:                         # rota completa: as ordens das redes (sementes) rodam juntas
        jobs = []
        for np, semente in rodadas:
            args = extra + ([f"--router.autorouter.item_order_seed={semente}"] if semente is not None else [])
            chave = hashlib.sha256(open(dsn, "rb").read() + str(np).encode() + " ".join(AJUSTES + args).encode()).hexdigest()[:16]
            if not os.path.exists(os.path.join(ROTA, chave + ".ses")):
                shutil.copy(dsn, os.path.join(ROTA, chave + ".dsn"))
                jobs.append((chave, np, args))
        if jobs:
            _executar_fila(jobs, peso=4)
    for np, semente in rodadas:           # se sobrar ligação sem rota, tenta outra ordem das redes
        args = extra + ([f"--router.autorouter.item_order_seed={semente}"] if semente is not None else [])
        chave = hashlib.sha256(open(dsn, "rb").read() + str(np).encode() + " ".join(AJUSTES + args).encode()).hexdigest()[:16]   # mesma disposição e ajustes = mesma rota
        ses = os.path.join(ROTA, chave + ".ses")
        if teste and _CHAVES is not None:
            _CHAVES.append((chave, plano))
        if teste and _FILA is not None:          # preparação: só anota a rota que falta (roda depois, em paralelo)
            if not os.path.exists(ses) and all(j[0] != chave for j in _FILA):
                shutil.copy(dsn, os.path.join(ROTA, chave + ".dsn"))
                _FILA.append((chave, np, args))
            return (0, 0)
        if not os.path.exists(ses):
            freerouting()
            # memória limitada: o Freerouting sem limite pega 1/4 da RAM e vários juntos travaram o PC
            cmd = ["docker", "run", "--rm", "-v", f"{ROTA}:/w", "-w", "/w", IMAGEM,
                   "java", f"-Xmx{MEMORIA_GB}g", "-jar", "freerouting.jar",
                   "-de", P.nome + ".dsn", "-do", f"saida-{P.nome}.ses", "--router.autorouter.max_passes=" + str(np), "--gui.enabled=false", *AJUSTES, *args]
            r = subprocess.run(cmd, capture_output=True, text=True)
            open(os.path.join(ROTA, chave + ".log"), "w").write(r.stdout + r.stderr)
            saida = os.path.join(ROTA, f"saida-{P.nome}.ses")
            assert r.returncode == 0 and os.path.exists(saida), f"Freerouting falhou (ver {ROTA}/{chave}.log)"
            shutil.move(saida, ses)
        arq = os.path.join(ROTA, chave + ".log")
        log = open(arq).read() if os.path.exists(arq) else ""
        fim = re.findall(r"\((\d+) unrouted and (\d+) violations?\)", log)
        nota = (int(fim[-1][1]), _sem_rota(log, plano)) if fim else (0, 0)     # violações pesam mais que ligação sem rota
        if melhor is None or nota < melhor[0]:
            melhor = (nota, chave, ses)
        if nota == (0, 0):
            break
    if teste and not os.environ.get("IMPORTAR_TESTE"):   # IMPORTAR_TESTE=1: a rota rápida vai para a placa (remendo à mão)
        return melhor[0]
    _, chave, ses = melhor                  # fica a melhor tentativa, não a última
    assert pcbnew.ImportSpecctraSES(board, ses), "falha ao importar SES"
    # a importação do SES às vezes dá a uma via pequena (0,6 mm, padrão do Freerouting) o furo da classe de potência
    # (0,6 mm): anel zero (DRC annular_width). Volta ao furo da via pequena
    for v in board.GetTracks():
        if v.Type() == pcbnew.PCB_VIA_T and v.GetWidth(pcbnew.F_Cu) - v.GetDrillValue() < pcbnew.FromMM(0.2):
            v.SetDrill(v.GetWidth(pcbnew.F_Cu) // 2)
    remover_pontas_soltas(board)
    podadas = podar_finas_potencia(board, P)
    if podadas and not teste:
        print(f"  trilhas finas redundantes apagadas ({P.titulo}): " + "; ".join(podadas))
    curtas = fechar_curtas(board)
    if curtas and not teste:
        print(f"  ligações curtas fechadas ({P.titulo}): " + "; ".join(curtas))
    for z in faixas:
        board.Remove(z)
    reforco_cobre(board, P)
    gotas(board)
    gerar_pcb.plano_gnd(board, gnd)
    if plano and _plano_potencia(board, P):
        gerar_pcb.plano_rede(board, _plano_potencia(board, P), pcbnew.In2_Cu)
    board.Save(PLACA)
    gerar_pcb.preencher(PLACA)
    limpar_pelo_drc(PLACA)
    trilhas = [t for t in board.GetTracks()]
    vias = sum(1 for t in trilhas if t.GetClass() == "PCB_VIA")
    arq = os.path.join(ROTA, chave + ".log")
    log = open(arq).read() if os.path.exists(arq) else ""
    import re
    m = re.findall(r"\((\d+) unrouted and (\d+) violations?\)", log)
    print(f"Trilhas ({P.titulo}, {camadas} camadas" + (", GND por plano interno" if plano else "") + f"): {len(trilhas) - vias} segmentos, {vias} vias"
          + (f"; sem rota: {_sem_rota(log, plano)}, violações: {m[-1][1]}" if m else ""))
    return melhor[0]



def fechar_curtas(board, max_mm=6.0, folga_mm=0.25):
    """Pedaço de rede que o Freerouting deixou separado (pad, trilha ou via sem caminho até o resto da rede) a poucos mm
    de uma trilha ou pad dela, na mesma face: trecho reto até lá, se não encostar em cobre de outra rede (2026-12-10:
    o C1.1 ficou a 1,5 mm da trilha de BAT+ e era a única ligação sem rota). Devolve os textos para o relatório."""
    FM, mm = pcbnew.FromMM, pcbnew.ToMM
    caras = (pcbnew.F_Cu, pcbnew.B_Cu)

    def forma(obj, lay, folga=0):
        sp = pcbnew.SHAPE_POLY_SET()
        obj.TransformShapeToPolygon(sp, lay, int(folga), FM(0.005), pcbnew.ERROR_INSIDE)
        return sp

    def tocam(a, b):
        """As duas formas se tocam? (formas vazias: não)"""
        if not a.OutlineCount() or not b.OutlineCount() or not a.BBox().Intersects(b.BBox()):
            return False
        return any(a.Collide(b.Outline(k), 0) for k in range(b.OutlineCount()))
    por_rede = {}
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            if pd.GetNetCode() > 0:
                por_rede.setdefault(pd.GetNetCode(), []).append(pd)
    for t in board.GetTracks():
        if t.GetNetCode() > 0:
            por_rede.setdefault(t.GetNetCode(), []).append(t)
    feitos = []
    for nc, objs in por_rede.items():
        if len(objs) < 2:
            continue
        formas = {(i, lay): forma(o, lay) for i, o in enumerate(objs) for lay in caras if o.IsOnLayer(lay)}
        pai = list(range(len(objs)))

        def raiz(a):
            while pai[a] != a:
                pai[a] = pai[pai[a]]
                a = pai[a]
            return a
        chaves = list(formas)
        for a in range(len(chaves)):
            for b in range(a + 1, len(chaves)):
                (i, la), (j, lb) = chaves[a], chaves[b]
                if la == lb and raiz(i) != raiz(j) and tocam(formas[chaves[a]], formas[chaves[b]]):
                    pai[raiz(i)] = raiz(j)
        grupos = {}
        for i in range(len(objs)):
            grupos.setdefault(raiz(i), []).append(i)
        if len(grupos) < 2:
            continue
        if os.environ.get("DEPURAR_CURTAS"):
            print("  [curtas]", board.FindNet(nc).GetNetname(), [len(g) for g in grupos.values()])
        principal = max(grupos.values(), key=lambda g: sum(1 for i in g if isinstance(objs[i], pcbnew.PAD)) * 1000 + len(g))
        for g in grupos.values():
            if g is principal:
                continue
            melhor = None
            for i in g:
                o = objs[i]
                pontos = [o.GetPosition()] if not isinstance(o, pcbnew.PCB_TRACK) or o.Type() == pcbnew.PCB_VIA_T else [o.GetStart(), o.GetEnd()]
                for lay in caras:
                    if not o.IsOnLayer(lay):
                        continue
                    for j in principal:
                        q = objs[j]
                        if not q.IsOnLayer(lay):
                            continue
                        for p in pontos:
                            if isinstance(q, pcbnew.PCB_TRACK) and q.Type() != pcbnew.PCB_VIA_T:
                                a_, b_ = q.GetStart(), q.GetEnd()
                                dx, dy = b_.x - a_.x, b_.y - a_.y
                                L2 = dx * dx + dy * dy
                                u = 0 if not L2 else max(0.0, min(1.0, ((p.x - a_.x) * dx + (p.y - a_.y) * dy) / L2))
                                alvo = pcbnew.VECTOR2I(int(a_.x + u * dx), int(a_.y + u * dy))
                            else:
                                alvo = q.GetPosition()
                            d = (alvo - p).EuclideanNorm()
                            if d <= FM(max_mm) and (melhor is None or d < melhor[0]):
                                melhor = (d, p, alvo, lay)
            if melhor is None:
                continue
            d, p, alvo, lay = melhor
            for w in (1.0, 0.75, 0.5, 0.35):
                tr = pcbnew.PCB_TRACK(board)
                tr.SetStart(p); tr.SetEnd(alvo); tr.SetWidth(FM(w)); tr.SetLayer(lay); tr.SetNetCode(nc)
                faixa = forma(tr, lay, FM(folga_mm))
                bate = False
                for fp in board.GetFootprints():
                    for pd in fp.Pads():
                        if pd.GetNetCode() != nc and pd.IsOnLayer(lay) and pd.GetBoundingBox().Intersects(faixa.BBox()) \
                                and tocam(faixa, forma(pd, lay)):
                            bate = True
                            break
                    if bate:
                        break
                for t in board.GetTracks() if not bate else ():
                    if t.GetNetCode() != nc and t.IsOnLayer(lay) and t.GetBoundingBox().Intersects(faixa.BBox()) \
                            and tocam(faixa, forma(t, lay)):
                        bate = True
                        break
                if not bate:
                    board.Add(tr)
                    feitos.append(f"{board.FindNet(nc).GetNetname().split('/')[-1]} ({mm(p.x):.1f}, {mm(p.y):.1f}) "
                                  f"{mm(d):.1f} mm × {w:g} mm")
                    break
    return feitos


def gotas(board):
    """Gotas (teardrops) nas junções de trilha com pad e via: a junção é onde a vibração e a dilatação concentram o
    esforço e onde uma trilha fina trinca ou descola primeiro; a gota distribui o esforço e ainda tolera desvio de
    furação. Cobre da própria rede (polígono), só onde não chega perto de outra rede."""
    import math
    folga = pcbnew.FromMM(0.25)
    itens = [t for t in board.GetTracks()] + [p for fp in board.GetFootprints() for p in fp.Pads()]
    caixa = lambda o: o.GetBoundingBox()
    alvos = [o for o in itens if o.Type() in (pcbnew.PCB_VIA_T, pcbnew.PCB_PAD_T)]
    feitas = 0
    for t in [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]:
        w = t.GetWidth()
        cam = t.GetLayer()
        for e_, s_ in ((t.GetStart(), t.GetEnd()), (t.GetEnd(), t.GetStart())):
            L = math.hypot(s_.x - e_.x, s_.y - e_.y)
            if L < pcbnew.FromMM(0.3):
                continue
            ux, uy = (s_.x - e_.x) / L, (s_.y - e_.y) / L
            nx, ny = -uy, ux
            for a in alvos:
                if a.GetNetCode() != t.GetNetCode() or not a.IsOnLayer(cam) or not a.HitTest(e_):
                    continue
                if a.Type() == pcbnew.PCB_VIA_T:
                    r = a.GetWidth(cam) / 2
                else:
                    tam = a.GetSize(cam) if hasattr(a, "GetSize") else a.GetSize()
                    r = min(tam.x, tam.y) / 2
                base = min(1.6 * r, 2 * r - pcbnew.FromMM(0.05))       # largura da gota no pad
                if base <= w * 1.15:
                    break                                             # trilha já quase da largura do pad
                comp = min(r + pcbnew.FromMM(0.8), 0.6 * L)           # até onde a gota vai pela trilha
                c = a.GetPosition()
                cx, cy = (e_.x, e_.y) if math.hypot(c.x - e_.x, c.y - e_.y) > r else (c.x, c.y)
                pts = [(cx + nx * base / 2, cy + ny * base / 2), (e_.x + ux * comp + nx * w / 2, e_.y + uy * comp + ny * w / 2),
                       (e_.x + ux * comp - nx * w / 2, e_.y + uy * comp - ny * w / 2), (cx - nx * base / 2, cy - ny * base / 2)]
                g = pcbnew.PCB_SHAPE(board)
                g.SetShape(pcbnew.SHAPE_T_POLY)
                g.SetPolyPoints([pcbnew.VECTOR2I(int(x), int(y)) for x, y in pts])
                g.SetFilled(True); g.SetWidth(0); g.SetLayer(cam); g.SetNet(t.GetNet())
                bb = g.GetBoundingBox(); bb.Inflate(folga * 2)
                forma = g.GetEffectiveShape(cam)
                bate = any(o.GetNetCode() != t.GetNetCode() and o.IsOnLayer(cam) and bb.Intersects(caixa(o))
                           and forma.Collide(o.GetEffectiveShape(cam), folga) for o in itens)
                if not bate:
                    board.Add(g); itens.append(g); feitas += 1
                break
    return feitas


def reforco_cobre(board, P):
    """Redes que pedem trilha mais larga do que o roteador usa (kicad/correntes.py): área de cobre da própria rede nas
    duas faces, num corredor em volta das trilhas (largura que a corrente pede), e vias em paralelo ao longo delas
    ligando as faces. O preenchimento afasta o cobre das outras redes sozinho; o plano de GND fica por baixo."""
    import math
    import correntes
    larg = correntes.larguras("frente" in P.nome)
    faces = (pcbnew.F_Cu, pcbnew.B_Cu)
    folga = pcbnew.FromMM(0.3)
    via_d, via_f = (pcbnew.FromMM(x) for x in correntes.VIA_POTENCIA)
    borda = board.GetBoardEdgesBoundingBox()
    outros = [t for t in board.GetTracks()] + [p for fp in board.GetFootprints() for p in fp.Pads()]
    for rede, (w_rota, _, i) in larg.items():
        precisa = correntes.largura_para(i, oz=correntes.oz_de("frente" in P.nome))
        if precisa <= w_rota + 0.05:
            continue
        net = next((n for nome, n in board.GetNetsByName().items() if str(nome).split("/")[-1] == rede), None)
        if net is None:
            continue
        nc = net.GetNetCode()
        trilhas = [t for t in board.GetTracks() if t.GetNetCode() == nc and t.Type() == pcbnew.PCB_TRACE_T]
        if not trilhas:
            continue
        meia = pcbnew.FromMM(min(precisa, correntes.REFORCO_MAX) / 2)
        corredor = pcbnew.SHAPE_POLY_SET()
        for t in trilhas:
            t.TransformShapeToPolygon(corredor, t.GetLayer(), max(0, meia - t.GetWidth() // 2), pcbnew.FromMM(0.02), pcbnew.ERROR_INSIDE)
        for fp in board.GetFootprints():
            for p in fp.Pads():
                if p.GetNetCode() == nc:
                    p.TransformShapeToPolygon(corredor, pcbnew.B_Cu if p.IsOnLayer(pcbnew.B_Cu) else pcbnew.F_Cu,
                                              pcbnew.FromMM(0.3), pcbnew.FromMM(0.02), pcbnew.ERROR_INSIDE)
        # caminho curto da bateria: cobre em todo o casco convexo dos pads de BAT+ do J3 e das chaves U3/U6 (que ficam
        # lado a lado); o preenchimento contorna as outras redes sozinho e a corrente não depende do traçado do roteador
        # faixas largas (a largura que a corrente pede, até REFORCO_MAX) da fonte até cada carga de corrente alta
        # (correntes.faixas), nas duas faces: o preenchimento contorna as outras redes sozinho. Com o casco convexo dos
        # pads, J3/U3/U6 quase em linha davam uma tira de ~2,7 mm (BAT+ a +65 °C)
        fps_ = {fp.GetReference(): fp for fp in board.GetFootprints()}

        def centro(alvo):
            ref, _, pino = alvo.partition(".")
            ps = [p for p in fps_[ref].Pads() if p.GetNetCode() == nc and (not pino or p.GetNumber() == pino)] if ref in fps_ else []
            if not ps:
                return None
            if not ref.startswith("J"):      # chave: o pad maior (pad exposto) ou o centro da fileira de pinos iguais
                area = lambda p: p.GetSize(pcbnew.F_Cu).x * p.GetSize(pcbnew.F_Cu).y
                amax = max(area(p) for p in ps)
                ps = [p for p in ps if area(p) == amax]
            return pcbnew.VECTOR2I(sum(p.GetPosition().x for p in ps) // len(ps), sum(p.GetPosition().y for p in ps) // len(ps))
        for rede_f, fonte, alvo, i_f in correntes.faixas("frente" in P.nome):
            if rede_f != rede:
                continue
            a_, b_ = centro(fonte), centro(alvo)
            if a_ is None or b_ is None:
                continue
            for cam in faces:
                t_ = pcbnew.PCB_TRACK(board); t_.SetStart(a_); t_.SetEnd(b_); t_.SetLayer(cam)
                t_.SetWidth(pcbnew.FromMM(min(correntes.largura_para(i_f, oz=correntes.oz_de("frente" in P.nome)), correntes.REFORCO_MAX)))
                t_.TransformShapeToPolygon(corredor, cam, 0, pcbnew.FromMM(0.02), pcbnew.ERROR_INSIDE)
        corredor.Simplify()
        for camada in faces:
            z = pcbnew.ZONE(board)
            z.SetLayer(camada); z.SetNet(net)
            z.SetAssignedPriority(10)                 # acima do plano de GND
            z.SetMinThickness(pcbnew.FromMM(0.4)); z.SetLocalClearance(folga)   # 0,3 deixava lasca (copper_sliver) no reforço da BUZINA
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
            z.Outline().Append(corredor)              # cópia (SetOutline toma posse do objeto Python e quebra ao salvar)
            z.SetZoneName(f"reforco-{rede}")
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)   # sem ilhas soltas (DRC: cobre isolado)
            board.Add(z)
        # vias em paralelo: ao longo das trilhas (a cada 2,5 mm) e em volta de cada via do roteador (que sozinha não leva
        # a corrente), onde não encostam em cobre de outra rede, em pad SMD nem em outro furo (qualquer rede)
        candidatos = []
        for t in trilhas:
            a_, b_ = t.GetStart(), t.GetEnd()
            L = math.hypot(b_.x - a_.x, b_.y - a_.y)
            n = max(1, int(L / pcbnew.FromMM(2.5)))
            candidatos += [pcbnew.VECTOR2I(int(a_.x + (b_.x - a_.x) * k / n), int(a_.y + (b_.y - a_.y) * k / n))
                           for k in range(n + 1)]
        for v0 in [t for t in board.GetTracks() if t.GetNetCode() == nc and t.Type() == pcbnew.PCB_VIA_T]:
            c0 = v0.GetPosition()
            for r_mm in (1.5, 2.6):
                for k in range(8):
                    ang = 2 * math.pi * k / 8 + (math.pi / 8 if r_mm > 2 else 0)
                    candidatos.append(pcbnew.VECTOR2I(int(c0.x + pcbnew.FromMM(r_mm) * math.cos(ang)),
                                                      int(c0.y + pcbnew.FromMM(r_mm) * math.sin(ang))))
        furos = [(o.GetPosition(), max(o.GetDrillSize().x, o.GetDrillSize().y) if o.Type() == pcbnew.PCB_PAD_T else o.GetDrill())
                 for o in outros if (o.Type() == pcbnew.PCB_VIA_T or
                                     (o.Type() == pcbnew.PCB_PAD_T and o.GetAttribute() != pcbnew.PAD_ATTRIB_SMD))]
        for fp in board.GetFootprints():          # furos de fixação e outros sem pad elétrico
            for p_ in fp.Pads():
                if p_.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    furos.append((p_.GetPosition(), max(p_.GetDrillSize().x, p_.GetDrillSize().y)))
        dist_furo = pcbnew.FromMM(0.5)            # parede a parede (DRC: hole_to_hole 0,25 mm, com folga)
        postas = []
        for pt in candidatos:
            if any(math.hypot(pt.x - q.x, pt.y - q.y) < pcbnew.FromMM(1.3) for q in postas):
                continue
            if not (borda.GetLeft() + pcbnew.FromMM(1.5) < pt.x < borda.GetRight() - pcbnew.FromMM(1.5)
                    and borda.GetTop() + pcbnew.FromMM(1.5) < pt.y < borda.GetBottom() - pcbnew.FromMM(1.5)):
                continue
            if any(math.hypot(pt.x - q.x, pt.y - q.y) < (via_f + d) / 2 + dist_furo for q, d in furos):
                continue
            r_ = via_d // 2 + pcbnew.FromMM(0.2)     # a via inteira dentro do corredor de cobre (senão fica solta)
            if not all(corredor.Contains(pcbnew.VECTOR2I(pt.x + dx, pt.y + dy)) for dx, dy in
                       ((0, 0), (r_, 0), (-r_, 0), (0, r_), (0, -r_))):
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pt); v.SetWidth(via_d); v.SetDrill(via_f); v.SetNet(net)
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            bate = False
            for o in outros:
                if o.GetNetCode() == nc and not (o.Type() == pcbnew.PCB_PAD_T and o.GetAttribute() == pcbnew.PAD_ATTRIB_SMD):
                    continue                      # cobre da própria rede (os furos já foram conferidos acima)
                for cam in board.GetEnabledLayers().CuStack():
                    if o.IsOnLayer(cam) and v.GetEffectiveShape(cam).Collide(o.GetEffectiveShape(cam), folga + pcbnew.FromMM(0.1)):
                        bate = True
                        break
                if bate:
                    break
            if not bate:
                board.Add(v); postas.append(pt); outros.append(v); furos.append((pt, via_f))


def _sem_rota(log, plano):
    """Ligações sem rota no fim do Freerouting; com o GND por plano, as do GND (fora do roteamento) não contam."""
    import re
    fim = re.findall(r"\((\d+) unrouted and (\d+) violations?\)", log)
    n = int(fim[-1][0]) if fim else 0
    if plano:
        g = re.findall(r"Net 'GND' \((\d+) unrouted", log)
        n -= int(g[-1]) if g else 0
    return max(0, n)


def vias_terra(board, gnd):
    """Placa de 4 camadas: o GND vai pelo plano da primeira camada interna (só dele) e pela face de baixo. Cada pad SMD
    de GND ganha uma trilha curta até uma via ao lado, no primeiro lugar livre (16 direções, 0,5–2 mm do pad); os de furo
    passante já atravessam o plano. Travadas: o Freerouting não mexe e o GND fica fora do roteamento (classe Terra
    ignorada). No andar de cima (2026-12-05) isso levou a rota rápida de 6–10 ligações sem rota para nenhuma: 85 dos 395
    pads eram GND. Prática comum em placas de 4 camadas (sinal / GND / sinal / sinal)."""
    import math
    FM = pcbnew.FromMM
    nc = gnd.GetNetCode()
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    outros = [p for p in pads if p.GetNetCode() != nc] + [t for t in board.GetTracks() if t.GetNetCode() != nc]
    pts = [q for d in board.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts
           for q in [d.GetStart(), d.GetEnd()] + (list(d.GetCorners()) if d.GetShape() == pcbnew.SHAPE_T_RECT else [])]
    L, T, Rr, B = min(q.x for q in pts), min(q.y for q in pts), max(q.x for q in pts), max(q.y for q in pts)
    m = FM(1.0)
    todas = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
    novas, feitas, sem = [], 0, []

    def livre(obj, cams, folga):
        return not any(o.IsOnLayer(c) and obj.GetEffectiveShape(c).Collide(o.GetEffectiveShape(c), folga)
                       for o in outros for c in cams)
    for p in pads:
        if p.GetNetCode() != nc or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        face = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        c = p.GetPosition()
        sz = p.GetSize(face)
        meio = max(sz.x, sz.y) / 2
        ok = False
        for dist in (0.5, 0.8, 1.1, 1.5, 2.0):
            for k in range(16):
                a = 2 * math.pi * k / 16
                q = pcbnew.VECTOR2I(int(c.x + (meio + FM(dist)) * math.cos(a)), int(c.y + (meio + FM(dist)) * math.sin(a)))
                if not (L + m < q.x < Rr - m and T + m < q.y < B - m):
                    continue
                if any((q - v).EuclideanNorm() < FM(0.9) for v in novas):
                    continue
                v = pcbnew.PCB_VIA(board); v.SetPosition(q); v.SetWidth(FM(0.6)); v.SetDrill(FM(0.3)); v.SetNet(gnd)
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                t = pcbnew.PCB_TRACK(board); t.SetStart(c); t.SetEnd(q); t.SetWidth(FM(0.3)); t.SetLayer(face); t.SetNet(gnd)
                if livre(v, todas, FM(0.25)) and livre(t, (face,), FM(0.22)):
                    v.SetLocked(True); t.SetLocked(True)
                    board.Add(t); board.Add(v)
                    outros.append(t)               # a via não entra: outra via de GND pode ficar perto (mesma rede)
                    novas.append(q)
                    ok = True
                    break
            if ok:
                break
        feitas += ok
        if not ok:
            sem.append(f"{p.GetParentFootprint().GetReference()}.{p.GetNumber()}")
    if sem:
        print(f"  vias de GND sem lugar ({len(sem)}): {', '.join(sem)}")
    return feitas, sem


def _plano_potencia(board, P):
    """Rede que ganha a In2 inteira como plano (P.plano_potencia, ex.: BAT+), se esta placa tiver pads dela no conector
    da bateria; senão None."""
    rede = getattr(P, "plano_potencia", None)
    if not rede:
        return None
    net = next((n for nome, n in board.GetNetsByName().items() if str(nome).split("/")[-1] == rede), None)
    if net is None:
        return None
    tem = any(p.GetNetCode() == net.GetNetCode() for fp in board.GetFootprints() if fp.GetReference().startswith("J")
              and not fp.GetReference().startswith("J9") for p in fp.Pads())
    return net if tem else None


def _in1_so_terra(dsn, sem_in2=False):
    """Nenhuma classe roteia na In1 (fica para o plano de GND); classes já presas numa camada continuam como estão.
    Com sem_in2, a In2 também fica livre (plano da rede de potência, _plano_potencia)."""
    import re
    texto = open(dsn).read()
    camadas = "F.Cu B.Cu" if sem_in2 else "F.Cu In2.Cu B.Cu"
    texto = re.sub(r"(\(class \S+(?:\s+(?:\"[^\"]*\"|[^\s()]+))+\s*\(circuit\s*\(use_via [^)]*\))(\s*\))",
                   rf"\1 (use_layer {camadas})\2", texto)
    open(dsn, "w").write(texto)


def _casco(pts):
    """Casco convexo (cadeia monótona) de pontos pcbnew.VECTOR2I."""
    pts = sorted(set((p.x, p.y) for p in pts))
    if len(pts) < 3:
        return [pcbnew.VECTOR2I(x, y) for x, y in pts]
    cruz = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    baixo, cima = [], []
    for p in pts:
        while len(baixo) >= 2 and cruz(baixo[-2], baixo[-1], p) <= 0:
            baixo.pop()
        baixo.append(p)
    for p in reversed(pts):
        while len(cima) >= 2 and cruz(cima[-2], cima[-1], p) <= 0:
            cima.pop()
        cima.append(p)
    return [pcbnew.VECTOR2I(x, y) for x, y in baixo[:-1] + cima[:-1]]


def restringir_camadas(board, P, dsn):
    """Redes de corrente alta (mais do que uma via aguenta) ficam só na face das chaves de potência: sem troca de
    camada, sem via no caminho. Escreve (use_layer ...) na classe de cada uma no DSN do Freerouting."""
    import re
    import correntes
    unicas = {r for r, (_, so_uma, _) in correntes.larguras("frente" in P.nome, pre=board.GetCopperLayerCount() >= 4).items() if so_uma}
    # rede que o pré-roteamento já levou com troca de face (vias travadas): presa numa camada, o Freerouting apagava
    # as vias e a trilha ficava aberta (FAROL_ALTO e COOLER sem rota no andar de baixo da placa simples)
    com_via = {t.GetNetname().split("/")[-1] for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.IsLocked()}
    unicas -= com_via
    if not unicas:
        open(dsn, "w").write(_potencia_por_fora(open(dsn).read()))
        return
    faces = {}
    for fp in board.GetFootprints():
        for p in fp.Pads():
            nome = p.GetNetname().split("/")[-1]
            if nome in unicas and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                # GetLayer() devolve F.Cu até para pad de peça espelhada: pergunta camada por camada
                for cam in (pcbnew.F_Cu, pcbnew.B_Cu):
                    if p.IsOnLayer(cam):
                        faces.setdefault(nome, set()).add(board.GetLayerName(cam))
    texto = open(dsn).read()
    # cada rede restrita vai para uma classe própria com a camada (as classes do DSN agrupam redes de mesma largura)
    for rede in sorted(unicas):
        camadas = faces.get(rede)
        if not camadas or len(camadas) != 1:
            continue                           # pads SMD nas duas faces (ou nenhum): fica livre
        camada = next(iter(camadas))
        for cl in re.finditer(r"\(class (Potencia_\d+)((?:\s+(?:\"[^\"]*\"|[^\s()]+))+)\s*\(circuit\s*\(use_via ([^)]*)\)\s*\)\s*(\(rule(?:[^()]|\([^()]*\))*\))\s*\)", texto):
            redes = re.findall(r'"[^"]*"|[^\s()]+', cl.group(2))
            alvo = [n for n in redes if n.strip('"').split("/")[-1] == rede]
            if not alvo:
                continue
            resto = [n for n in redes if n not in alvo]
            novo = (f"(class {cl.group(1)} {' '.join(resto)} (circuit (use_via {cl.group(3)})) {cl.group(4)})" if resto else "") + \
                f"\n    (class {cl.group(1)}_{rede.replace('+', 'p')} {' '.join(alvo)} (circuit (use_via {cl.group(3)}) (use_layer {camada})) {cl.group(4)})"
            texto = texto[:cl.start()] + novo + texto[cl.end():]
            break
    texto = _potencia_por_fora(texto)
    open(dsn, "w").write(texto)


def _potencia_por_fora(texto):
    """Placa de 4 camadas: as redes de potência ficam nas faces de fora. O cobre interno é mais fino (0,5 oz) e o reforço
    de cobre (reforco_cobre) só cobre as faces; numa rodada sem isso o roteador levou BAT+, LUZ_FREIO e SETA_D por In1/In2
    com 0,5–1,5 mm (+165 a +999 °C em correntes.py). As vias continuam livres para trocar de face."""
    import re
    if '"In1.Cu"' not in texto and "In1.Cu" not in texto:
        return texto
    return re.sub(r"(\(class Potencia_\w+(?:\s+(?:\"[^\"]*\"|[^\s()]+))+\s*\(circuit\s*\(use_via [^)]*\))(\s*\))",
                  r"\1 (use_layer F.Cu B.Cu)\2", texto)


def pontes_usb(board):
    """USB-C de 16 vias: os pinos repetidos de D+ (A6/B6) e D− (A7/B7) ficam intercalados (B7 A6 A7 B6) e o roteador às
    vezes não acha caminho entre eles. Liga cada par antes do roteamento, com trilhas travadas: D− por baixo do corpo do
    conector (lado onde não há pads) e D+ pelo lado de fora; o roteador só leva cada rede até a ESP32."""
    import math
    for fp in board.GetFootprints():
        if "USB_C_Receptacle" not in str(fp.GetFPID().GetLibItemName()):
            continue
        pads = {p.GetNumber(): p for p in fp.Pads()}
        if not all(k in pads for k in ("A6", "A7", "B6", "B7")):
            continue
        c = fp.GetPosition()
        a, b = pads["B7"].GetPosition(), pads["B6"].GetPosition()
        ux, uy = b.x - a.x, b.y - a.y                      # direção da fileira de pads
        n = math.hypot(ux, uy)
        ux, uy = ux / n, uy / n
        vx, vy = -uy, ux                                   # perpendicular; aponta para o corpo do conector
        if (c.x - a.x) * vx + (c.y - a.y) * vy < 0:
            vx, vy = -vx, -vy
        meio = max(pcbnew.ToMM(pads["A6"].GetSize().x), pcbnew.ToMM(pads["A6"].GetSize().y)) / 2
        camada = pads["A6"].GetLayer() if pads["A6"].IsOnLayer(pcbnew.F_Cu) is False else pcbnew.F_Cu
        for p1, p2, lado in (("B7", "A7", 1), ("A6", "B6", -1)):
            q1, q2 = pads[p1].GetPosition(), pads[p2].GetPosition()
            d = pcbnew.FromMM(meio + 0.55) * lado
            pts = [q1, pcbnew.VECTOR2I(int(q1.x + vx * d), int(q1.y + vy * d)),
                   pcbnew.VECTOR2I(int(q2.x + vx * d), int(q2.y + vy * d)), q2]
            for s_, e_ in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(s_)
                t.SetEnd(e_)
                t.SetLayer(camada)
                t.SetWidth(pcbnew.FromMM(0.25))
                t.SetNet(pads[p1].GetNet())
                t.SetLocked(True)
                board.Add(t)


def podar_finas_potencia(board, P):
    """Apaga trilhas finas de redes de potência que só fazem um caminho paralelo a outro mais largo (o Freerouting às
    vezes fecha um laço com trilha de sinal): metade da corrente passava por 0,18 mm (2026-12-13, SETA_E perto do J1.3).
    Cada trecho fino sai só se nenhum pad ficar sem ligação; o resto do caminho vira ponta solta e sai na limpeza."""
    import correntes
    larg = correntes.larguras("frente" in P.nome)
    saida = []

    def sem_ligacao():
        board.BuildConnectivity()
        return board.GetConnectivity().GetUnconnectedCount(False)
    base = sem_ligacao()
    for rede, (w, _, _) in larg.items():
        if w < 0.4:
            continue
        finas = [t for t in board.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetname() == rede
                 and t.GetWidth() < pcbnew.FromMM(0.5 * w)]   # travadas também (a importação trava tudo)
        n = 0
        for t in finas:
            board.Remove(t)
            if sem_ligacao() > base:
                board.Add(t)
            else:
                n += 1
        if n:
            saida.append(f"{rede}: {n}")
    if saida:
        remover_pontas_soltas(board)
    return saida


def limpar_pelo_drc(placa):
    """Segunda passada: apaga as pontas de trilha que o próprio DRC do KiCad acusa como soltas (a limpeza acima às vezes
    acha que a ponta encosta em outra trilha) e preenche o plano de novo."""
    import re
    rpt = os.path.join(ROTA, os.path.basename(placa) + ".soltas.rpt")
    copia = placa + ".antes"

    def sem_ligacao(txt):
        m = re.search(r"Found (\d+) unconnected", txt)
        return int(m.group(1)) if m else 0
    antes = None
    for _ in range(3):
        subprocess.run(["kicad-cli", "pcb", "drc", "-o", rpt, placa], capture_output=True)
        txt = open(rpt, encoding="utf-8").read() if os.path.exists(rpt) else ""
        if antes is not None and sem_ligacao(txt) > antes:      # apagar desligou algo: volta como estava
            shutil.move(copia, placa)
            return
        antes = sem_ligacao(txt)
        shutil.copy(placa, copia)
        pontos = [(float(x), float(y)) for x, y in
                  re.findall(r"\[track_dangling\][^\n]*\n[^\n]*\n\s*@\(([-\d.]+) mm, ([-\d.]+) mm\)", txt)]
        if not pontos:
            os.remove(copia)
            return
        board = pcbnew.LoadBoard(placa)
        for t in list(board.GetTracks()):
            if t.GetClass() == "PCB_VIA":
                continue
            if any(any(abs(pcbnew.ToMM(q.x) - x) < 0.01 and abs(pcbnew.ToMM(q.y) - y) < 0.01 for q in (t.GetStart(), t.GetEnd()))
                   or t.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))) for x, y in pontos):
                if t.GetLength() < pcbnew.FromMM(2.0):     # só pedaços curtos: nunca uma ligação de verdade
                    board.Remove(t)
        board.BuildListOfNets()
        board.BuildConnectivity()
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())   # mesma placa já carregada (recarregar o arquivo no mesmo processo falha)
        board.Save(placa)
        import gerar_pcb
        gerar_pcb.ordenar_footprints(placa)
    if os.path.exists(copia):
        os.remove(copia)


def remover_pontas_soltas(board):
    """Apaga pedaços de trilha que o Freerouting às vezes deixa com uma ponta solta (sem pad, via ou outra trilha):
    não ligam nada e o DRC acusa como "track_dangling". Repete até não sobrar nenhum."""
    def chave(p):
        return (round(p.x / 10000), round(p.y / 10000))        # 10 µm (pontas quase coincidentes contam como ligadas)
    while True:
        pontos = {}
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA":
                pontos[chave(t.GetPosition())] = pontos.get(chave(t.GetPosition()), 0) + 2
            else:
                for p in (t.GetStart(), t.GetEnd()):
                    pontos[chave(p)] = pontos.get(chave(p), 0) + 1
        pads = [pd for fp in board.GetFootprints() for pd in fp.Pads()]
        soltas = []
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA":
                continue
            for p in (t.GetStart(), t.GetEnd()):
                if pontos[chave(p)] == 1 and not any(pd.HitTest(p) and pd.IsOnLayer(t.GetLayer()) for pd in pads) \
                        and not any(o is not t and o.GetLayer() == t.GetLayer() and o.HitTest(p) for o in board.GetTracks()
                                    if o.GetClass() != "PCB_VIA"):          # junção em T no meio de outra trilha
                    soltas.append(t); break
        # via inútil: as trilhas que chegam nela estão todas numa face só (ou nenhuma) e ela não está em pad nenhum
        faces = {}
        for t in board.GetTracks():
            if t.GetClass() != "PCB_VIA":
                for p in (t.GetStart(), t.GetEnd()):
                    faces.setdefault(chave(p), set()).add(t.GetLayer())
        plano = board.GetCopperLayerCount() >= 4      # via de GND desce para o plano interno: não é inútil
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA":
                if plano and t.GetNetname() == "GND":
                    continue
                if t.IsLocked():          # grupo de vias do pré-roteamento: o cobre em volta liga todas, não só a do centro
                    continue
                if len(faces.get(chave(t.GetPosition()), set())) <= 1 and not any(pd.HitTest(t.GetPosition()) for pd in pads):
                    soltas.append(t)
        if not soltas:
            return
        for t in soltas:
            board.Remove(t)

def drc(P):
    """DRC de um andar (gerar_pcb.Andar) com conferência contra o esquema. O projeto tem uma folha por caixa e duas
    placas por caixa: numa cópia temporária, as peças da outra caixa e do outro andar ficam "fora da placa" e a placa
    vira a placa do projeto."""
    import re, tempfile
    import gerar_kicad as g
    tmp = tempfile.mkdtemp()
    caixa = P.caixa
    outra = "caixa-frente.kicad_sch" if caixa.nome == g.PROJETO else "caixa-traseira.kicad_sch"
    for f in os.listdir(AQUI):
        if f.endswith((".kicad_sch", ".kicad_pro", ".kicad_sym")) or f in ("sym-lib-table", "fp-lib-table"):
            t = open(os.path.join(AQUI, f), encoding="utf-8").read()
            if f == outra:
                t = t.replace("(on_board yes)", "(on_board no)")
            elif f == caixa.folha_arq:     # peças do outro andar ficam "fora da placa"
                t = re.sub(r'\(on_board yes\)(?=(?:(?!\(on_board ).)*?\(property "Reference" "([^"]+)")',
                           lambda m: m.group(0) if m.group(1) in P.refs else "(on_board no)", t, flags=re.S)
            open(os.path.join(tmp, f), "w", encoding="utf-8").write(t)
    shutil.copy(P.pcb, os.path.join(tmp, g.PROJETO + ".kicad_pcb"))
    os.symlink(os.path.join(AQUI, "Agrale.pretty"), os.path.join(tmp, "Agrale.pretty"))
    rpt = os.path.join(tmp, "drc.rpt")
    subprocess.run(["kicad-cli", "pcb", "drc", "--schematic-parity", "-o", rpt, os.path.join(tmp, g.PROJETO + ".kicad_pcb")],
                   check=True, capture_output=True)
    txt = open(rpt, encoding="utf-8").read()
    tipos = {}
    for t in re.findall(r"^\[(\w+)\]", txt, re.M):
        tipos[t] = tipos.get(t, 0) + 1
    desc = re.search(r"Found (\d+) unconnected", txt)
    par = re.search(r"Found (\d+) Footprint errors", txt)
    cosm = {"silk_overlap", "silk_over_copper", "silk_edge_clearance", "track_dangling"}   # avisos (o KiCad os classifica assim)
    graves = {k: v for k, v in tipos.items() if k not in cosm}
    shutil.rmtree(tmp, ignore_errors=True)
    aprovado = not graves and bool(desc and desc.group(1) == "0" and par and par.group(1) == "0")
    return aprovado, (f"{'sem erros elétricos' if not graves else 'ERROS ' + str(graves)}; pads sem ligação: {desc.group(1) if desc else '?'}; "
            f"diferenças placa × esquema: {par.group(1) if par else '?'}; avisos (serigrafia, pontas soltas): {sum(v for k, v in tipos.items() if k in cosm)}")


if __name__ == "__main__":
    rotear()
