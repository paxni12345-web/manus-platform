import assert from "node:assert/strict";
import { test } from "node:test";
import { streamSSE } from "./sse.js";

function makeChunkedStream(chunks: string[], failAfterFirst = false): ReadableStream<Uint8Array> {
  const enc = new TextEncoder();
  let index = 0;
  return new ReadableStream<Uint8Array>({
    pull(controller) {
      if (failAfterFirst && index === 1) {
        controller.error(new Error("network drop"));
        return;
      }
      if (index < chunks.length) {
        controller.enqueue(enc.encode(chunks[index]));
        index += 1;
      } else {
        controller.close();
      }
    },
  });
}

test("streamSSE reconnects on mid-stream drop with Last-Event-ID and dedupes", async () => {
  const seenHeaders: Array<string | null> = [];
  let call = 0;

  const mockFetch: typeof fetch = async (_input, init) => {
    const headers = new Headers(init?.headers);
    seenHeaders.push(headers.get("Last-Event-ID"));
    call += 1;

    if (call === 1) {
      return new Response(
        makeChunkedStream(["id: 1\nevent: step\ndata: {\"n\":1}\n\n"], true),
        { status: 200 },
      );
    }

    return new Response(
      makeChunkedStream([
        "id: 1\nevent: step\ndata: {\"n\":1}\n\n",
        "id: 2\nevent: task.completed\ndata: {\"n\":2}\n\n",
      ]),
      { status: 200 },
    );
  };

  const events = [];
  for await (const ev of streamSSE("https://api.iris.example.com/v1/tasks/t1/events", {
    fetchImpl: mockFetch,
    sleepFn: async () => {},
    maxReconnects: 3,
  })) {
    events.push(ev);
  }

  assert.equal(seenHeaders[0], null);
  assert.equal(seenHeaders[1], "1");
  assert.equal(events.length, 2);
  assert.equal(events[0]?.id, "1");
  assert.equal(events[1]?.id, "2");
  assert.equal(events[1]?.event, "task.completed");
});
