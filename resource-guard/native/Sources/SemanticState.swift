import Foundation
import SwiftUI
import AppKit

enum ResourceSeverity: String { case neutral, information, success, attention, critical }
enum ObservationFreshness { case live, stale, paused, unavailable }

struct ResourcePresentation {
    let severity: ResourceSeverity
    let freshness: ObservationFreshness
    let label: String
    let symbol: String
    let reason: String
    let observedAt: Date?

    var color: Color {
        switch severity {
        case .neutral: return Color(nsColor: .secondaryLabelColor)
        case .information: return Color(nsColor: .systemBlue)
        case .success: return Color(nsColor: .systemGreen)
        case .attention: return Color(nsColor: .systemOrange)
        case .critical: return Color(nsColor: .systemRed)
        }
    }
}

enum ResourceSemantics {
    static let freshnessInterval: TimeInterval = 24

    static func memory(pressure: MemoryPressure?, observedAt: Date?, now: Date, paused: Bool, refreshFailed: Bool) -> ResourcePresentation {
        let valid = pressure?.status == "ok"
        let severity: ResourceSeverity
        let label: String
        let symbol: String
        switch valid ? pressure?.level : nil {
        case "normal": severity = .success; label = "Memoria: presión normal"; symbol = "checkmark.circle"
        case "warning": severity = .attention; label = "Memoria: presión elevada"; symbol = "exclamationmark.triangle"
        case "critical": severity = .critical; label = "Memoria: presión crítica"; symbol = "exclamationmark.octagon"
        default: severity = .neutral; label = "Presión de memoria no disponible"; symbol = "questionmark.circle"
        }
        return present(severity, label, symbol, reason: pressure?.reason ?? (severity == .neutral ? "No hay una lectura válida de presión de memoria." : "Condición de memoria observada por el kernel."), observedAt: observedAt, now: now, paused: paused, refreshFailed: refreshFailed, valid: severity != .neutral)
    }

    static func workload(value: Double?, observedAt: Date?, now: Date, paused: Bool, refreshFailed: Bool) -> ResourcePresentation {
        let valid = value.map { $0.isFinite && $0 >= 0 } ?? false
        return present(valid ? .information : .neutral, valid ? "Actividad observada" : "Actividad no disponible", valid ? "waveform.path" : "questionmark.circle", reason: valid ? "El porcentaje describe uso; por sí solo no demuestra un fallo." : "No hay un intervalo de uso válido.", observedAt: observedAt, now: now, paused: paused, refreshFailed: refreshFailed, valid: valid)
    }

    static func job(status: String) -> ResourcePresentation {
        let severity: ResourceSeverity
        let label: String
        let symbol: String
        switch status {
        case "passed": severity = .success; label = "Correcta"; symbol = "checkmark.circle"
        case "queued": severity = .information; label = "En espera"; symbol = "clock"
        case "running": severity = .information; label = "En ejecución"; symbol = "play.circle"
        case "failed": severity = .critical; label = "Falló"; symbol = "xmark.circle"
        case "timed_out": severity = .critical; label = "Tiempo agotado"; symbol = "exclamationmark.circle"
        case "cancelled": severity = .neutral; label = "Cancelada"; symbol = "stop.circle"
        case "abandoned": severity = .neutral; label = "Interrumpida"; symbol = "pause.circle"
        default: severity = .neutral; label = "Estado desconocido"; symbol = "questionmark.circle"
        }
        return ResourcePresentation(severity: severity, freshness: .live, label: label, symbol: symbol, reason: "Estado de la prueba: \(status).", observedAt: nil)
    }

    private static func present(_ severity: ResourceSeverity, _ label: String, _ symbol: String, reason: String, observedAt: Date?, now: Date, paused: Bool, refreshFailed: Bool, valid: Bool) -> ResourcePresentation {
        guard valid, let observedAt, observedAt.timeIntervalSince1970.isFinite, now.timeIntervalSince1970.isFinite else {
            return ResourcePresentation(severity: .neutral, freshness: .unavailable, label: "No disponible", symbol: "questionmark.circle", reason: reason + (paused ? " Actualización en pausa; sin observación válida." : " Sin observación válida."), observedAt: observedAt)
        }
        let age = max(0, now.timeIntervalSince(observedAt))
        let freshness: ObservationFreshness = paused ? .paused : refreshFailed || observedAt.timeIntervalSince(now) > 1 || age >= freshnessInterval ? .stale : .live
        let suffix: String
        switch freshness {
        case .paused: suffix = " Lectura histórica; actualización en pausa."
        case .stale: suffix = refreshFailed ? " Lectura histórica; falló la actualización." : " Lectura histórica; observación fuera del intervalo vigente."
        default: suffix = ""
        }
        return ResourcePresentation(severity: severity, freshness: freshness, label: label + (freshness == .live ? "" : " · histórica"), symbol: symbol, reason: reason + suffix, observedAt: observedAt)
    }
}
