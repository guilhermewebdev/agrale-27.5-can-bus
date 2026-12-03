import gerar_controladora as gc, gerar_pcb as gp, rotear_pcb as rp, contextlib, io, re
doc = gc.desenhar(); gc.gravar_projeto(doc)
P = gc.placa()
for f in (1.2, 1.35, 1.5):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        nota = rp._rotear_caixa(P, 300, (600, 1200), f, (4,))
    t = out.getvalue()
    print(f, nota, re.findall(r"ocupa [\d ×]+mm", t), re.findall(r"Trilhas \(Controladora, andar de (\w+), 4 camadas\).*?sem rota: (\d+), violações: (\d+)", t), flush=True)
