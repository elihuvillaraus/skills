import Foundation

struct StorageCoverage: Decodable {
    let status: String
    let processed_entries: Int
    let pending_roots: [String]
    let skipped_count: Int
    let reasons: [String]
    let truncated: Bool
}
struct StorageVolume: Decodable, Identifiable {
    let id: String; let mount_path: String; let device: Int64
    let total_bytes: Int64?; let available_bytes: Int64?
    let measured_at: String; let status: String; let reason: String?
}
struct StorageSample: Decodable, Identifiable {
    var id: String { volume_id + measured_at }
    let volume_id: String; let measured_at: String
    let available_bytes: Int64?; let total_bytes: Int64?; let break_before: Bool
}
struct StorageRoot: Decodable, Identifiable {
    let id: String; let title: String?; let path: String?
}
struct StorageVolumes: Decodable {
    let volumes: [StorageVolume]; let samples: [StorageSample]; let roots: [StorageRoot]
    let warnings: [String]?
}
struct StorageGit: Decodable {
    let common_dir: String; let registered_path: String
    let head: String?; let branch: String?; let main: Bool; let locked: Bool
    let prunable_reason: String?; let exists: Bool?; let tracked_changes: Bool?
    let untracked: Bool?; let ignored: Bool?; let detached: Bool?; let upstream: String?
    let ahead: Int?; let backed_by_remote_ref: Bool?; let active: Bool?
    let process_coverage: String; let checked_at: String?
}
struct StorageObject: Decodable, Identifiable {
    let id: String; let kind: String; let entry_type: String?; let source: String?; let path: String?; let title: String
    let parent_id: String?; let volume_id: String?; let allocated_bytes: Int64?; let apparent_bytes: Int64?
    let measured_at: String; let coverage: StorageCoverage
    let protection_reasons: [String]; let supported_operations: [String]; let git: StorageGit?
}
struct StorageScan: Decodable {
    let scan_id: String; let state: String; let started_at: String; let finished_at: String?
    let current_root: String?; let coverage: StorageCoverage; let total_objects: Int
    let objects: [StorageObject]; let offset: Int; let next_offset: Int?; let error: String?
    var active: Bool { ["queued", "running"].contains(state) }
}
struct StoragePlan: Decodable {
    let plan_id: String; let nonce: String; let operation: String; let expires_at: String
    let objects: [StorageObject]; let exact_effect: String; let irreversible: Bool
    let allocation_estimate_bytes: Int64?; let estimate_warning: String
    let confirmation: String; let blocked_reasons: [String]
    func isExpired(at now: Date = Date()) -> Bool { StorageTime.date(expires_at).map { $0 <= now } ?? true }
}
struct StorageResult: Decodable, Identifiable {
    var id: String { object_id }; let object_id: String; let path: String; let status: String
    let reason: String?; let receipt_id: String?; let recovery_path: String?
}
struct StorageOperation: Decodable {
    let operation_id: String; let state: String; let results: [StorageResult]
    let volumes_before: [StorageVolume]; let volumes_after: [StorageVolume]
    var active: Bool { ["queued", "running"].contains(state) }
}
struct StorageReceipt: Decodable, Identifiable {
    var id: String { receipt_id }; let receipt_id: String
    let original_path: String; let actual_trash_path: String; let action_time: String
    let allocated_bytes: Int64?; let apparent_bytes: Int64?; let status: String
}
struct StorageReceipts: Decodable {
    let inventory_id: String; let receipts: [StorageReceipt]; let next_offset: Int?
}

struct StorageHistoryPoint: Identifiable {
    let id: Int; let date: Date; let available: Int64; let segment: Int
}
enum StorageTime {
    static func date(_ value: String) -> Date? {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = formatter.date(from: value) { return date }
        formatter.formatOptions = [.withInternetDateTime]
        return formatter.date(from: value)
    }
    static func points(_ samples: [StorageSample]) -> [StorageHistoryPoint] {
        var segment = 0; var previous: Date?; var result: [StorageHistoryPoint] = []
        for (index, sample) in samples.enumerated() {
            guard let time = date(sample.measured_at), let available = sample.available_bytes else { segment += 1; previous = nil; continue }
            if sample.break_before || previous.map({ time.timeIntervalSince($0) > 90 || time <= $0 }) == true { segment += 1 }
            result.append(StorageHistoryPoint(id: index, date: time, available: available, segment: segment))
            previous = time
        }
        return result
    }
}
