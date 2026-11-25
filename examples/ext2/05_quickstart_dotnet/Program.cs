using System;

var baseUrl = Environment.GetEnvironmentVariable("IRIS_API_BASE") ?? "https://api.iris.example.com";
Console.WriteLine($"Iris .NET quickstart target: {baseUrl}");
