import AppKit
import SwiftUI
#if DEBUG
import ScreenCaptureKit
#endif

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) { NSApp.activate(ignoringOtherApps: true) }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { false }
}

@main
struct RecursosApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var delegate
    @StateObject private var store = ResourceStore()
    var body: some Scene {
        Window("Recursos", id: "main") {
            MainView().environmentObject(store)
        }
        .defaultSize(width: 1200, height: 800)
        .windowToolbarStyle(.unifiedCompact)
        .commands {
            CommandGroup(replacing: .newItem) { }
            CommandMenu("Recursos") {
                Button("Actualizar") { Task { await store.refresh(force: true) } }.keyboardShortcut("r")
                Toggle("Pausar lecturas", isOn: $store.paused).keyboardShortcut("p", modifiers: [.command, .shift])
                Toggle("Mostrar inspector", isOn: $store.showInspector).keyboardShortcut("i", modifiers: [.command, .option])
                Divider()
                Button("Abrir panel web") { store.openWebPanel() }
                Button("Copiar comando test-safe") { store.copy("test-safe") }
            }
        }
        MenuBarExtra {
            MenuView().environmentObject(store)
        } label: {
            HStack(spacing: 4) {
                Image(systemName: "cpu")
                Text(store.cpuBarLabel)
                if !store.paused, store.currentCPU == nil { Image(systemName: "clock") }
            }.accessibilityLabel("Recursos · " + store.cpuBarLabel + " · " + store.observationPresentation.label)
        }.menuBarExtraStyle(.window)
    }
}

struct MenuView: View {
    @EnvironmentObject var store: ResourceStore
    @Environment(\.openWindow) var openWindow
    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack { Label("Recursos", systemImage: "waveform.path.ecg").font(.headline); Spacer(); if store.refreshing { ProgressView().controlSize(.small) } }
            if let state = store.snapshot {
                StateLabel(presentation: store.memoryPresentation).font(.system(size: 12, weight: .medium))
                Text(store.memoryPresentation.reason).font(.system(size: 11)).foregroundStyle(.secondary)
                StateLabel(presentation: store.observationPresentation).font(.system(size: 11))
                DetailLine(title: "CPU total", value: store.currentCPU.map(Format.percent) ?? "—")
                if let cpu = store.liveCPU?.cpu_breakdown {
                    Text("CPU: " + (cpu.measured_at.map { Date(timeIntervalSince1970: $0).formatted(date: .omitted, time: .standard) } ?? "sin lectura") + " · ventana " + (cpu.duration_seconds.map { Format.number($0) + " s" } ?? "—"))
                        .font(.system(size: 11)).foregroundStyle(.secondary)
                }
                HStack(spacing: 14) {
                    MiniHistoryView(title: "CPU", samples: store.history)
                    MiniHistoryView(title: "Presión", samples: store.memoryHistory, pressure: true)
                }
                DetailLine(title: "Swap", value: Format.memory(state.system.swap_bytes))
                DetailLine(title: "Pruebas en curso", value: String(store.activeTests))
                DetailLine(title: "Sesiones de agentes", value: String(state.agents?.count ?? state.claude.count))
                Text("Última lectura: \(Date(timeIntervalSince1970: state.timestamp).formatted(date: .omitted, time: .shortened))")
                    .font(.system(size: 12)).foregroundStyle(.secondary)
            } else { Text("Conectando con el motor…").foregroundStyle(.secondary) }
            if let error = store.error { Text(error).font(.system(size: 12)).foregroundStyle(.orange) }
            Divider()
            Button { openWindow(id: "main"); NSApp.activate(ignoringOtherApps: true) } label: { Text("Abrir Recursos").frame(maxWidth: .infinity) }.buttonStyle(.borderedProminent)
            Button("Revisar optimización…") {
                store.showOptimization = true; openWindow(id: "main"); NSApp.activate(ignoringOtherApps: true)
            }.disabled(store.snapshot == nil || store.actionRunning)
            HStack {
                Button("Actualizar") { Task { await store.refresh(force: true) } }.disabled(store.refreshing)
                Spacer()
                Button("Salir") { NSApp.terminate(nil) }.foregroundStyle(.secondary)
            }.font(.system(size: 12))
        }
        .padding(20).frame(width: 290)
        .background(Color(nsColor: .windowBackgroundColor))
        .onAppear { Task { await store.visibilityChanged(menu: true) } }
        .onDisappear { Task { await store.visibilityChanged(menu: false) } }
    }
}

