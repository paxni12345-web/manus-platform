fn main() {
    let base = std::env::var("IRIS_API_BASE")
        .unwrap_or_else(|_| "https://api.iris.example.com".to_string());
    println!("Iris Rust quickstart target: {}", base);
}
