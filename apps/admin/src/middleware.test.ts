import { afterEach, describe, expect, it } from "vitest";
import { NextRequest } from "next/server";
import { middleware } from "./middleware";

function encodeToken(payload: Record<string, unknown>): string {
  const json = JSON.stringify(payload);
  return Buffer.from(json, "utf-8").toString("base64url");
}

describe("admin middleware", () => {
  const originalAllowlist = process.env.ADMIN_IP_ALLOWLIST;

  afterEach(() => {
    if (originalAllowlist === undefined) {
      delete process.env.ADMIN_IP_ALLOWLIST;
    } else {
      process.env.ADMIN_IP_ALLOWLIST = originalAllowlist;
    }
  });

  it("returns 404 for unauthenticated users", () => {
    const req = new NextRequest("http://localhost:3001/users");
    const res = middleware(req);
    expect(res.status).toBe(404);
  });

  it("returns 404 for regular non-admin users", () => {
    const token = encodeToken({ sub: "user_1", email: "user@example.com", role: "user" });
    const req = new NextRequest("http://localhost:3001/users", {
      headers: { cookie: `manus_session=${token}` },
    });
    const res = middleware(req);
    expect(res.status).toBe(404);
  });

  it("allows admin users and sets X-Robots-Tag", () => {
    const token = encodeToken({ sub: "admin_1", email: "ops@example.com", role: "admin" });
    const req = new NextRequest("http://localhost:3001/users", {
      headers: { cookie: `manus_admin_session=${token}` },
    });
    const res = middleware(req);
    expect(res.status).toBe(200);
    expect(res.headers.get("X-Robots-Tag")).toBe("noindex, nofollow, noarchive");
  });

  it("enforces ADMIN_IP_ALLOWLIST when configured", () => {
    process.env.ADMIN_IP_ALLOWLIST = "10.0.0.1, 10.0.0.2";
    const token = encodeToken({ sub: "admin_1", email: "ops@example.com", role: "admin" });

    const deniedReq = new NextRequest("http://localhost:3001/", {
      headers: {
        cookie: `manus_admin_session=${token}`,
        "x-forwarded-for": "192.168.1.99",
      },
    });
    expect(middleware(deniedReq).status).toBe(404);

    const allowedReq = new NextRequest("http://localhost:3001/", {
      headers: {
        cookie: `manus_admin_session=${token}`,
        "x-forwarded-for": "10.0.0.2",
      },
    });
    expect(middleware(allowedReq).status).toBe(200);
  });
});