#if DEBUG
@MainActor
enum CaptureCoordinator {
    nonisolated static func colorScheme(for appearance: NSAppearance.Name?) -> ColorScheme? {
        guard let appearance else { return nil }
        return appearance == .darkAqua || appearance == .accessibilityHighContrastDarkAqua ? .dark : .light
    }
    static var captured = false
    static func run(store: ResourceStore) async {
        let arguments = ProcessInfo.processInfo.arguments
        guard !captured, let index = arguments.firstIndex(of: "--capture-directory"), arguments.indices.contains(index + 1), store.snapshot != nil else { return }
        captured = true
        let directory = URL(fileURLWithPath: arguments[index + 1])
        try? FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        try? await Task.sleep(nanoseconds: 6_000_000_000)
        await store.refresh(force: true)
        let originalSection = store.section, originalPaused = store.paused
        let originalSelection = store.selectedID
        defer { store.section = originalSection; store.paused = originalPaused; store.selectedID = originalSelection }
        store.paused = !arguments.contains("--capture-live")
        let allTargets: [(Section, String, NSAppearance.Name)] = [(.overview, "overview-light", .aqua), (.overview, "overview-dark", .darkAqua), (.overview, "overview-contrast", .accessibilityHighContrastAqua), (.overview, "overview-monochrome", .aqua), (.claude, "claude-light", .aqua), (.diagnostics, "diagnostics-dark", .darkAqua), (.tests, "tests-light", .aqua), (.agents, "agents-dark", .darkAqua), (.hardware, "hardware-light", .aqua), (.projects, "projects-light", .aqua), (.projects, "projects-dark", .darkAqua), (.alerts, "alerts-light", .aqua), (.alerts, "alerts-dark", .darkAqua), (.docker, "docker-dark", .darkAqua), (.storage, "storage-light", .aqua), (.storage, "storage-dark", .darkAqua), (.overview, "optimization-light", .aqua)]
        let reviewSections: [(Section, String)] = [(.overview,"overview"),(.projects,"projects"),(.docker,"docker"),(.storage,"storage"),(.hardware,"hardware"),(.agents,"agents"),(.alerts,"alerts")]
        let reviewTargets: [(Section, String, NSAppearance.Name)] = reviewSections.flatMap { section, name in [(section,name + "-light",.aqua),(section,name + "-dark",.darkAqua)] }
        let selectedTargets = arguments.contains("--capture-ui-review") ? reviewTargets : allTargets
        var targets = arguments.contains("--capture-dark-only") ? selectedTargets.filter { $0.2 == .darkAqua } : selectedTargets
        if let filterIndex = arguments.firstIndex(of: "--capture-sections"), arguments.indices.contains(filterIndex + 1) {
            let names = Set(arguments[filterIndex + 1].split(separator: ",").map(String.init))
            targets = targets.filter { names.contains(String($0.1.split(separator: "-")[0])) }
        }
        let compact = arguments.contains("--capture-compact")
        for (section, filename, appearance) in targets {
            store.section = section
            if section == .storage { await store.storage.refreshVolumes() }
            if section == .projects { store.selectedProjectID = store.snapshot?.projects?.first(where: { $0.canonical_path?.contains("/Docs/") == true })?.id ?? store.snapshot?.projects?.first?.id }
            if section == .docker {
                await store.docker.select(store.snapshot?.docker?.containers?.first(where: { $0.state == "running" })?.id ?? store.snapshot?.docker?.containers?.first?.id)
            }
            if section == .alerts { store.selectedAlertID = store.snapshot?.alerts?.first?.id }
            store.showOptimization = filename == "optimization-light"
            store.captureMonochrome = filename == "overview-monochrome"
            store.showInspector = section != .overview
            try? await Task.sleep(nanoseconds: 200_000_000)
            store.selectedID = [.overview, .projects, .alerts, .docker, .storage, .hardware].contains(section) ? nil : store.rows.first?.id
            await store.loadDetail()
            guard let window = NSApp.windows.first(where: { $0.title == "Recursos" || $0.contentView != nil && $0.isVisible && $0.frame.width > 900 }) else { continue }
            let originalAppearance = window.appearance
            defer { store.captureColorScheme = nil; window.appearance = originalAppearance; store.captureMonochrome = false }
            store.captureColorScheme = colorScheme(for: appearance)
            window.appearance = NSAppearance(named: appearance)
            window.setContentSize(NSSize(width: compact ? 980 : 1200, height: compact ? 640 : 800))
            window.center()
            window.makeKeyAndOrderFront(nil)
            try? await Task.sleep(nanoseconds: 800_000_000)
            let destination = directory.appendingPathComponent(filename + ".png")
            var method = "view-cache"
            if #available(macOS 14.4, *) {
                do {
                    let ownContent = try await SCShareableContent.currentProcess
                    if let ownWindow = ownContent.windows.first(where: { $0.windowID == UInt32(window.windowNumber) }) {
                        let filter = SCContentFilter(desktopIndependentWindow: ownWindow)
                        let config = SCStreamConfiguration()
                        config.width = Int(window.frame.width * window.backingScaleFactor); config.height = Int(window.frame.height * window.backingScaleFactor)
                        config.showsCursor = false
                        let image = try await SCScreenshotManager.captureImage(contentFilter: filter, configuration: config)
                        let bitmap = NSBitmapImageRep(cgImage: image)
                        try bitmap.representation(using: .png, properties: [:])?.write(to: destination)
                        method = "current-process-window"
                    }
                } catch { method = "capture-error: \(error.localizedDescription)" }
            }
            if method != "current-process-window", let view = window.contentView, let bitmap = view.bitmapImageRepForCachingDisplay(in: view.bounds) {
                view.cacheDisplay(in: view.bounds, to: bitmap)
                if let data = bitmap.representation(using: .png, properties: [:]) { try? data.write(to: destination) }
            }
            let info = "scale \(window.backingScaleFactor); appearance \(window.effectiveAppearance.name.rawValue); monochrome \(store.captureMonochrome); window \(window.frame); min \(window.minSize); content \(String(describing: window.contentView?.frame)); bounds \(String(describing: window.contentView?.bounds)); \(method)"
            try? info.write(to: directory.appendingPathComponent(filename + ".txt"), atomically: true, encoding: .utf8)
        }
        let summary = "Native captures; Claude \(store.snapshot?.claude.count ?? 0); diagnostics \(store.snapshot?.diagnostics?.count ?? 0)"
        try? summary.write(to: directory.appendingPathComponent("result.txt"), atomically: true, encoding: .utf8)
        store.showOptimization = false
        try? await Task.sleep(nanoseconds: 300_000_000)
        NSApp.terminate(nil)
    }
}
#endif
