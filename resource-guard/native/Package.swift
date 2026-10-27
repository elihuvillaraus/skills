// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "Recursos",
    platforms: [.macOS(.v14)],
    products: [.executable(name: "Recursos", targets: ["Recursos"]), .executable(name: "RecursosFileHelper", targets: ["RecursosFileHelper"])],
    targets: [
        .executableTarget(name: "Recursos", path: "Sources"),
        .executableTarget(name: "RecursosFileHelper", path: "FileHelper"),
        .testTarget(name: "RecursosTests", dependencies: ["Recursos"], path: "Tests")
    ]
)
