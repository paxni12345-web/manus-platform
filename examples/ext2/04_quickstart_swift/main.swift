import Foundation

let env = ProcessInfo.processInfo.environment
let base = env["IRIS_API_BASE"] ?? "https://api.iris.example.com"
print("Iris Swift quickstart target: \(base)")
