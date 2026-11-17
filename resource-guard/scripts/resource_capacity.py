"""Conservative, cooperative admission using standard-library host readings."""
import math
import shutil
import time

VERSION = 1
MAX_AGE_SECONDS = 24
MIN_INTERVAL_SECONDS = 1
MAX_INTERVAL_SECONDS = 24
GIB = 1024 ** 3
POLICY = {
    "cpu_defer_percent": 85,
    "load_1m_per_core": 1,
    "pressure_defer_levels": ["warning", "critical"],
    "free_disk_defer_bytes": 10 * GIB,
    "free_disk_defer_fraction": 0.05,
    "max_age_seconds": MAX_AGE_SECONDS,
    "meaning": "Asesoría cooperativa: no reserva capacidad ni limita CPU o RAM.",
}


def _number(value, low=None, high=None):
    try:
        valid=isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value)
    except (OverflowError,TypeError,ValueError):
        valid=False
    if not valid:
        return False
    return (low is None or value >= low) and (high is None or value <= high)


def _fresh(record, now):
    measured = record.get("measured_at") if isinstance(record, dict) else None
    return _number(measured, 0) and 0 <= now - measured < MAX_AGE_SECONDS


def _unknown(reason, metrics):
    return {"version": VERSION, "measured_at": metrics.get("measured_at"),
            "decision": "unknown", "can_start": False, "reasons": [reason],
            "policy": dict(POLICY), "metrics": metrics}


