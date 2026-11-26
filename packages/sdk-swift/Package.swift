// swift-tools-version: 5.9
import PackageDescription
let package = Package(name: "AgentSDK", products: [.library(name: "AgentSDK", targets: ["AgentSDK"])], targets: [.target(name: "AgentSDK"), .testTarget(name: "AgentSDKTests", dependencies: ["AgentSDK"])])
