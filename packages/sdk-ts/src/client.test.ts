import assert from "node:assert/strict";
import { test } from "node:test";
import { AgentClient, Client } from "./index.js";

test("Client alias and key redaction", () => {
  assert.equal(Client, AgentClient);
  const client = new AgentClient({
    baseUrl: "https://api.iris.example.com/",
    apiKey: "sk_live_super_secret_12345",
  });
  assert.equal(client.toString().includes("super_secret"), false);
  assert.equal(JSON.stringify(client).includes("super_secret"), false);
});

test("AgentClient exercises tasks, messages, files, schedules, keys", async () => {
  const calls: Array<{ method: string; url: string }> = [];
  const mockFetch: typeof fetch = async (input, init) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = init?.method ?? "GET";
    calls.push({ method, url });

    if (method === "GET" && url.endsWith("/v1/tasks")) {
      return new Response(JSON.stringify({ items: [{ id: "t1", status: "done" }] }), { status: 200 });
    }
    if (method === "POST" && url.endsWith("/v1/tasks")) {
      return new Response(JSON.stringify({ id: "t2", status: "queued" }), { status: 201 });
    }
    if (method === "GET" && url.endsWith("/v1/tasks/t2")) {
      return new Response(JSON.stringify({ id: "t2", messages: [], files: [] }), { status: 200 });
    }
    if (method === "POST" && url.endsWith("/v1/tasks/t2/cancel")) {
      return new Response(JSON.stringify({ ok: true }), { status: 200 });
    }
    if (method === "POST" && url.endsWith("/v1/tasks/t2/messages")) {
      return new Response(JSON.stringify({ ok: true }), { status: 200 });
    }
    if (method === "GET" && url.endsWith("/v1/tasks/t2/files")) {
      return new Response(JSON.stringify({ files: [{ id: "f1", filename: "a.txt", mime: "text/plain", size_bytes: 3 }] }), { status: 200 });
    }
    if (method === "GET" && url.includes("/v1/files/f1?download=true")) {
      return new Response(new Uint8Array([97, 98, 99]), { status: 200 });
    }
    if (method === "POST" && url.endsWith("/v1/uploads")) {
      return new Response(JSON.stringify({ file_id: "f2", upload_url: "/v1/uploads/f2/bytes" }), { status: 201 });
    }
    if (method === "PUT" && url.endsWith("/v1/uploads/f2/bytes")) {
      return new Response(JSON.stringify({ ok: true }), { status: 200 });
    }
    if (method === "POST" && url.endsWith("/v1/uploads/f2/complete")) {
      return new Response(JSON.stringify({ id: "f2", filename: "b.txt", mime: "text/plain", size_bytes: 2 }), { status: 200 });
    }
    if (method === "GET" && url.endsWith("/v1/schedules")) {
      return new Response(JSON.stringify({ schedules: [] }), { status: 200 });
    }
    if (method === "POST" && url.endsWith("/v1/schedules")) {
      return new Response(JSON.stringify({ id: "s1", name: "daily", cron_expr: "0 9 * * *", timezone: "Asia/Bangkok", prompt: "hi", enabled: true }), { status: 200 });
    }
    if (method === "DELETE" && url.endsWith("/v1/schedules/s1")) {
      return new Response(JSON.stringify({ deleted: true }), { status: 200 });
    }
    if (method === "GET" && url.endsWith("/v1/api-keys")) {
      return new Response(JSON.stringify([{ id: "k1", name: "cli" }]), { status: 200 });
    }
    if (method === "POST" && url.endsWith("/v1/api-keys")) {
      return new Response(JSON.stringify({ id: "k2", name: "new", key: "sk_x" }), { status: 201 });
    }
    if (method === "DELETE" && url.endsWith("/v1/api-keys/k2")) {
      return new Response(JSON.stringify({ ok: true }), { status: 200 });
    }
    if (method === "GET" && url.endsWith("/v1/orgs")) {
      return new Response(JSON.stringify({ orgs: [{ id: "org-1", slug: "acme" }] }), { status: 200 });
    }
    if (method === "GET" && url.endsWith("/v1/skills")) {
      return new Response(JSON.stringify({ skills: [{ id: "sk-1", name: "csv" }] }), { status: 200 });
    }
    if (method === "GET" && url.endsWith("/v1/connectors")) {
      return new Response(JSON.stringify({ accounts: [{ id: "conn-1" }] }), { status: 200 });
    }
    return new Response("Not Found", { status: 404 });
  };

  const client = new AgentClient({ baseUrl: "https://api.iris.example.com", apiKey: "sk_test", fetchImpl: mockFetch });
  const page = await client.listTasks();
  assert.equal(page.items.length, 1);

  const created = await client.tasks.create({ prompt: "hello" });
  assert.equal(created.id, "t2");
  await client.tasks.get("t2");
  await client.tasks.cancel("t2");
  await client.messages.send("t2", { content: "follow up" });

  const files = await client.files.list("t2");
  assert.equal(files[0]?.id, "f1");
  const downloaded = await client.files.download("f1");
  assert.deepEqual(downloaded, new Uint8Array([97, 98, 99]));
  const uploaded = await client.files.uploadBytes({ filename: "b.txt", content: "hi" });
  assert.equal(uploaded.id, "f2");

  assert.deepEqual(await client.schedules.list(), []);
  await client.schedules.create({ name: "daily", cron_expr: "0 9 * * *", prompt: "hi" });
  await client.schedules.delete("s1");

  assert.equal((await client.keys.list()).length, 1);
  await client.keys.create({ name: "new" });
  await client.keys.revoke("k2");

  assert.equal((await client.org.list()).length, 1);
  assert.equal((await client.extensions.listSkills()).length, 1);
  assert.equal((await client.extensions.listConnectors()).length, 1);

  assert.equal(calls.length, 19);
});
