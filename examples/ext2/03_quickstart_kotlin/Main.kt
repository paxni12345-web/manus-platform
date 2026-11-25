fun main() {
    val base = System.getenv("IRIS_API_BASE") ?: "https://api.iris.example.com"
    val hasKey = !System.getenv("IRIS_API_KEY").isNullOrBlank()
    println("Iris Kotlin quickstart target=$base keyConfigured=$hasKey")
}
