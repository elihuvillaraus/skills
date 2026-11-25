#!/usr/bin/env python3
"""Prioriza con Eisenhower + OKR + valor esperado. Entrada JSON por stdin o archivo, salida JSON.

Entrada: {"hoy": "YYYY-MM-DD", "horas_dia": 6, "config": {...opcional}, "items": [ ... ]}
Cada item: id, titulo, tipo (trato|tarea|promesa|correo), y lo que aplique:
  monto_usd, etapa (DealStage) o prob (0-1), cierre (fecha esperada del trato),
  vence (fecha límite de tarea/promesa), kr (true si ligado a un resultado clave),
  objetivo (true si solo ligado a un objetivo), impacto (1-5, si no hay dinero),
  horas, solo_yo (true si nadie más puede), responsable (si ya está delegado).

Fórmula (los supuestos son editables en config; calibrarlos con el historial real):
  valor_esperado = prob * monto_usd
  cercania       = 1 / (1 + dias / 30)
  alineacion     = 1.0 (KR) | 0.6 (objetivo) | 0.25 (ninguno)
  puntaje        = valor_esperado * cercania * alineacion
Sin dinero: valor_esperado = impacto_fraccion[impacto] * mediana del valor esperado de los tratos del lote.
Importante = ligado a KR u objetivo, o valor_esperado >= mediana de los tratos.
Urgente    = dias <= urgente_dias (tarea/promesa) o cierre <= urgente_cierre_dias.

Bloques (opcional): con "agenda": {"jornada": {"inicio": "09:00", "fin": "18:00"}, "ahora": "HH:MM",
"ocupados": [{"inicio": "HH:MM", "fin": "HH:MM", "titulo": ...}]} (lo que deja reunir.py), horas_dia sale de
los huecos reales de la jornada (si no viene horas_dia) y cada id del plan recibe un bloque con la misma regla que
PDG (`packages/calendar/src/slots.ts` findSlot): primer hueco que cabe, desde ahora, en cuartos de hora, contando
como ocupado lo ya colocado. Lo que no cabe sale en "sin_hueco".
"""
import json, sys, statistics
from datetime import date

DEF = {
    "prob_por_etapa": {  # supuestos por defecto, NO medidos: sustituir por la tasa real por etapa
        "UNQUALIFIED_TO_BUY": 0.02, "DEMO_BOOKED": 0.10, "QUALIFIED_TO_BUY": 0.25,
        "DECISION_MAKER_BOUGHT_IN": 0.50, "CONTRACT_SENT": 0.75,
    },
    "alineacion": {"kr": 1.0, "objetivo": 0.6, "ninguno": 0.25},
    "urgente_dias": 3, "urgente_cierre_dias": 7, "dias_cercania": 30,
    "cuota_q2": 0.2,
    # fracción de la mediana de tratos que vale un punto de impacto (supuesto editable; 0 = ruido)
    "impacto_fraccion": {"0": 0.0, "1": 0.02, "2": 0.05, "3": 0.15, "4": 0.4, "5": 1.0},
}

def dias(hoy, f):
    return None if not f else (date.fromisoformat(f) - hoy).days

def _min(hhmm):
    h, m = hhmm.split(":"); return int(h) * 60 + int(m)

def _hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"

def _ocupados(ag):
    """Intervalos ocupados recortados a la jornada y fusionados, en minutos desde medianoche."""
    j0, j1 = _min(ag["jornada"]["inicio"]), _min(ag["jornada"]["fin"])
    iv = sorted((max(_min(e["inicio"]), j0), min(_min(e["fin"]), j1)) for e in ag.get("ocupados", []))
    out = []
    for a, b in iv:
        if b <= a:
            continue
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return j0, j1, out

def libres_min(ag):
    """Minutos libres de la jornada COMPLETA (como capacidadDe de PDG: a las 17:00 el plan sigue siendo del día)."""
    j0, j1, oc = _ocupados(ag)
    return max(0, (j1 - j0) - sum(b - a for a, b in oc))