def assess(system: dict, disk: dict, now: float) -> dict:
    """Assess supplied measurements without performing I/O."""
    metrics = {"cpu_percent": None, "cpu_interval_seconds": None,
               "load_1m": None, "cores": None, "pressure": None,
               "free_bytes": None, "total_bytes": None,
               "system_measured_at":None,"cpu_measured_at":None,
               "pressure_measured_at":None,"disk_measured_at":None}
    if not _number(now, 0) or not isinstance(system, dict) or not isinstance(disk, dict):
        return _unknown("Datos de evaluación inválidos.", metrics)
    cpu_record=system.get("cpu_breakdown")
    pressure_record=system.get("memory_pressure")
    cpu_record=cpu_record if isinstance(cpu_record,dict) else {}
    pressure_record=pressure_record if isinstance(pressure_record,dict) else {}
    timestamps=[record.get("measured_at") for record in (system,cpu_record,pressure_record,disk) if isinstance(record,dict)
                and _number(record.get("measured_at"),0)]
    measured_at=min(timestamps) if timestamps else None
    metrics.update(measured_at=measured_at,
                   system_measured_at=system.get("measured_at") if _number(system.get("measured_at"),0) else None,
                   cpu_measured_at=cpu_record.get("measured_at") if _number(cpu_record.get("measured_at"),0) else None,
                   pressure_measured_at=pressure_record.get("measured_at") if _number(pressure_record.get("measured_at"),0) else None,
                   disk_measured_at=disk.get("measured_at") if _number(disk.get("measured_at"),0) else None)
    cpu = cpu_record
    pressure = pressure_record
    cores = system.get("cores")
    load = system.get("load")
    system_fresh = _fresh(system, now)
    if system_fresh and type(cores) is int and cores >= 1:
        metrics["cores"] = cores
    if system_fresh and isinstance(load, (list, tuple)) and load and _number(load[0], 0):
        metrics["load_1m"] = load[0]
    if isinstance(cpu, dict) and cpu.get("status") == "ok" and _fresh(cpu, now):
        start, end, duration = cpu.get("interval_start"), cpu.get("interval_end"), cpu.get("duration_seconds")
        percent = cpu.get("user_percent")
        system_percent = cpu.get("system_percent")
        if (_number(start, 0) and _number(end, 0) and _number(duration, MIN_INTERVAL_SECONDS, MAX_INTERVAL_SECONDS)
                and abs((end-start)-duration) <= 0.25 and abs(cpu.get("measured_at")-end) <= 0.25
                and 0 <= now-end < MAX_AGE_SECONDS
                and _number(percent, 0, 100) and _number(system_percent, 0, 100)
                and percent + system_percent <= 100.0001):
            metrics["cpu_percent"] = percent + system_percent
            metrics["cpu_interval_seconds"] = duration
    valid_pressure = (isinstance(pressure, dict) and pressure.get("status") == "ok"
                      and _fresh(pressure, now)
                      and type(pressure.get("raw_value")) is int
                      and pressure["raw_value"] in (1, 2, 4)
                      and pressure.get("level") == {1:"normal", 2:"warning", 4:"critical"}[pressure["raw_value"]])
    if valid_pressure:
        metrics["pressure"] = pressure["level"]
    disk_valid = (disk.get("status") == "ok" and _fresh(disk, now)
                  and type(disk.get("total_bytes")) is int and disk["total_bytes"] > 0
                  and type(disk.get("free_bytes")) is int
                  and 0 <= disk["free_bytes"] <= disk["total_bytes"])
    if disk_valid:
        metrics["total_bytes"] = disk["total_bytes"]
        metrics["free_bytes"] = disk["free_bytes"]
    defer_reasons = []
    if metrics["cpu_percent"] is not None and metrics["cpu_percent"] >= 85:
        defer_reasons.append("El uso de CPU está en 85% o más.")
    if metrics["load_1m"] is not None and metrics["cores"] is not None and metrics["load_1m"] >= metrics["cores"]:
        defer_reasons.append("La carga de 1 minuto alcanza o supera los núcleos lógicos.")
    if valid_pressure and metrics["pressure"] in POLICY["pressure_defer_levels"]:
        defer_reasons.append("La presión de memoria del kernel está en advertencia o crítica.")
    if disk_valid:
        disk_limit = max(10 * GIB, int(metrics["total_bytes"] * 0.05))
        metrics["disk_defer_threshold_bytes"] = disk_limit
        if metrics["free_bytes"] < disk_limit:
            defer_reasons.append("El espacio libre está por debajo de la reserva configurada.")
    if defer_reasons:
        return {"version":VERSION,"measured_at":measured_at,"decision":"defer","can_start":False,
                "reasons":defer_reasons,"policy":dict(POLICY),"metrics":metrics}
    system_valid = (system_fresh and metrics["cores"] is not None
                    and metrics["load_1m"] is not None and metrics["cpu_percent"] is not None
                    and valid_pressure)
    if not system_valid or not disk_valid:
        reasons = []
        if metrics["cpu_percent"] is None: reasons.append("Lectura de CPU ausente, vencida o inválida.")
        if metrics["load_1m"] is None or metrics["cores"] is None: reasons.append("Carga o núcleos lógicos no disponibles.")
        if not valid_pressure: reasons.append("Presión de memoria no disponible o inválida.")
        if not disk_valid: reasons.append("Capacidad del disco no disponible o inválida.")
        return _unknown(" ".join(reasons) or "Lectura requerida no disponible.", metrics)
    return {"version": VERSION, "measured_at": measured_at, "decision": "allow",
            "can_start": True, "reasons": [],
            "policy": dict(POLICY), "metrics": metrics}


def disk_metrics(path: str = "/") -> dict:
    measured_at = time.time()
    try:
        usage = shutil.disk_usage(path)
        if usage.total <= 0 or not 0 <= usage.free <= usage.total:
            raise OSError("Lectura de capacidad de disco inválida.")
        return {"status":"ok", "measured_at":measured_at, "path":path,
                "total_bytes":usage.total, "used_bytes":usage.used, "free_bytes":usage.free,
                "reason":None}
    except (OSError, ValueError) as exc:
        return {"status":"error", "measured_at":measured_at, "path":path,
                "total_bytes":None, "used_bytes":None, "free_bytes":None,
                "reason":str(exc)[:256]}
