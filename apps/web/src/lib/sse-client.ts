/**
 * Low-level Server-Sent Events (SSE) fetch stream client and incremental frame parser.
 *
 * Purpose: Connect to GET /v1/tasks/{id}/events with custom auth/Last-Event-ID headers,
 * parse chunk-split SSE frames according to WHATWG EventSource rules, and validate event envelopes.
 */

import { EVENT_TYPES, type AnyEvent, type EventType } from "@agent/contracts";
import { z } from "zod";

export interface RawSseFrame {
  readonly id: string | null;
  readonly event: string;
  readonly data: string;
  readonly retry: number | null;
}

export interface ParsedSseEvent {
  readonly id: string | null;
  readonly event: EventType | string;
  readonly data: AnyEvent;
  readonly retry: number | null;
}

export interface SseConnectOptions {
  readonly headers?: Record<string, string>;
  readonly accessToken?: string | null;
  readonly lastEventId?: string | number | null;
  readonly credentials?: RequestCredentials;
  readonly signal?: AbortSignal;
  readonly fetchImpl?: typeof fetch;
  readonly onMalformedFrame?: (frame: RawSseFrame, error: unknown) => void;
}

export class SseHttpError extends Error {
  readonly status: number;
  readonly body: string;

  constructor(status: number, body: string) {
    super(`SSE stream request failed with HTTP ${status}`);
    this.name = "SseHttpError";
    this.status = status;
    this.body = body;
  }
}

const VALID_EVENT_TYPES = new Set<string>(EVENT_TYPES);

const EventEnvelopeSchema = z.object({
  id: z.string().min(1),
  task_id: z.string().min(1),
  seq: z.number().int().min(1),
  type: z.string().refine((val) => VALID_EVENT_TYPES.has(val), {
    message: "Unknown SSE event type",
  }),
  ts: z.string().min(1),
  payload: z.record(z.string(), z.unknown()),
});

/** Stateful incremental SSE frame parser resilient to arbitrary chunk/UTF-8/CRLF splits. */
export class SseFrameParser {
  private buffer = "";
  private pendingCr = false;
  private currentEvent = "";
  private currentDataLines: string[] = [];
  private lastEventId: string | null = null;
  private pendingRetry: number | null = null;

  /** Reset internal line and event field buffers (preserves lastEventId unless clearId is true). */
  reset(clearId = false): void {
    this.buffer = "";
    this.pendingCr = false;
    this.currentEvent = "";
    this.currentDataLines = [];
    this.pendingRetry = null;
    if (clearId) {
      this.lastEventId = null;
    }
  }

  /** Feed a decoded text chunk and return all complete SSE frames dispatched by blank lines. */
  feed(chunk: string): RawSseFrame[] {
    let text = chunk;
    if (this.pendingCr) {
      this.pendingCr = false;
      text = text.startsWith("\n") ? text.slice(1) : text;
    }
    if (text.endsWith("\r")) {
      this.pendingCr = true;
    }

    const combined = this.buffer + text;
    const frames: RawSseFrame[] = [];
    let lineStart = 0;

    for (let i = 0; i < combined.length; i += 1) {
      const ch = combined[i];
      if (ch !== "\n" && ch !== "\r") {
        continue;
      }
      const line = combined.slice(lineStart, i);
      if (ch === "\r" && combined[i + 1] === "\n") {
        i += 1;
      }
      lineStart = i + 1;
      const dispatched = this.processLine(line);
      if (dispatched) {
        frames.push(dispatched);
      }
    }

    this.buffer = combined.slice(lineStart);
    return frames;
  }

  private processLine(line: string): RawSseFrame | null {
    if (line === "") return this.dispatch();
    if (line.startsWith(":")) return null;
    const colonIdx = line.indexOf(":");
    const field = colonIdx === -1 ? line : line.slice(0, colonIdx);
    const rawValue = colonIdx === -1 ? "" : line.slice(colonIdx + 1);
    const value = rawValue.startsWith(" ") ? rawValue.slice(1) : rawValue;

    if (field === "event") {
      this.currentEvent = value;
    } else if (field === "data") {
      this.currentDataLines.push(value);
    } else if (field === "id" && !value.includes("\0")) {
      this.lastEventId = value;
    } else if (field === "retry" && /^\d+$/.test(value)) {
      this.pendingRetry = Number.parseInt(value, 10);
    }
    return null;
  }

  private dispatch(): RawSseFrame | null {
    const event = this.currentEvent || "message";
    const retry = this.pendingRetry;
    this.currentEvent = "";
    this.pendingRetry = null;
    if (this.currentDataLines.length === 0) return null;
    const data = this.currentDataLines.join("\n");
    this.currentDataLines = [];
    return { id: this.lastEventId, event, data, retry };
  }
}

/** Parse and validate a raw SSE frame into a typed AnyEvent envelope. */
export function parseSseFrame(frame: RawSseFrame): ParsedSseEvent {
  const parsedJson: unknown = JSON.parse(frame.data);
  const envelope = EventEnvelopeSchema.parse(parsedJson);
  const typedEvent = envelope as unknown as AnyEvent;
  return {
    id: frame.id ?? String(envelope.seq),
    event: frame.event === "message" ? typedEvent.type : frame.event,
    data: typedEvent,
    retry: frame.retry,
  };
}

function safeParseFrame(
  frame: RawSseFrame,
  onMalformedFrame?: (frame: RawSseFrame, error: unknown) => void,
): ParsedSseEvent | null {
  try {
    return parseSseFrame(frame);
  } catch (err) {
    if (onMalformedFrame) {
      onMalformedFrame(frame, err);
      return null;
    }
    throw err;
  }
}

/** Open an SSE connection via fetch and yield parsed typed events incrementally. */
export async function* streamSseEvents(
  url: string,
  options: SseConnectOptions = {},
): AsyncGenerator<ParsedSseEvent, void, void> {
  const fetchFn = options.fetchImpl ?? fetch;
  const headers = new Headers(options.headers);
  headers.set("Accept", "text/event-stream");
  headers.set("Cache-Control", "no-cache");
  if (options.accessToken) headers.set("Authorization", `Bearer ${options.accessToken}`);
  if (options.lastEventId !== undefined && options.lastEventId !== null) {
    headers.set("Last-Event-ID", String(options.lastEventId));
  }

  const response = await fetchFn(url, {
    method: "GET",
    headers,
    credentials: options.credentials ?? "include",
    signal: options.signal,
  });
  if (!response.ok) {
    throw new SseHttpError(response.status, await response.text().catch(() => ""));
  }
  if (!response.body) throw new Error("SSE response body is empty");

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  const parser = new SseFrameParser();

  try {
    while (true) {
      const { value, done } = await reader.read();
      const text = done ? decoder.decode() : decoder.decode(value, { stream: true });
      if (text) {
        for (const frame of parser.feed(text)) {
          const parsed = safeParseFrame(frame, options.onMalformedFrame);
          if (parsed) yield parsed;
        }
      }
      if (done) break;
    }
  } finally {
    await reader.cancel().catch(() => undefined);
  }
}
