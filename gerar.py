#!/usr/bin/env python3
"""Regenera tudo a partir das fontes (placa simples: uma caixa atrás, sem microcontrolador, ver PLACA-SIMPLES.md):
  1. KiCad: projeto kicad/agrale (folhas Chicote e Caixa), com verificação elétrica (ERC), conferência das ligações
     contra as fontes e testes de comportamento simulados (simulacao/testes_comportamento.py, ngspice)
  2. Placa única (agrale-baixo.kicad_pcb): footprints, disposição por blocos e trilhas (Freerouting via Docker)
  3. Lista de peças e posicionamento para a JLCPCB (fabricacao/ de cada placa)
  4. Documento de montagem do chicote (chicote-montagem/, WireViz)
  5. Orçamento local da JLCPCB (kicad/fabricacao/orcamento.md; códigos LCSC em kicad/pecas_lcsc.json, de buscar_lcsc.py)
  6. Vibração da placa: CalculiX, modos e resposta ao perfil de vibração de moto (kicad/fabricacao/vibracao.md)
"""
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(RAIZ, "kicad"), os.path.join(RAIZ, "chicote-montagem")]
import gerar_kicad  # noqa: E402
import gerar_montagem  # noqa: E402
import gerar_pcb  # noqa: E402
import gerar_fabricacao  # noqa: E402

gerar_kicad.gerar()
r = subprocess.run(["kicad-cli", "sch", "erc", "--severity-error", "--exit-code-violations", "-o", "/tmp/agrale-erc.rpt",
                    os.path.join(RAIZ, "kicad", "agrale.kicad_sch")], capture_output=True, text=True)
if r.returncode:
    raise SystemExit("ERC falhou: confira /tmp/agrale-erc.rpt")
print("ERC: sem erros")
import verificar  # noqa: E402
if not verificar.verificar():
    raise SystemExit("A netlist diverge das fontes do projeto.")
sys.path.insert(0, os.path.join(RAIZ, "simulacao"))
import testes_comportamento  # noqa: E402
if not testes_comportamento.main([]):
    raise SystemExit("Testes de comportamento falharam (simulacao/testes_comportamento.py).")
import rotear_pcb  # noqa: E402
import correntes  # noqa: E402
import serigrafia  # noqa: E402


def processar_placa(placa):
    """Disposição, trilhas, fabricação e DRC de uma placa; devolve o texto que seria impresso."""
    import contextlib
    import io
    saida = io.StringIO()
    with contextlib.redirect_stdout(saida):
        try:  # placa com trilhas (Freerouting via Docker; reaproveita a rota se a disposição não mudou)
            nota_rota = rotear_pcb.rotear(placa)
        except Exception as e:  # sem Docker: placa só com a disposição
            print(f"Trilhas ({placa.titulo}): não roteadas —", e)
            gerar_pcb.gerar(placa)
            nota_rota = None
        # aprovação pela DRC da placa final (sem erro grave, nenhum pad sem ligação, placa igual ao esquema): o placar do
        # Freerouting conta violações que a limpeza pela DRC e o fechamento das ligações curtas resolvem depois
        aprovado = nota_rota is not None
        if nota_rota not in (None, (0, 0)):
            print(f"  (Freerouting terminou com {nota_rota[0]} violações e {nota_rota[1]} sem rota; vale a DRC da placa final)")
        for andar in placa.andares():           # cada caixa tem duas placas empilhadas
            n_m, n_r = serigrafia.arrumar(andar.pcb)   # molduras fora dos furos, referências fora de pads e vias
            print(f"Serigrafia ({andar.titulo}): {n_m} molduras cortadas nos furos, {n_r} referências mudadas de lugar")
            ok, relatorio = rotear_pcb.drc(andar)
            print(f"DRC ({andar.titulo}):", relatorio)
            if nota_rota is not None:          # corrente nas trilhas, vias e chaves (kicad/correntes.py); só avisa por ora
                ok_i, linhas_i, _ = correntes.verificar(andar)
                ruins = [l for l in linhas_i if l.startswith("ATENÇÃO")]
                print(f"Corrente ({andar.titulo}): " + ("OK" if ok_i else f"{len(ruins)} itens acima do limite") +
                      "".join(f"\n  {l}" for l in ruins))
            if ok and nota_rota is not None:
                gerar_fabricacao.gerar(andar)
            aprovado = aprovado and ok
    return aprovado, saida.getvalue()


# as duas caixas são independentes: em paralelo só se FREEROUTING_PARALELO > 1 (cada roteamento pode usar ~2 GB de RAM)
placas = (gerar_pcb.TRASEIRA,)
try:
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=min(len(placas), rotear_pcb.PARALELO), mp_context=multiprocessing.get_context("fork")) as ex:
        textos = list(ex.map(processar_placa, placas))
except Exception as e:  # sem processos paralelos: uma de cada vez
    print("(placas uma de cada vez:", e, ")")
    textos = [processar_placa(p) for p in placas]
for aprovado, texto in textos:
    print(texto, end="")
gerar_montagem.gerar()
if not all(aprovado for aprovado, _ in textos):
    raise SystemExit("Roteamento ou DRC pendente. A exportação de fabricação exige uma placa aprovada.")
import orcamento  # noqa: E402
orcamento.gerar()   # preço local da JLCPCB (kicad/fabricacao/orcamento.md); o painel entra se kicad/painel já existir
import temperatura_pecas  # noqa: E402
print(temperatura_pecas.gerar())   # faixa de temperatura de cada peça contra −40 a +85 °C (kicad/fabricacao/temperatura.md)
import vibracao  # noqa: E402
vibracao.main()     # modos e resposta à vibração da moto (kicad/fabricacao/vibracao.md, CalculiX)
