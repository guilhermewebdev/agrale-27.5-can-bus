"""Gera quatro estudos mecânicos KiCad sem trilhas e lista as redes entre andares.

Executar depois de gerar.py. A área de interligação é uma reserva mecânica. Os
arquivos de estudo usam pinos genéricos para avaliar a interligação e não têm furação de fixação ou dados de fabricação.
"""
import csv
import json
import sys
from pathlib import Path

import pcbnew

import gerar_frente
import gerar_pcb


SAIDA = Path(__file__).resolve().parent / ".rota" / "andares"
LOGICA = {"ESP32", "CAN", "COMANDOS", "PAINEL", "MOSTRADOR", "ENTRADAS"}
# A referência de 3,3 V, o amplificador do NTC e o comparador permanecem
# junto ao acionamento de reserva da ventoinha, inclusive com o ESP retirado.
RESERVA_VENTOINHA = {"U20", "C60", "C61", "R1", "U9", "R124", "R125",
                     "R126", "C86", "R2", "C3", "R70"}
MARGEM = 2.0
FOLGA = 1.5
INTERLIGACAO = (32.0, 10.0)


def dividir(placa):
    blocos = [(titulo, refs) for _, coluna in placa.blocos() for linha in coluna for titulo, _, refs in linha]
    superior = {ref for titulo, refs in blocos if titulo in LOGICA for ref in refs}
    if placa.nome == "agrale":
        superior -= RESERVA_VENTOINHA
    componentes = {c["ref"]: c for c in placa.tabela if not c["ref"].startswith("#")}
    grupos = (set(componentes) - superior, superior)
    redes = []
    por_andar = [{rede for ref in grupo for rede in componentes[ref]["pinos"].values() if rede} for grupo in grupos]
    for rede in sorted(por_andar[0] & por_andar[1]):
        pontas = [", ".join(f"{ref}.{pino}" for ref in sorted(grupo)
                            for pino, nome in componentes[ref]["pinos"].items() if nome == rede) for grupo in grupos]
        redes.append((rede, *pontas))
    return grupos, redes


