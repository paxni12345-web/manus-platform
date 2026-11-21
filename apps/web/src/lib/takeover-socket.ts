/**
 * Rate-limited WebSocket takeover frame/input client.
 *
 * Purpose: Manage live browser takeover WebSocket connection, receive frames,
 * and throttle high-frequency pointer/keyboard events safely.
 */

export type TakeoverInputEvent =
  | { readonly type: "mousemove"; readonly x: number; readonly y: number }
  | { readonly type: "click"; readonly x: number; readonly y: number; readonly button?: "left" | "right" | "middle" }
  | { readonly type: "keydown"; readonly key: string }
  | { readonly type: "keyup"; readonly key: string }
  | { readonly type: "scroll"; readonly deltaX: number; readonly deltaY: number };

export interface TakeoverFrameMessage {
  readonly type: "frame";
  readonly data: string;
  readonly width?: number;
  readonly height?: number;
  readonly ts?: number;
}

export interface TakeoverSocketOptions {
  readonly url: string;
  readonly minIntervalMs?: number;
  readonly WebSocketImpl?: typeof WebSocket;
  readonly onFrame?: (frame: TakeoverFrameMessage) => void;
  readonly onStatusChange?: (connected: boolean) => void;
  readonly onError?: (err: Event | Error) => void;
}

export class TakeoverSocketClient {
  private ws: WebSocket | null = null;
  private lastInputAt = 0;
  private readonly minIntervalMs: number;
  private readonly options: TakeoverSocketOptions;

  constructor(options: TakeoverSocketOptions) {
    this.options = options;
    this.minIntervalMs = options.minIntervalMs ?? 16;
  }

  connect(): void {
    if (this.ws) return;
    const WsCtor = this.options.WebSocketImpl ?? globalThis.WebSocket;
    if (!WsCtor) {
      this.options.onError?.(new Error("WebSocket is not available"));
      return;
    }
    const socket = new WsCtor(this.options.url);
    this.ws = socket;

    socket.onopen = () => {
      this.options.onStatusChange?.(true);
    };
    socket.onclose = () => {
      this.ws = null;
      this.options.onStatusChange?.(false);
    };
    socket.onerror = (evt) => {
      this.options.onError?.(evt);
    };
    socket.onmessage = (evt) => {
      try {
        const parsed = JSON.parse(String(evt.data)) as Partial<TakeoverFrameMessage>;
        if (parsed.type === "frame" && typeof parsed.data === "string") {
          this.options.onFrame?.(parsed as TakeoverFrameMessage);
        }
      } catch {
        // Ignore malformed non-JSON frames.
      }
    };
  }

  disconnect(): void {
    if (!this.ws) return;
    this.ws.close();
    this.ws = null;
    this.options.onStatusChange?.(false);
  }

  isConnected(): boolean {
    return this.ws !== null && this.ws.readyState === 1;
  }

  sendInput(input: TakeoverInputEvent, nowMs: number = Date.now()): boolean {
    if (!this.isConnected() || !this.ws) return false;
    if (input.type === "mousemove" && nowMs - this.lastInputAt < this.minIntervalMs) {
      return false;
    }
    this.lastInputAt = nowMs;
    this.ws.send(JSON.stringify(input));
    return true;
  }
}
