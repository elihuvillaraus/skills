#!/usr/bin/env python3
"""Reúne, solo lectura, todo lo que «mi día» necesita y lo deja compacto en JSON (stdout o --out archivo).

  python3 reunir.py [--out /tmp/mi-dia.json] [--dias-correo 21] [--sin-calendario]

Fuentes:
  - Calendario de macOS: EventKit con el helper de Minutes (`calendar-events`, expande recurrentes, <1 s) si la
    terminal tiene acceso completo; si no, AppleScript a Calendar.app (lento y NO expande recurrentes: se avisa).
  - PDG por MCP (pdg.py): hoy_resumen por negocio, tareas abiertas, tratos de esas tareas (monto base y
    probabilidad de la etapa del pipeline), correo (ACTION con último mensaje y borrador de Pluma; conteos del
    resto), bandeja abierta (lo que tus agentes esperan de ti) y minutas de PDG.
  - Minutes (CLI): reuniones recientes y acciones abiertas.
Nada se escribe: ni correo, ni tareas, ni calendario.
"""
import argparse, json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdg  # noqa: E402

JORNADA = ("09:00", "18:00")  # mismos defaults que PDG (workStartMinute 540, workEndMinute 1080)
EXCLUIR_CAL = re.compile(r"cumplea|festiv|feriad|holiday|birthday|recordatorio|formula 1", re.I)
HELPERS = [os.environ.get("MINUTES_CALENDAR_HELPER", ""),
           os.path.expanduser("~/Applications/Minutes Dev.app/Contents/MacOS/calendar-events"),
           "/Applications/Minutes.app/Contents/MacOS/calendar-events",
           os.path.expanduser("~/.local/bin/calendar-events")]


def run(cmd, timeout):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None, ""


