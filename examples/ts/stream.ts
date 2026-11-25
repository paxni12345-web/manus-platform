/**
 * TypeScript example: stream (ฟัง events).
 */
import { AgentClient } from "@agent/sdk";

export async function runExample(): Promise<void> {
  const baseUrl = process.env.IRIS_API_BASE ?? "https://api.iris.example.com";
  const apiKey = process.env.IRIS_API_KEY ?? "";
  const client = new AgentClient({ baseUrl, apiKey });
  const tasks = await client.listTasks();
  console.log("tasks count:", tasks.items.length);
}
