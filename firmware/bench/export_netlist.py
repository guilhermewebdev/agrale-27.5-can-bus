#!/usr/bin/env python3
"""Exports the complete electrical netlist (harness + rear box + front box) as Rust code for the bench.

Sources: dados/chicote.json (harness), kicad/gerar_kicad.py (physical rear table, with the resistor networks and
dual MOSFETs as manufactured) and kicad/gerar_frente.py (renumbered front table). KiCad is not needed: pcbnew is
replaced by an empty module just to import the tables. Usage: export_netlist.py <output.rs>
"""
import json
import os
import sys
import types

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


class _NoKicad(types.ModuleType):
    def __getattr__(self, name):
        return lambda *a, **k: 0


sys.modules.setdefault("pcbnew", _NoKicad("pcbnew"))
sys.path.insert(0, os.path.join(ROOT, "kicad"))
import gerar_kicad as rear_tables  # noqa: E402
import gerar_frente as front_tables  # noqa: E402

HARNESS = json.load(open(os.path.join(ROOT, "dados", "chicote.json"), encoding="utf-8"))
SHARED_NETS = set(HARNESS["redes"]) | {"GND"}
SKIPPED_LIBS = ("Connector", "power:PWR_FLAG", "Device:C", "Device:D_TVS", "Device:D_Zener", "Power_Protection:USBLC6")
# BTG7007A rated current of each I²t curve, selected by the R_I2T resistor (datasheet curve table)
WIRE_GUARD_RATED_A = {"9.76k": 11.0, "14.7k": 10.0, "21.5k": 9.0, "32.4k": 8.0, "46.4k": 7.5, "68k": 7.0}


def ohms(value):
    """'4.7k', '2k2', '0Ω', '23.7 1% 0.5W', '1M', '220' -> ohms."""
    s = value.split()[0].replace("Ω", "").replace(",", ".")
    for letter, mult in {"k": 1e3, "K": 1e3, "M": 1e6, "R": 1.0}.items():
        if letter in s:
            a, _, b = s.partition(letter)
            return float(f"{a or 0}.{b}" if b else a) * mult
    return float(s)


def farads(value):
    """'1µF', '470nF', '10µF 50V', '100nF' -> farads."""
    v = value.split()[0]
    for unit, mult in (("µF", 1e-6), ("uF", 1e-6), ("nF", 1e-9), ("pF", 1e-12)):
        if v.endswith(unit):
            return float(v[:-len(unit)].replace(",", ".")) * mult
    return float(v)


def box(name, table, prefix):
    """Components of one board; internal nets get the box prefix (harness nets and GND are shared)."""
    def net(n):
        if not n:
            return None
        return n if n in SHARED_NETS else f"{prefix}.{n}"

    def resistor_between(a, b):
        return next(ohms(x["valor"]) for x in table if x["lib"] == "Device:R"
                    and {net(x["pinos"]["1"]), net(x["pinos"]["2"])} == {a, b})

    out = []
    for c in table:
        if c["lib"].startswith(SKIPPED_LIBS) or c["ref"].startswith("#"):
            continue
        pins = {p: net(n) for p, n in c["pinos"].items()}
        extra = {}
        if c["lib"] == "Device:R":
            extra["ohms"] = ohms(c["valor"])
        elif c["lib"] == "Device:Thermistor_NTC":
            extra["ohms"] = 10e3
        elif c["lib"] == "Device:Polyfuse":
            extra["ohms"] = 0.5 if "0.5A" in c["valor"] else 1.2
            extra["hold_a"] = float(c["valor"].split("A")[0])
        elif c["lib"] in ("Timer:NE555D", "Timer:TLC555xD"):
            # astable times from Ra (VCC–DIS), Rb (DIS–TH) and C (TH–GND) of the table itself. A capacitor from TH to
            # the drain of a MOSFET (TLC555 of the turn signals: fast flash) only counts while that MOSFET conducts:
            # "normal" times with it, "fast" times without it, and the MOSFET gate as the selector
            def caps(a):
                return [x for x in table if x["lib"] == "Device:C" and net(x["pinos"]["1"]) == a]
            direct = sum(farads(x["valor"]) for x in caps(pins["6"]) if net(x["pinos"]["2"]) == "GND")
            switched, gate = 0.0, None
            for x in caps(pins["6"]):
                fet = next((q for q in table if q["lib"].startswith("Transistor_FET") and
                            net(q["pinos"]["3"]) == net(x["pinos"]["2"])), None)
                if fet:
                    switched += farads(x["valor"]); gate = net(fet["pinos"]["1"])
            ra, rb = resistor_between(pins["8"], pins["7"]), resistor_between(pins["7"], pins["6"])
            f = direct + switched
            extra = {"high_ms": 693 * (ra + rb) * f, "low_ms": 693 * rb * f,
                     "fast_high_ms": 693 * (ra + rb) * direct, "fast_low_ms": 693 * rb * direct}
            if gate:
                pins["speed"] = gate        # pseudo pin: gate of the MOSFET that keeps the slow capacitor in
        elif c["lib"].startswith("Agrale:BTG7007A"):
            curve = next(x["valor"] for x in table if x["lib"] == "Device:R" and net(x["pinos"]["1"]) == pins["5"])
            extra = {"rated_a": WIRE_GUARD_RATED_A[curve]}
        out.append(dict(board=name, reference=c["ref"], lib=c["lib"], value=c["valor"], pins=pins, extra=extra))
    return out


def harness():
    pin_net = {f"{c}.{p}": r for r, v in HARNESS["redes"].items() for c, p in v["pinos"]}
    out = []
    for block in HARNESS["blocos"]:
        for i, c in enumerate(block.get("componentes", [])):
            pins = {}
            for p, target in c.get("pinos", {}).items():
                if target is None:
                    pins[p] = None
                elif target.startswith("="):
                    pins[p] = target[1:]
                else:
                    pins[p] = pin_net.get(target)
            out.append(dict(board="harness", reference=f"{block['nome']}#{i}", lib=c.get("lib", "?"),
                            value=c.get("valor", ""), pins=pins, extra={}))
    return out


def rust_str(s):
    return json.dumps(s, ensure_ascii=False)


def emit(components, path):
    lines = ["// Generated by bench/export_netlist.py from dados/chicote.json and the box tables. Do not edit.",
             "pub static COMPONENTS: &[Component] = &["]
    for c in components:
        pins = ", ".join(f"({rust_str(p)}, {('Some(' + rust_str(n) + ')') if n else 'None'})" for p, n in c["pins"].items())
        extra = ", ".join(f"({rust_str(k)}, {float(v)!r})" for k, v in c["extra"].items())
        lines.append(f"    Component {{ board: {rust_str(c['board'])}, reference: {rust_str(c['reference'])}, "
                     f"lib: {rust_str(c['lib'])}, value: {rust_str(c['value'])}, pins: &[{pins}], extra: &[{extra}] }},")
    lines.append("];")
    esp = ", ".join(f"({rust_str(k)}, {rust_str(v if v in SHARED_NETS else 'rear.' + v)})"
                    for k, v in rear_tables._ESP.items())
    lines.append(f"pub static ESP32_GPIO: &[(&str, &str)] = &[{esp}];")
    lines.append(f"pub static HARNESS_NETS: &[&str] = &[{', '.join(rust_str(r) for r in HARNESS['redes'])}];")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    comps = harness() + box("rear", rear_tables.PCB, "rear") + box("front", front_tables.FRENTE, "front")
    emit(comps, sys.argv[1] if len(sys.argv) > 1 else "/dev/stdout")
