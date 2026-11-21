/**
 * Consent-gated product analytics emitter.
 *
 * Purpose: Emit non-PII product analytics events only when explicit opt-in consent is granted.
 */

export interface AnalyticsEvent {
  readonly event: string;
  readonly properties?: Readonly<Record<string, unknown>>;
  readonly timestamp: string;
}

export interface AnalyticsOptions {
  readonly consentGranted?: boolean;
  readonly transport?: (payload: AnalyticsEvent) => void;
}

const PII_KEYS = new Set(["email", "phone", "password", "token", "secret", "authorization"]);

function sanitizeProperties(
  props?: Readonly<Record<string, unknown>>,
): Readonly<Record<string, unknown>> | undefined {
  if (!props) return undefined;
  const clean: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(props)) {
    if (!PII_KEYS.has(key.toLowerCase())) {
      clean[key] = value;
    }
  }
  return clean;
}

let globalConsent = false;
let defaultTransport: (payload: AnalyticsEvent) => void = () => {};

/** Configure global analytics opt-in consent and transport. */
export function configureAnalytics(config: {
  consentGranted?: boolean;
  transport?: (payload: AnalyticsEvent) => void;
}): void {
  if (config.consentGranted !== undefined) {
    globalConsent = config.consentGranted;
  }
  if (config.transport) {
    defaultTransport = config.transport;
  }
}

/** Reset analytics configuration (primarily for tests). */
export function resetAnalytics(): void {
  globalConsent = false;
  defaultTransport = () => {};
}

/** Emit a product analytics event if and only if opt-in consent is granted. */
export function trackEvent(
  event: string,
  properties?: Readonly<Record<string, unknown>>,
  options?: AnalyticsOptions,
): boolean {
  const consented = options?.consentGranted ?? globalConsent;
  if (!consented || !event.trim()) {
    return false;
  }
  const payload: AnalyticsEvent = {
    event: event.trim(),
    properties: sanitizeProperties(properties),
    timestamp: new Date().toISOString(),
  };
  const send = options?.transport ?? defaultTransport;
  send(payload);
  return true;
}
