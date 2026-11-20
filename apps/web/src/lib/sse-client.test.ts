/**
 * Unit tests for apps/web/src/lib/sse-client.ts.
 *
 * Tests mid-message frame splitting, CRLF chunk boundaries, multi-byte Thai UTF-8 chunks,
 * heartbeat comments, Last-Event-ID & Authorization header transmission, and HTTP errors.
 */

import { describe, expect, it, vi } from "vitest";

import {
  SseFrameParser,
  SseHttpError,
  parseSseFrame,
  streamSseEvents,
  type RawSseFrame,
} from "@/lib/sse-client";

function makeEventPayload(seq: number, type: string, payload: Record<string, unknown>): string {
  return JSON.stringify({
    id: `01JTESTEVENT0000000000000${seq}`,
    task_id: "01JTESTTASK000000000000001",
    seq,
    type,
    ts: "2026-11-13T10:00:00Z",
    payload,
  });
}

describe("SseFrameParser", () => {
  it("parses frames split across arbitrary mid-message chunks", () => {
    const parser = new SseFrameParser();
    const json1 = makeEventPayload(1, "thought", { delta: "กำลังวิเคราะห์", full: null });
    const json2 = makeEventPayload(2, "task_done", {
      summary: "เสร็จสิ้น",
      deliverables: [],
      assumptions: [],
    });

    const fullStream = [
      ": heartbeat keepalive",
      "",
      "id: 1",
      "event: thought",
      `data: ${json1}`,
      "",
      "id: 2",
      "event: task_done",
      `data: ${json2.slice(0, 20)}`,
      "",
    ].join("\n");

    const partA = fullStream.slice(0, 18);
    const partB = fullStream.slice(18, 65);
    const partC = fullStream.slice(65);
    expect(parser.feed(partA)).toEqual([]);
    const framesB = parser.feed(partB);
    const framesC = parser.feed(partC);
    const combined = [...framesB, ...framesC];

    expect(combined.length).toBeGreaterThanOrEqual(1);
    expect(combined[0]?.id).toBe("1");
    expect(combined[0]?.event).toBe("thought");
    expect(parseSseFrame(combined[0] as RawSseFrame).data.seq).toBe(1);
  });

  it("handles CRLF boundaries split across chunks and multiline data fields", () => {
    const parser = new SseFrameParser();
    const p1 = "id: 42\r\nevent: thought\r";
    const p2 = '\ndata: {"id":"e1","task_id":"t1",\r\ndata: "seq":42,"type":"thought","ts":"2026-11-13T00:00:00Z","payload":{"delta":"hi","full":null}}\r\n\r\n';

    expect(parser.feed(p1)).toEqual([]);
    const frames = parser.feed(p2);
    expect(frames).toHaveLength(1);
    expect(frames[0]?.id).toBe("42");
    expect(frames[0]?.data).toContain("\n");
    const parsed = parseSseFrame(frames[0] as RawSseFrame);
    expect(parsed.data.seq).toBe(42);
    expect(parsed.event).toBe("thought");
  });

  it("persists lastEventId and parses retry field while ignoring NUL id", () => {
    const parser = new SseFrameParser();
    const frames = parser.feed(
      [
        "id: 9",
        "retry: 3000",
        `data: ${makeEventPayload(9, "task_started", { mode: "fast" })}`,
        "",
        "id: bad\0id",
        `data: ${makeEventPayload(10, "task_cancelled", { reason: "user" })}`,
        "",
        "",
      ].join("\n"),
    );
    expect(frames).toHaveLength(2);
    expect(frames[0]?.id).toBe("9");
    expect(frames[0]?.retry).toBe(3000);
    expect(frames[1]?.id).toBe("9");
  });
});

describe("streamSseEvents", () => {
  it("sends Authorization and Last-Event-ID headers and decodes split Thai UTF-8 chunks", async () => {
    const payload = makeEventPayload(7, "thought", { delta: "สวัสดีครับ", full: null });
    const rawWire = `id: 7\nevent: thought\ndata: ${payload}\n\n`;
    const bytes = new TextEncoder().encode(rawWire);

    // Split inside a 3-byte Thai UTF-8 character sequence to test streaming TextDecoder.
    const splitPoint = bytes.indexOf(0xe0) + 1;
    const chunk1 = bytes.slice(0, splitPoint);
    const chunk2 = bytes.slice(splitPoint);

    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(chunk1);
        controller.enqueue(chunk2);
        controller.close();
      },
    });

    const mockFetch = vi.fn(async (_url: RequestInfo | URL, _init?: RequestInit) => {
      return new Response(stream, {
        status: 200,
        headers: { "Content-Type": "text/event-stream" },
      });
    });

    const received = [];
    for await (const ev of streamSseEvents("http://localhost:8000/v1/tasks/t1/events", {
      accessToken: "secret-jwt-token",
      lastEventId: 6,
      fetchImpl: mockFetch as unknown as typeof fetch,
    })) {
      received.push(ev);
    }

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const callHeaders = mockFetch.mock.calls[0]?.[1]?.headers as Headers;
    expect(callHeaders.get("Authorization")).toBe("Bearer secret-jwt-token");
    expect(callHeaders.get("Last-Event-ID")).toBe("6");
    expect(callHeaders.get("Accept")).toBe("text/event-stream");

    expect(received).toHaveLength(1);
    expect(received[0]?.id).toBe("7");
    expect(received[0]?.data.type).toBe("thought");
    if (received[0]?.data.type === "thought") {
      expect(received[0].data.payload.delta).toBe("สวัสดีครับ");
    }
  });

  it("throws SseHttpError on non-2xx responses", async () => {
    const mockFetch = vi.fn(async () => new Response("Unauthorized", { status: 401 }));

    await expect(async () => {
      for await (const _ev of streamSseEvents("http://localhost:8000/v1/tasks/t1/events", {
        fetchImpl: mockFetch as unknown as typeof fetch,
      })) {
        // should not emit
      }
    }).rejects.toThrowError(SseHttpError);
  });
});
