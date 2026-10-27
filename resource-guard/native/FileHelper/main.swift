import Foundation
import Darwin
import CoreFoundation

func identity(_ path: String) throws -> stat {
    var value = stat()
    guard lstat(path, &value) == 0, (value.st_mode & S_IFMT) != S_IFLNK else { throw NSError(domain: "identity", code: 1) }
    return value
}
var requestID = ""
func emit(_ object: [String: Any]) { if let data = try? JSONSerialization.data(withJSONObject: object), data.count <= 4096 { FileHandle.standardOutput.write(data); FileHandle.standardOutput.write(Data([10])) } }
do {
    let data = FileHandle.standardInput.readData(ofLength: 4097)
    guard data.count <= 4096, let request = try JSONSerialization.jsonObject(with: data) as? [String: Any], Set(request.keys) == Set(["version", "operation", "request_id", "escrow_path", "expected_device", "expected_inode"]),
          let version = request["version"] as? NSNumber, CFGetTypeID(version) != CFBooleanGetTypeID(), version.intValue == 1,
          request["operation"] as? String == "trash", let rid = request["request_id"] as? String, !rid.isEmpty, rid.utf8.count <= 128,
          let path = request["escrow_path"] as? String, path.utf8.count <= 2048, path.hasPrefix("/"),
          let device = request["expected_device"] as? NSNumber, CFGetTypeID(device) != CFBooleanGetTypeID(), device.int64Value > 0,
          let inode = request["expected_inode"] as? NSNumber, CFGetTypeID(inode) != CFBooleanGetTypeID(), inode.int64Value > 0 else { throw NSError(domain: "request", code: 1) }
    requestID = rid
    let url = URL(fileURLWithPath: path), parent = url.deletingLastPathComponent()
    guard !path.hasSuffix("/"), !path.contains("//"), !path.split(separator: "/").contains(where: { $0 == "." || $0 == ".." }), parent.lastPathComponent.hasPrefix(".recursos-escrow-"), parent.lastPathComponent.count > 18 else { throw NSError(domain: "escrow", code: 1) }
    let p = try identity(parent.path)
    guard p.st_uid == geteuid(), p.st_mode & 0o777 == 0o700, p.st_mode & S_IFMT == S_IFDIR else { throw NSError(domain: "escrow", code: 2) }
    var ancestor = parent
    while ancestor.path != "/" { _ = try identity(ancestor.path); ancestor.deleteLastPathComponent() }
    let before = try identity(path)
    guard before.st_uid == geteuid(), Int64(before.st_dev) == device.int64Value, Int64(before.st_ino) == inode.int64Value else { throw NSError(domain: "identity", code: 2) }
    let trash = try FileManager.default.url(for: .trashDirectory, in: .userDomainMask, appropriateFor: url, create: false)
    let t = try identity(trash.path)
    guard t.st_uid == geteuid(), t.st_mode & S_IFMT == S_IFDIR, t.st_dev == before.st_dev else { throw NSError(domain: "same-volume-trash", code: 1) }
    let final = try identity(path)
    guard final.st_dev == before.st_dev, final.st_ino == before.st_ino else { throw NSError(domain: "identity", code: 3) }
    var result: NSURL?
    try FileManager.default.trashItem(at: url, resultingItemURL: &result)
    guard let destination = result as URL? else { throw NSError(domain: "missing-result", code: 1) }
    let actual = try identity(destination.path)
    guard actual.st_dev == before.st_dev, actual.st_ino == before.st_ino else { throw NSError(domain: "result-identity", code: 1) }
    emit(["version": 1, "request_id": rid, "status": "succeeded", "resulting_path": destination.path, "device": Int64(actual.st_dev), "inode": Int64(actual.st_ino)])
} catch {
    emit(["version": 1, "request_id": requestID, "status": "failed", "code": "refused-or-unknown", "message": String(describing: error).prefix(500).description])
    exit(1)
}
