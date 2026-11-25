#!/usr/bin/env python3
"""Comprueba caso-bloques.json contra prioridad.py. Salida 0 = OK."""
import json, os, subprocess, sys
aqui = os.path.dirname(os.path.abspath(__file__))
d = json.loads(subprocess.check_output([sys.executable, os.path.join(aqui, "../scripts/prioridad.py"),
                                        os.path.join(aqui, "caso-bloques.json")]))
b = {x["id"]: (x["inicio"], x["fin"]) for x in d["bloques"]}
# jornada 9-18 = 9 h; ocupado 9:00-9:30 + 11:00-13:00 (fusionado) + 16:00-17:00 = 3,5 h -> 5,5 h libres
assert d["horas_dia"] == 5.5, d["horas_dia"]
assert d["plan_del_dia"][0] == "grande", d["plan_del_dia"]            # el que deja más dinero va primero
assert b["grande"] == ("13:00", "15:00"), b                            # 2 h no caben en 9:30-11:00: primer hueco que cabe
assert b["estrategia"][0] == "09:30", b                                # nada antes de ahora (9:10) ni sobre lo ocupado
for s, e in b.values():                                                # nunca pisa lo ocupado
    assert not (s < "13:00" and e > "11:00") and not (s < "17:00" and e > "16:00") and s >= "09:30", (s, e)
    assert int(s[3:]) % 15 == 0, s                                     # cuartos de hora
assert "delegable" not in d["plan_del_dia"]                            # Q3 delegable no consume tus horas
assert "urgente-solo-yo" in d["plan_del_dia"] and "chico" in d["plan_del_dia"]  # Q3 solo tuyo llena lo que sobra
print("OK", d["plan_del_dia"], b)
