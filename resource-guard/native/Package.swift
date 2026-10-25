// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "Recursos",
    platforms: [.macOS(.v14)],
    products: [.executable(name: "Recursos", targets: ["Recursos"])],
    targets: [
        .executableTarget(name: "Recursos", path: "Sources"),
        .testTarget(name: "RecursosTests", dependencies: ["Recursos"], path: "Tests")
    ]
)
