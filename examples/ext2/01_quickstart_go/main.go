package main

import (
	"fmt"
	"net/http"
	"os"
	"time"
)

func main() {
	base := os.Getenv("IRIS_API_BASE")
	if base == "" {
		base = "https://api.iris.example.com"
	}
	client := &http.Client{Timeout: 10 * time.Second}
	_ = client
	fmt.Println("Iris Go quickstart ready:", base)
}
