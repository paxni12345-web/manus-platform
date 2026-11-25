export interface TaskEvent {
  id: string | null;
  event: string;
  data: Record<string, unknown>;
  raw: string;
}

const TERMINAL_EVENTS = new Set([
  "task.completed",
  "task.failed",
  "task.cancelled",
  "done",
]);

export class SSEParser {
  private eventType = "message";
  private eventId: string | null = null;
  private dataLines: string[] = [];
  private seenIds = new Set<string>();
  lastEventId: string | null = null;

  feedLine(line: string): TaskEvent | null {
    const clean = line.endsWith("\r") ? line.slice(0, -1) : line;
    if (clean === "") {
      return this.flush();
    }
    if (clean.startsWith(":")) {
      return null;
    }
    const colonIdx = clean.indexOf(":");
    const field = colonIdx === -1 ? clean : clean.slice(0, colonIdx);
    let value = colonIdx === -1 ? "" : clean.slice(colonIdx + 1);
    if (value.startsWith(" ")) {
      value = value.slice(1);
    }

    if (field === "event") {
      this.eventType = value || "message";
    } else if (field === "id") {
      this.eventId = value;
    } else if (field === "data") {
      this.dataLines.push(value);
    }
    return null;
  }

  flush(): TaskEvent | null {
    if (this.dataLines.length === 0 && this.eventId === null) {
      this.eventType = "message";
      return null;
    }

    const rawData = this.dataLines.join("\n");
    const eventType = this.eventType;
    const eventId = this.eventId;

    this.eventType = "message";
    this.eventId = null;
    this.dataLines = [];

    if (eventId !== null) {
      this.lastEventId = eventId;
      if (this.seenIds.has(eventId)) {
        return null;
      }
      this.seenIds.add(eventId);
    }

    let parsed: Record<string, unknown> = {};
    if (rawData.length > 0) {
      try {
        const val: unknown = JSON.parse(rawData);
        parsed =
          typeof val === "object" && val !== null && !Array.isArray(val)
            ? (val as Record<string, unknown>)
            : { value: val };
      } catch {
        parsed = { text: rawData };
      }
    }

    return {
      id: eventId,
      event: eventType,
      data: parsed,
      raw: rawData,
    };
  }
}

export interface SSEStreamOptions {
  headers?: Record<string, string>;
  lastEventId?: string | null;
  maxReconnects?: number;
  reconnectDelayMs?: number;
  fetchImpl?: typeof fetch;
  sleepFn?: (ms: number) => Promise<void>;
  signal?: AbortSignal;
}

function defaultSleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export async function* streamSSE(
  url: string,
  options: SSEStreamOptions = {},
): AsyncIterableIterator<TaskEvent> {
  const fetchImpl = options.fetchImpl ?? fetch;
  const sleepFn = options.sleepFn ?? defaultSleep;
  const maxReconnects = options.maxReconnects ?? 5;
  const reconnectDelayMs = options.reconnectDelayMs ?? 500;

  const parser = new SSEParser();
  if (options.lastEventId) {
    parser.lastEventId = options.lastEventId;
  }

  let attempts = 0;
  while (true) {
    const reqHeaders = new Headers(options.headers);
    if (!reqHeaders.has("Accept")) {
      reqHeaders.set("Accept", "text/event-stream");
    }
    if (parser.lastEventId !== null) {
      reqHeaders.set("Last-Event-ID", parser.lastEventId);
    }

    try {
      const response = await fetchImpl(url, {
        method: "GET",
        headers: reqHeaders,
        signal: options.signal,
      });
      if (!response.ok || !response.body) {
        throw new Error(`SSE connection failed with status ${response.status}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) {
          break;
        }
        buffer += decoder.decode(value, { stream: true });
        let nlIdx = buffer.indexOf("\n");
        while (nlIdx !== -1) {
          const line = buffer.slice(0, nlIdx);
          buffer = buffer.slice(nlIdx + 1);
          const ev = parser.feedLine(line);
          if (ev !== null) {
            yield ev;
            if (TERMINAL_EVENTS.has(ev.event)) {
              return;
            }
          }
          nlIdx = buffer.indexOf("\n");
        }
      }

      if (buffer.length > 0) {
        const ev = parser.feedLine(buffer);
        if (ev !== null) {
          yield ev;
          if (TERMINAL_EVENTS.has(ev.event)) {
            return;
          }
        }
      }
      const tail = parser.flush();
      if (tail !== null) {
        yield tail;
      }
      return;
    } catch (err) {
      if (options.signal?.aborted) {
        throw err;
      }
      attempts += 1;
      if (attempts > maxReconnects) {
        throw err;
      }
      await sleepFn(reconnectDelayMs * attempts);
    }
  }
}
