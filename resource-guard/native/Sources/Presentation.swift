import Foundation

enum UIFormat {
    static func pathTitle(_ path: String?, fallback: String = "Origen desconocido") -> String {
        guard let path, !path.isEmpty else { return fallback }
        if path == "/" { return "Carpeta raíz (/)" }
        if path == FileManager.default.homeDirectoryForCurrentUser.path { return "Carpeta personal" }
        return URL(fileURLWithPath: path).lastPathComponent
    }

    static func compactPath(_ path: String?) -> String {
        guard let path, !path.isEmpty else { return "Sin carpeta identificada" }
        let home = FileManager.default.homeDirectoryForCurrentUser.path
        if path == home { return "~" }
        return path.hasPrefix(home + "/") ? "~" + String(path.dropFirst(home.count)) : path
    }

    static func date(_ raw: String?) -> String {
        guard let raw, let value = StorageTime.date(raw) else { return "No disponible" }
        return date(value.timeIntervalSince1970)
    }

    static func date(_ epoch: Double?) -> String {
        guard let epoch, epoch.isFinite, epoch > 0, epoch < 253_402_300_800 else { return "No disponible" }
        return Date(timeIntervalSince1970: epoch).formatted(date: .abbreviated, time: .standard)
    }

    static func duration(_ seconds: Double?) -> String {
        guard let seconds, seconds.isFinite, seconds >= 0, seconds < Double(Int.max) else { return "No disponible" }
        let total = Int(seconds)
        if total >= 86_400 { return "\(total / 86_400) d \(total % 86_400 / 3_600) h" }
        if total >= 3_600 { return "\(total / 3_600) h \(total % 3_600 / 60) min" }
        if total >= 60 { return "\(total / 60) min \(total % 60) s" }
        return "\(total) s"
    }
}

enum InspectorPolicy {
    static func supports(_ section: Section) -> Bool { section != .hardware }
    static func footer(_ section: Section) -> String {
        switch section {
        case .docker: return "CPU y RAM del contenedor · dominio separado del Mac"
        case .storage: return "Bloques asignados · recuperación no garantizada"
        default: return "CPU equipo: 100% = toda la capacidad"
        }
    }
}
