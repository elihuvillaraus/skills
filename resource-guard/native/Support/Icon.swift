import AppKit
import Foundation

let folder = URL(fileURLWithPath: CommandLine.arguments[1])
try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
for base in [16, 32, 128, 256, 512] {
    for scale in [1, 2] {
        let size = base * scale
        let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: size, pixelsHigh: size,
            bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
            colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
        let t = CGFloat(size) / 1024
        NSColor(calibratedRed: 0.08, green: 0.15, blue: 0.22, alpha: 1).setFill()
        NSBezierPath(roundedRect: NSRect(x: 70*t, y: 70*t, width: 884*t, height: 884*t), xRadius: 190*t, yRadius: 190*t).fill()
        NSColor(calibratedRed: 0.47, green: 0.89, blue: 0.77, alpha: 1).setFill()
        for (x, h) in [(242, 270), (447, 490), (652, 380)] {
            NSBezierPath(roundedRect: NSRect(x: CGFloat(x)*t, y: 255*t, width: 132*t, height: CGFloat(h)*t), xRadius: 48*t, yRadius: 48*t).fill()
        }
        NSGraphicsContext.restoreGraphicsState()
        let suffix = scale == 2 ? "@2x" : ""
        try bitmap.representation(using: .png, properties: [:])!.write(to: folder.appendingPathComponent("icon_\(base)x\(base)\(suffix).png"))
    }
}
