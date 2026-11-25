public class Main {
  public static void main(String[] args) {
    String base = System.getenv().getOrDefault("IRIS_API_BASE", "https://api.iris.example.com");
    String key = System.getenv().getOrDefault("IRIS_API_KEY", "");
    System.out.println("Iris Java quickstart target=" + base + " keyConfigured=" + (!key.isEmpty()));
  }
}