# ---------- calendario ----------
def _eventkit(hoy0, ahora):
    helper = next((h for h in HELPERS if h and os.access(h, os.X_OK)), None)
    if not helper:
        return None, "sin helper calendar-events de Minutes"
    _, st = run([helper, "--status"], 10)
    if '"full-access"' not in st:
        return None, f"EventKit sin acceso completo ({st.strip() or 'sin respuesta'})"
    atras = int((ahora - hoy0).total_seconds() // 60) + 1
    adelante = int((hoy0 + timedelta(days=1) - ahora).total_seconds() // 60) + 1
    code, out = run([helper, str(adelante), str(atras)], 20)
    if code != 0:
        return None, "EventKit falló"
    evs = []
    for line in out.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if EXCLUIR_CAL.search(e.get("calendar") or ""):
            continue
        ini = datetime.fromisoformat(e["start"].replace("Z", "+00:00")).astimezone()
        fin = datetime.fromisoformat((e.get("end") or e["start"]).replace("Z", "+00:00")).astimezone()
        evs.append({"titulo": e.get("title", ""), "inicio": ini.strftime("%H:%M"), "fin": fin.strftime("%H:%M"),
                    "calendario": e.get("calendar"), "asistentes": len(e.get("attendees") or [])})
    return evs, None


_AS = r'''on run argv
set idx to (item 1 of argv) as integer
set d0 to current date
set hours of d0 to 0
set minutes of d0 to 0
set seconds of d0 to 0
set d1 to d0 + (24 * 60 * 60)
set out to ""
set us to (ASCII character 31)
tell application "Calendar"
  set cal to calendar idx
  set cn to name of cal
  set evts to (every event of cal whose start date ≥ d0 and start date < d1)
  repeat with evt in evts
    if not (allday event of evt) then
      set s to start date of evt
      set e to end date of evt
      set out to out & cn & us & (summary of evt) & us & ((s - d0) div 60) & us & ((e - d0) div 60) & linefeed
    end if
  end repeat
end tell
return out
end run'''


def _applescript():
    code, n = run(["osascript", "-e", 'tell application "Calendar" to count calendars'], 20)
    if code != 0:
        return None
    hhmm = lambda m: f"{min(int(m), 1439) // 60:02d}:{min(int(m), 1439) % 60:02d}"

    def uno(i):
        _, out = run(["osascript", "-e", _AS, str(i)], 45)
        return out
    with ThreadPoolExecutor(6) as ex:
        salidas = list(ex.map(uno, range(1, int(n.strip() or 0) + 1)))
    evs, vistos = [], set()
    for out in salidas:
        for line in out.splitlines():
            p = line.split("\x1f")
            if len(p) < 4 or EXCLUIR_CAL.search(p[0]):
                continue
            k = (p[1], p[2], p[3])
            if k in vistos:
                continue
            vistos.add(k)
            evs.append({"titulo": p[1], "inicio": hhmm(p[2]), "fin": hhmm(p[3]), "calendario": p[0]})
    return evs


def agenda(ahora):
    hoy0 = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    evs, motivo = _eventkit(hoy0, ahora)
    fuente, aviso = "eventkit", None
    if evs is None:
        evs = _applescript()
        fuente = "applescript" if evs is not None else "ninguna"
        aviso = (f"{motivo}. Respaldo AppleScript: no ve las repeticiones de eventos recurrentes. Para verlas, da "
                 "acceso completo al Calendario a la terminal (Ajustes › Privacidad › Calendarios).")
        if evs is None:
            evs, aviso = [], f"{motivo}; AppleScript tampoco respondió: día sin calendario (capacidad por defecto)"
    evs.sort(key=lambda e: e["inicio"])
    return {"fuente": fuente, "aviso": aviso, "jornada": {"inicio": JORNADA[0], "fin": JORNADA[1]},
            "ahora": ahora.strftime("%H:%M"), "ocupados": evs}


# ---------- PDG ----------
def negocios():
    try:
        pdg.call("hoy_resumen", {})
        return [None]
    except RuntimeError as e:
        m = re.search(r'"negocios":\s*(\[[^\]]*\])', str(e))
        return json.loads(m.group(1)) if m else [None]


def seguro(name, args):
    try:
        return pdg.call(name, args)
    except Exception as e:  # una fuente caída no tumba el día: se reporta
        return {"_error": f"{name}: {str(e)[:200]}"}


def ultimo_entrante(msgs):
    entr = [m for m in msgs if m.get("direction") == "INBOUND"]
    if not entr:
        return None
    m = entr[-1]
    cuerpo = "\n".join(l for l in (m.get("body") or "").splitlines()
                       if l.strip() and not l.lstrip().startswith(">"))
    cuerpo = re.split(r"\n(De|From|El .* escribió|-----Original)[: ]", cuerpo)[0]
    return {"de": m.get("fromEmail"), "fecha": m.get("sentAt"), "texto": cuerpo[:700]}


def hilo(t):
    d = seguro("correo_leer_hilo", {"threadId": t["threadId"]})
    th = d.get("thread") or {}
    msgs = th.get("messages") or []
    rd = th.get("replyDraft") or {}
    return {**{k: t.get(k) for k in ("threadId", "subject", "category", "urgent", "important", "lastMessageAt",
                                     "reason", "source")},
            "mensajes": len(msgs),
            "ultimo_es_mio": bool(msgs) and msgs[-1].get("direction") == "OUTBOUND",
            "ultimo_entrante": ultimo_entrante(msgs),
            "puede_borrador": th.get("canDraft"),
            "tratos": [x.get("name") for x in (th.get("links") or {}).get("deals") or []],
            "pluma": {"estado": rd.get("status"), "texto": rd.get("body"), "motivo": rd.get("reason"),
                      "falta": rd.get("missing"), "en_borradores": (rd.get("imap") or {}).get("status") == "SAVED"}
            if rd else None,
            **({"_error": d["_error"]} if "_error" in d else {})}


def correo(dias):
    corte = (datetime.now(timezone.utc) - timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%S")
    accion = seguro("correo_listar", {"bucket": ["ACTION"], "limite": 60}).get("rows", [])
    recientes = [t for t in accion if (t.get("lastMessageAt") or "") >= corte or t.get("urgent")]
    viejos = [t for t in accion if t not in recientes]
    with ThreadPoolExecutor(6) as ex:
        leidos = list(ex.map(hilo, recientes))
    otros = {}
    for b in ("AWAITING", "FYI", "NOISE"):
        rows = seguro("correo_listar", {"bucket": [b], "limite": 100}).get("rows", [])
        otros[b] = {"total": len(rows),
                    "importantes": [{k: r.get(k) for k in ("threadId", "subject", "category", "reason", "lastMessageAt")}
                                    for r in rows if r.get("important") or r.get("urgent")][:10],
                    "recientes": [{k: r.get(k) for k in ("subject", "category", "fromEmail", "lastMessageAt")}
                                  for r in rows if (r.get("lastMessageAt") or "") >= corte][:15]}
    return {"accion": leidos,
            "accion_viejos": [{k: t.get(k) for k in ("threadId", "subject", "lastMessageAt")} for t in viejos],
            **otros}


def tareas_y_tratos(negs):
    mias = seguro("tareas_listar", {"mias": True, "estado": ["TODO", "IN_PROGRESS", "BLOCKED"]}).get("rows", [])
    yo = next((t["assignee"]["id"] for t in mias if t.get("assignee")), None)
    delegadas = []
    for n in negs:
        args = {"estado": ["TODO", "IN_PROGRESS", "BLOCKED"], **({"negocio": n} if n else {})}
        for t in seguro("tareas_listar", args).get("rows", []):
            a = t.get("assignee")
            if a and a.get("id") != yo:
                delegadas.append({"id": t["id"], "titulo": t["title"], "negocio": n, "a": a.get("name"),
                                  "estado": t["status"], "vence": (t.get("dueAt") or "")[:10] or None,
                                  "trato": (t.get("deal") or {}).get("name")})
    ids = {t["deal"]["id"] for t in mias if t.get("deal")}
    with ThreadPoolExecutor(6) as ex:
        regs = dict(zip(ids, ex.map(lambda i: seguro("leer_registro", {"tipo": "trato", "id": i}), ids)))
    tratos = {}
    for i, r in regs.items():
        d = r.get("registro") or {}
        sr = d.get("stageRef") or {}
        tratos[i] = {"nombre": d.get("name"), "etapa": sr.get("name") or d.get("stage"),
                     "prob": (sr["probability"] / 100) if sr.get("probability") is not None else None,
                     "monto": (d["baseAmountCents"] / 100) if d.get("baseAmountCents") else None,
                     "moneda": d.get("reportingCurrency"), "cierre": (d.get("expectedCloseDate") or "")[:10] or None,
                     "dias_sin_avance": d.get("daysWithoutProgress")}
    return mias, delegadas, tratos


def items_prioridad(mias, tratos, correo=None):
    """Items para prioridad.py. Supuestos (se dicen en el reporte): una tarea asignada a ti es tuya (solo_yo) hasta
    que decidas delegarla; sin estimación vale 1 h; la tarea de un trato con monto compite como el trato (tipo
    trato: entra en la mediana de referencia); el correo por contestar es un solo lote (5 min por borrador de Pluma, 15 min por hilo sin borrador)."""
    imp = {"URGENT": 5, "HIGH": 4, "MEDIUM": 3, "LOW": 2}
    out, vistos = [], set()
    # La tarea original antes que su «Paso vencido en X: …» para conservar su fecha.
    for t in sorted(mias, key=lambda t: t["title"].startswith("Paso vencido")):
        deal = tratos.get((t.get("deal") or {}).get("id")) or {}
        clave = (t.get("deal") or {}).get("id"), re.sub(r"^Paso vencido en [^:]+: ", "", t["title"])
        if clave in vistos:  # PDG crea «Paso vencido en X: …» sobre la misma tarea: una sola fila
            continue
        vistos.add(clave)
        it = {"id": t["id"], "titulo": t["title"], "tipo": "tarea", "solo_yo": True, "vence": (t.get("dueAt") or "")[:10] or None,
              "kr": bool(t.get("keyResult")), "impacto": imp.get(t.get("priority"), 3),
              "horas": round((t.get("estimateMins") or 60) / 60, 2), "trato": deal.get("nombre")}
        if deal.get("monto") and deal.get("prob") is not None:
            it.update({"tipo": "trato", "monto_usd": deal["monto"], "prob": deal["prob"], "cierre": deal.get("cierre")})
        if t["title"].startswith("Paso vencido") and not it["vence"]:
            it["vence"] = date.today().isoformat()  # vencido = urgente hoy, no premia el atraso
        out.append(it)
    pend = [t for t in (correo or {}).get("accion", []) if t.get("mensajes") and not t.get("ultimo_es_mio")]
    if pend:
        out.append({"id": "correo-lote", "titulo": f"Correo: contestar {len(pend)} hilos", "tipo": "correo",
                    "vence": date.today().isoformat(), "impacto": 3, "solo_yo": True,
                    # Revisar un borrador de Pluma ~5 min; escribir una respuesta desde cero ~15 min.
                    "horas": min(1.5, round(sum(0.08 if (t.get("pluma") or {}).get("estado") == "READY" else 0.25
                                                for t in pend), 2))})
    return out


def minutes_cli():
    _, lst = run(["minutes", "list", "--limit", "15"], 30)
    _, acc = run(["minutes", "actions"], 30)
    try:
        corte = (date.today() - timedelta(days=7)).isoformat()
        reus = [{"titulo": m["title"], "fecha": m["date"][:16], "ruta": m["path"]}
                for m in json.loads(lst or "[]") if m.get("date", "") >= corte]
    except ValueError:
        reus = []
    try:
        acciones = json.loads(acc or "[]")
    except ValueError:
        acciones = []
    return {"reuniones_7d": reus, "acciones_abiertas": acciones}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--dias-correo", type=int, default=21)
    ap.add_argument("--sin-calendario", action="store_true")
    a = ap.parse_args()
    ahora = datetime.now().astimezone()
    negs = negocios()
    with ThreadPoolExecutor(4) as ex:
        f_cal = ex.submit(agenda, ahora) if not a.sin_calendario else None
        f_correo = ex.submit(correo, a.dias_correo)
        f_tt = ex.submit(tareas_y_tratos, negs)
        f_min = ex.submit(minutes_cli)
        hoy = {n or "unico": seguro("hoy_resumen", {"negocio": n} if n else {}) for n in negs}
        bandeja = seguro("bandeja_listar", {"limite": 100}).get("items", [])
        # mi_dia_leer (PDG, 2026-12-04): el plan, las excepciones y el calendario de PDG (bloques que agendó y
        # rangos ocupados de CalendarLink) con el mismo servicio que la pantalla, más el estado de los trabajos de
        # los Taskys, que la clave de sesión no ve por trabajos_listar. Sólo lectura.
        mi_dia = seguro("mi_dia_leer", {"limite": 20})
        minutas = {n or "unico": seguro("minutas_listar", {"limite": 10, **({"negocio": n} if n else {})}).get("rows", [])
                   for n in negs}
        mias, delegadas, tratos = f_tt.result()
        mail = f_correo.result()
        res = {
            "generado": ahora.isoformat(timespec="minutes"), "hoy": ahora.date().isoformat(),
            "agenda": f_cal.result() if f_cal else None,
            "hoy_pdg": {n: {"due": h.get("due"), "goal": h.get("goal"), "dueMore": h.get("dueMore"),
                            "promiseMore": h.get("promiseMore"), **({"_error": h["_error"]} if "_error" in h else {})}
                        for n, h in hoy.items()},
            "mi_dia_pdg": {**({"_error": mi_dia["_error"]} if "_error" in mi_dia else {}),
                           "negocios": [{k: n.get(k) for k in ("negocio", "capacidad", "plan", "excepciones",
                                                                "excepcionesMas", "calendario")}
                                        for n in mi_dia.get("negocios") or []],
                           "trabajos": mi_dia.get("trabajos")},
            "items": items_prioridad(mias, tratos, mail),
            "tratos": tratos,
            "delegado_a_personas": delegadas,
            "correo": mail,
            "agentes_esperan_de_ti": [{"tipo": b.get("tipo"), "repo": b.get("repo"), "titulo": b.get("titulo"),
                                       "ref": b.get("ref")} for b in bandeja],
            "minutas_pdg": {n: [{k: m.get(k) for k in ("id", "title", "date", "summary")} for m in rows]
                            for n, rows in minutas.items() if rows},
            "minutes": f_min.result(),
        }
    s = json.dumps(res, ensure_ascii=False, indent=1)
    if a.out:
        fd = os.open(a.out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # correo de terceros: solo el dueño
        with os.fdopen(fd, "w") as f:
            f.write(s)
        print(a.out)
    else:
        print(s)


if __name__ == "__main__":
    main()