def vetor(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def medir(fp, angulo):
    fp.SetOrientationDegrees(angulo)
    caixa = fp.GetBoundingBox(False)
    pos = fp.GetPosition()
    return tuple(map(pcbnew.ToMM, (caixa.GetWidth(), caixa.GetHeight(),
                                  pos.x - caixa.GetLeft(), pos.y - caixa.GetTop())))


def faixa(pecas, largura, topo):
    """Encaixa peças em prateleiras e devolve posições pelo canto da caixa."""
    x, y, altura = 0.0, topo, 0.0
    posicoes = []
    for ref, angulo, w, h, dx, dy in pecas:
        if w > largura:
            return None
        if x + w > largura:
            x, y, altura = 0.0, y + altura + FOLGA, 0.0
        posicoes.append((ref, angulo, x + dx, y + dy))
        x += w + FOLGA
        altura = max(altura, h)
    return posicoes, y + altura


def distribuir(itens, largura):
    """Os conectores externos ocupam duas bordas. O ESP32 fica na borda superior."""
    bordas, outros = [[], []], []
    for ref, fp in sorted(itens.items()):
        if ref in gerar_pcb.FIOS:
            bordas[0].append((ref, 0, *medir(fp, 0)))
        else:
            outros.append((ref, 0, *medir(fp, 0)))
    bordas[0].sort(key=lambda item: -item[2])
    for item in bordas[0][:]:
        if sum(p[2] + FOLGA for p in bordas[1]) >= sum(p[2] + FOLGA for p in bordas[0]):
            break
        ref = item[0]
        bordas[0].remove(item)
        bordas[1].append((ref, 180, *medir(itens[ref], 180)))
    if any(sum(item[2] for item in borda) + FOLGA * max(0, len(borda) - 1) > largura for borda in bordas):
        return None
    topo, fundo = (faixa(borda, largura + 1e-6, 0.0) for borda in bordas)
    outros.sort(key=lambda item: (not itens[item[0]].GetValue().startswith("ESP32-S3"), -item[3], item[0]))
    corpo = faixa(outros, largura, topo[1] + (FOLGA if topo[0] else 0))
    if corpo is None:
        return None
    y = corpo[1] + FOLGA
    return topo[0] + corpo[0] + [(r, a, x, py + y) for r, a, x, py in fundo[0]], y + fundo[1]


def retangulo(board, camada, x0, y0, x1, y1):
    desenho = pcbnew.PCB_SHAPE(board)
    desenho.SetShape(pcbnew.SHAPE_T_RECT)
    desenho.SetStart(vetor(x0, y0))
    desenho.SetEnd(vetor(x1, y1))
    desenho.SetLayer(camada)
    desenho.SetWidth(pcbnew.FromMM(0.1))
    board.Add(desenho)


def gerar(placa, placa_filha=False):
    grupos, redes = dividir(placa)
    placas = [pcbnew.BOARD() for _ in grupos]
    componentes = {c["ref"]: c for c in placa.tabela if not c["ref"].startswith("#")}
    andares = []
    for b, grupo in zip(placas, grupos):
        b.SetCopperLayerCount(gerar_pcb.CAMADAS)
        andares.append({})
        nets = {}
        for ref in sorted(grupo):
            componente = componentes[ref]
            nome = gerar_pcb.footprint_de(componente)
            fp = pcbnew.FootprintLoad(gerar_pcb.LIB, nome)
            if fp is None:
                raise RuntimeError(f"Footprint ausente: {ref} {nome}. Rode gerar.py primeiro.")
            fp.SetReference(ref)
            fp.SetValue(componente["valor"])
            fp.SetFPID(pcbnew.LIB_ID("Agrale", nome))
            b.Add(fp)
            for pad in fp.Pads():
                nome_rede = componente["pinos"].get(pad.GetNumber())
                if not nome_rede:
                    continue
                if nome_rede not in nets:
                    net = pcbnew.NETINFO_ITEM(b, nome_rede)
                    b.Add(net)
                    nets[nome_rede] = net
                pad.SetNet(nets[nome_rede])
            andares[-1][ref] = fp

    # Na placa-filha, os contatos laterais ocupam faixas junto às bordas.
    # Mantém 2 mm livres de cada lado para os pads preliminares.
    lateral = 2.0 if placa_filha else 0.0
    reserva_superior = 0.0 if placa_filha else INTERLIGACAO[1] + FOLGA
    candidatos = []
    for largura in range(40, 121):
        layouts = [distribuir(andar, largura - 2 * lateral) for andar in andares]
        if all(layouts):
            altura = max(altura for _, altura in layouts) + reserva_superior + 2 * MARGEM
            largura_total = largura + 2 * MARGEM
            excesso = max(0.0, max(largura_total, altura) - 100)
            candidatos.append((excesso, largura_total * altura, largura, altura, layouts))
    _, _, largura, altura, layouts = min(candidatos)
    largura += 2 * MARGEM
    deslocamento_filha = 0.0
    if placa_filha:
        # Todas as caixas são conservadoras: incluem contorno e serigrafia do footprint.
        inferiores = andares[0]
        conectores = []
        for ref, ang, x, y in layouts[0][0]:
            if ref not in gerar_pcb.FIOS:
                continue
            _, h, _, cy = medir(inferiores[ref], ang)
            conectores.append((ref, ang, y - cy + MARGEM, y - cy + MARGEM + h))
        cima = [item for item in conectores if item[1] == 0]
        baixo = [item for item in conectores if item[1] == 180]
        folga_conector = 2.0
        inicio = max((item[3] for item in cima), default=0.0) + folga_conector
        altura_filha = layouts[1][1] + 2 * MARGEM
        fim_livre = min((item[2] for item in baixo), default=altura)
        acrescimo = max(0.0, inicio + altura_filha + folga_conector - fim_livre)
        posicoes, altura_inferior = layouts[0]
        layouts[0] = ([(r, a, x, y + acrescimo if r in {c[0] for c in baixo} else y)
                       for r, a, x, y in posicoes], altura_inferior + acrescimo)
        deslocamento_filha = inicio
        altura += acrescimo
    pasta = SAIDA / ("placa-filha" if placa_filha else "") / placa.nome
    pasta.mkdir(parents=True, exist_ok=True)
    alturas = [h + reserva_superior + 2 * MARGEM for _, h in layouts]
    (pasta / "medidas.json").write_text(json.dumps({
        "largura_mm": round(largura, 1), "altura_mm": round(altura, 1),
        "altura_potencia_mm": round(alturas[0], 1), "altura_logica_mm": round(alturas[1], 1),
        "potencia": len(grupos[0]), "logica": len(grupos[1]),
        "deslocamento_filha_mm": round(deslocamento_filha, 1),
    }), encoding="utf-8")
    for b, refs, (posicoes, _), nome, altura_andar in zip(placas, andares, layouts, ("potencia", "logica"), alturas):
        origem_y = deslocamento_filha if placa_filha and nome == "logica" else 0.0
        for ref, angulo, x, y in posicoes:
            refs[ref].SetOrientationDegrees(angulo)
            refs[ref].SetPosition(vetor(x + MARGEM + lateral, y + MARGEM + reserva_superior + origem_y))
        retangulo(b, pcbnew.Edge_Cuts, 0, origem_y, largura, origem_y + altura_andar)
        if len(redes) > 24:
            raise ValueError("A interligação preliminar de 24 vias não comporta todas as redes")
        if placa_filha:
            # Dois grupos de pads na borda, com 12 vias em cada lado.
            # Os contatos são de estudo: ainda faltam furação semicircular,
            # suporte mecânico e validação do encaixe na placa principal.
            for numero, (rede, _, _) in enumerate(redes, 1):
                lado = 0 if numero <= 12 else 1
                indice = (numero - 1) % 12
                x = 1.0 if lado == 0 else largura - 1.0
                y = MARGEM + deslocamento_filha + indice * 2.54
                fp = pcbnew.FOOTPRINT(b)
                fp.SetReference(f"J9{numero:02d}")
                fp.SetValue("CONTATO DE ESTUDO")
                fp.SetPosition(vetor(x, y))
                pad = pcbnew.PAD(fp)
                pad.SetNumber("1")
                pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
                pad.SetShape(pcbnew.PAD_SHAPE_RECT)
                pad.SetSize(vetor(2.0, 1.5))
                pad.SetPosition(vetor(x, y))
                pad.SetLayerSet(pcbnew.LSET.FrontMask())
                fp.Add(pad)
                b.Add(fp)
                pad.SetNet(b.FindNet(rede))
        else:
            con = pcbnew.FootprintLoad(gerar_pcb.LIB, "PinHeader_2x12_P2.54mm_Vertical")
            if con is None:
                raise RuntimeError("Footprint de pinos ausente. Execute gerar.py para preparar a biblioteca.")
            con.SetReference("J900")
            con.SetValue("INTERLIGACAO PRELIMINAR 2x12")
            con.SetFPID(pcbnew.LIB_ID("Agrale", "PinHeader_2x12_P2.54mm_Vertical"))
            b.Add(con)
            con.SetOrientationDegrees(90)
            caixa = con.GetBoundingBox(False)
            pos = con.GetPosition()
            x = (largura - pcbnew.ToMM(caixa.GetWidth())) / 2
            y = MARGEM
            con.SetPosition(vetor(x + pcbnew.ToMM(pos.x - caixa.GetLeft()), y + pcbnew.ToMM(pos.y - caixa.GetTop())))
            for pad in con.Pads():
                numero = int(pad.GetNumber())
                if numero <= len(redes):
                    pad.SetNet(b.FindNet(redes[numero - 1][0]))
        b.Save(str(pasta / f"{nome}.kicad_pcb"))
    with (pasta / "redes-entre-andares.tsv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(("pino J900", "rede", "terminais na potência", "terminais na lógica"))
        w.writerows((i, *rede) for i, rede in enumerate(redes, 1))
    print(f"{placa.titulo}: estudo {largura:.1f} × {altura:.1f} mm; "
          f"{len(grupos[0])}/{len(grupos[1])} componentes, {len(redes)} redes entre andares")


if __name__ == "__main__":
    for placa in (gerar_frente.placa(), gerar_pcb.TRASEIRA):
        gerar(placa, placa_filha="--placa-filha" in sys.argv)