def find_slot(busy, j0, j1, desde, minutos):
    cur = -(-max(desde, j0) // 15) * 15
    for a, b in sorted(busy):
        if b <= cur:
            continue
        if a - cur >= minutos:
            break
        cur = max(cur, -(-b // 15) * 15)
    return (cur, cur + minutos) if cur + minutos <= j1 else None

def bloques(ag, plan, por_id):
    j0, j1, busy = _ocupados(ag)
    desde = _min(ag.get("ahora", ag["jornada"]["inicio"]))
    hechos, sin = [], []
    for i in plan:
        mins = max(15, int(round(por_id[i]["horas"] * 60 / 15)) * 15)
        s = find_slot(busy, j0, j1, desde, mins)
        if not s:
            sin.append(i); continue
        busy.append(list(s))
        hechos.append({"id": i, "titulo": por_id[i]["titulo"], "cuadrante": por_id[i]["cuadrante"],
                       "inicio": _hhmm(s[0]), "fin": _hhmm(s[1])})
    return sorted(hechos, key=lambda b: b["inicio"]), sin

def main():
    d = json.load(open(sys.argv[1]) if len(sys.argv) > 1 else sys.stdin)
    cfg = {**DEF, **d.get("config", {})}
    ag = d.get("agenda")
    hoy = date.fromisoformat(d["hoy"])
    cap = float(d["horas_dia"]) if "horas_dia" in d else (libres_min(ag) / 60 if ag else 6.0)
    items = d["items"]; out = []
    for it in items:
        it.setdefault("monto_usd", it.get("monto"))  # monto en moneda base; el nombre viejo se conserva
        p = it.get("prob")
        if p is None and it.get("etapa"):
            p = cfg["prob_por_etapa"].get(it["etapa"])
        it["_ve"] = (p * it["monto_usd"]) if (p is not None and it.get("monto_usd")) else None
    tratos = [i["_ve"] for i in items if i["_ve"] and i.get("tipo") == "trato"]
    ref = statistics.median(tratos) if tratos else 0.0
    for it in items:
        ve = it["_ve"]; fuente = "prob*monto"
        if ve is None:
            ve = cfg["impacto_fraccion"][str(int(it.get("impacto", 1)))] * ref; fuente = "fracción(impacto) * mediana de tratos"
        dc = dias(hoy, it.get("cierre")); dv = dias(hoy, it.get("vence"))
        dd = min(x for x in (dc, dv) if x is not None) if (dc is not None or dv is not None) else 90
        dd = max(dd, 0)
        cerc = 1 / (1 + dd / cfg["dias_cercania"])
        al = cfg["alineacion"]["kr" if it.get("kr") else "objetivo" if it.get("objetivo") else "ninguno"]
        pun = ve * cerc * al
        imp = bool(it.get("kr")) or bool(it.get("objetivo")) or (ve >= ref > 0)
        urg = (dv is not None and dv <= cfg["urgente_dias"]) or (dc is not None and dc <= cfg["urgente_cierre_dias"])
        q = {(True, True): "Q1", (True, False): "Q2", (False, True): "Q3", (False, False): "Q4"}[(imp, urg)]
        puede_delegar = not it.get("solo_yo") and q in ("Q1", "Q3")
        acc = {"Q1": "Delegar con fecha de hoy y seguimiento" if puede_delegar else "Hacer ahora",
               "Q2": "Agendar bloque protegido", "Q3": "Delegar" if puede_delegar else "Hacer en lote corto",
               "Q4": "Archivar (reversible)"}[q]
        if it.get("responsable"):
            acc = f"Ya delegado a {it['responsable']}: solo seguimiento"
        out.append({"id": it["id"], "titulo": it.get("titulo", ""), "cuadrante": q, "puntaje": round(pun, 2),
                    "accion": acc, "horas": it.get("horas", 1),
                    "porque": {"valor_esperado": round(ve, 2), "fuente_valor": fuente, "dias": dd,
                               "cercania": round(cerc, 3), "alineacion": al, "importante": imp, "urgente": urg}})
    out.sort(key=lambda x: (-x["puntaje"]))
    plan, usado, q2 = [], 0.0, 0.0
    cuota = cap * cfg["cuota_q2"]
    prop = [i for i in out if i["cuadrante"] in ("Q1", "Q2") and not i["accion"].startswith("Ya delegado")
            and not i["accion"].startswith("Delegar")]
    for i in [x for x in prop if x["cuadrante"] == "Q1"] + [x for x in prop if x["cuadrante"] == "Q2"]:
        reservado = max(0.0, cuota - q2) if i["cuadrante"] == "Q1" else 0.0
        if usado + i["horas"] <= cap - reservado:
            plan.append(i["id"]); usado += i["horas"]; q2 += i["horas"] if i["cuadrante"] == "Q2" else 0
    # Las horas que sobran tras Q1 y Q2 van a lo urgente que solo tú puedes hacer (Q3 «lote corto»), por puntaje.
    # PDG (`planificar`) no lo hace todavía: es la única diferencia deliberada con su plan del día.
    for i in [x for x in out if x["accion"] == "Hacer en lote corto"]:
        if usado + i["horas"] <= cap:
            plan.append(i["id"]); usado += i["horas"]
    res = {"items": out, "plan_del_dia": plan, "horas_planeadas": usado, "horas_dia": round(cap, 2),
           "valor_ref_mediana_tratos": round(ref, 2)}
    if ag:
        res["bloques"], res["sin_hueco"] = bloques(ag, plan, {i["id"]: i for i in out})
    json.dump(res, sys.stdout, ensure_ascii=False, indent=2)
    print()

if __name__ == "__main__":
    main()
