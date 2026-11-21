import { describe, expect, it, vi } from "vitest";
import { TakeoverSocketClient } from "./takeover-socket";

class MockWebSocket {
  static instances: MockWebSocket[] = [];
  readyState = 1;
  sent: string[] = [];
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: ((e: Event) => void) | null = null;
  onmessage: ((e: MessageEvent) => void) | null = null;
  close = vi.fn(() => {
    this.readyState = 3;
    this.onclose?.();
  });
  send = vi.fn((data: string) => {
    this.sent.push(data);
  });
  constructor(public url: string) {
    MockWebSocket.instances.push(this);
  }
}

describe("TakeoverSocketClient", () => {
  it("connects, receives frames, and rate-limits mousemove input", () => {
    MockWebSocket.instances = [];
    const onFrame = vi.fn();
    const onStatusChange = vi.fn();
    const client = new TakeoverSocketClient({
      url: "wss://example.test/takeover",
      minIntervalMs: 50,
      WebSocketImpl: MockWebSocket as unknown as typeof WebSocket,
      onFrame,
      onStatusChange,
    });

    client.connect();
    const ws = MockWebSocket.instances[0]!;
    ws.onopen?.();
    expect(onStatusChange).toHaveBeenCalledWith(true);

    ws.onmessage?.({ data: JSON.stringify({ type: "frame", data: "base64img" }) } as MessageEvent);
    expect(onFrame).toHaveBeenCalledWith({ type: "frame", data: "base64img" });

    expect(client.sendInput({ type: "mousemove", x: 10, y: 20 }, 1000)).toBe(true);
    expect(client.sendInput({ type: "mousemove", x: 15, y: 25 }, 1010)).toBe(false);
    expect(client.sendInput({ type: "mousemove", x: 20, y: 30 }, 1060)).toBe(true);
    expect(client.sendInput({ type: "click", x: 20, y: 30 }, 1065)).toBe(true);

    client.disconnect();
    expect(ws.close).toHaveBeenCalledTimes(1);
  });
});
