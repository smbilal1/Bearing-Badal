import "server-only";
import {
  createCipheriv,
  createDecipheriv,
  createHash,
  randomBytes,
} from "node:crypto";
import { NextRequest, NextResponse } from "next/server";
import type { Tokens } from "./types";

const cookieName = "bearing_admin_session";
const rotations = new Map<
  string,
  { until: number; promise: Promise<Tokens> }
>();
const noStore = { "Cache-Control": "no-store, private" };

class PortalError extends Error {
  constructor(
    public status: number,
    message: string,
    public code = "portal_error",
  ) {
    super(message);
  }
}
function key() {
  const secret = process.env.ADMIN_SESSION_SECRET;
  if (!secret || !/^[a-f0-9]{64}$/i.test(secret))
    throw new PortalError(
      503,
      "Configure ADMIN_SESSION_SECRET in the portal's .env.local.",
    );
  return Buffer.from(secret, "hex");
}
function seal(tokens: Tokens) {
  const iv = randomBytes(12);
  const cipher = createCipheriv("aes-256-gcm", key(), iv);
  const encrypted = Buffer.concat([
    cipher.update(JSON.stringify(tokens), "utf8"),
    cipher.final(),
  ]);
  return Buffer.concat([iv, cipher.getAuthTag(), encrypted]).toString(
    "base64url",
  );
}
function unseal(request: NextRequest): Tokens | null {
  const value = request.cookies.get(cookieName)?.value;
  if (!value || value.length > 4000) return null;
  try {
    const data = Buffer.from(value, "base64url");
    const decipher = createDecipheriv(
      "aes-256-gcm",
      key(),
      data.subarray(0, 12),
    );
    decipher.setAuthTag(data.subarray(12, 28));
    const tokens = JSON.parse(
      Buffer.concat([
        decipher.update(data.subarray(28)),
        decipher.final(),
      ]).toString("utf8"),
    ) as Tokens;
    return typeof tokens.access_token === "string" &&
      typeof tokens.refresh_token === "string" &&
      Date.parse(tokens.refresh_expires_at) > Date.now()
      ? tokens
      : null;
  } catch {
    return null;
  }
}
function setSession(response: NextResponse, tokens: Tokens | null) {
  response.cookies.set(cookieName, tokens ? seal(tokens) : "", {
    httpOnly: true,
    sameSite: "strict",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: tokens
      ? Math.max(
          0,
          Math.floor(
            (Date.parse(tokens.refresh_expires_at) - Date.now()) / 1000,
          ),
        )
      : 0,
  });
  return response;
}
function upstream(path: string, init: RequestInit = {}) {
  const base = new URL(process.env.BACKEND_URL ?? "http://127.0.0.1:8000");
  if (
    !["http:", "https:"].includes(base.protocol) ||
    base.username ||
    base.password ||
    base.pathname !== "/" ||
    base.search ||
    base.hash
  )
    throw new PortalError(503, "BACKEND_URL must be a valid API origin.");
  return fetch(new URL(`/api/v1/admin/${path}`, base), {
    ...init,
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(20000),
  });
}
async function rotate(tokens: Tokens) {
  const hash = createHash("sha256").update(tokens.refresh_token).digest("hex");
  for (const [id, item] of rotations)
    if (item.until < Date.now()) rotations.delete(id);
  const previous = rotations.get(hash);
  if (previous) return previous.promise;
  const promise = (async () => {
    const response = await upstream("auth/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: tokens.refresh_token }),
    });
    if (!response.ok)
      throw new PortalError(
        401,
        "Your session ended. Please sign in again.",
        "session_expired",
      );
    return (await response.json()) as Tokens;
  })();
  // Retain completed rotations briefly for concurrent requests carrying the old cookie.
  rotations.set(hash, { until: Date.now() + 30000, promise });
  return promise;
}

const id = "[0-9a-fA-F-]{36}";
function allowed(path: string, method: string) {
  if (
    ["GET", "POST"].includes(method) &&
    /^(customers|brands|suppliers|bearings|options|imports)$/.test(path)
  )
    return true;
  if (method === "GET" && /^(quotes|me|app-config|overview)$/.test(path))
    return true;
  // Data entry form: one stock-list row (creates or updates an option).
  if (method === "POST" && path === "catalog-entries") return true;
  // Settings > Change password (the backend checks the current password).
  if (method === "POST" && path === "auth/change-password") return true;
  if (method === "PUT" && path === "app-config") return true;
  if (
    ["GET", "PATCH"].includes(method) &&
    new RegExp(`^(customers|brands|suppliers|bearings|options)/${id}$`).test(
      path,
    )
  )
    return true;
  if (method === "GET" && new RegExp(`^(quotes|imports)/${id}$`).test(path))
    return true;
  if (method === "PATCH" && new RegExp(`^options/${id}/stock$`).test(path))
    return true;
  if (
    method === "POST" &&
    new RegExp(
      `^customers/${id}/(approve|activate|deactivate|reset-credential|revoke-sessions)$`,
    ).test(path)
  )
    return true;
  if (
    ["GET", "POST"].includes(method) &&
    new RegExp(`^customers/${id}/phones$`).test(path)
  )
    return true;
  if (
    method === "POST" &&
    new RegExp(`^customers/${id}/phones/${id}/deactivate$`).test(path)
  )
    return true;
  if (method === "POST" && new RegExp(`^suppliers/${id}/emails$`).test(path))
    return true;
  if (
    method === "PATCH" &&
    new RegExp(`^suppliers/${id}/emails/${id}$`).test(path)
  )
    return true;
  if (method === "GET" && new RegExp(`^quotes/${id}/emails$`).test(path))
    return true;
  return (
    method === "POST" &&
    (new RegExp(`^quotes/${id}/status$`).test(path) ||
      new RegExp(`^imports/${id}/(apply|revert)$`).test(path))
  );
}

/** Signed-out auth calls and the only body fields passed on to the backend. */
const PUBLIC_AUTH: Record<string, string[]> = {
  "auth/forgot-password": ["email"],
  "auth/reset-password": ["token", "new_password"],
};

export async function handle(request: NextRequest, segments: string[]) {
  let logout = false;
  try {
    if (!["GET", "HEAD"].includes(request.method)) {
      const expectedOrigin = process.env.APP_ORIGIN ?? request.nextUrl.origin;
      if (
        request.headers.get("origin") !== expectedOrigin ||
        request.headers.get("x-admin-request") !== "1"
      )
        throw new PortalError(
          403,
          "This request did not come from the admin portal.",
          "invalid_origin",
        );
    }
    const path = segments.join("/");
    const publicFields = Object.hasOwn(PUBLIC_AUTH, path)
      ? PUBLIC_AUTH[path]
      : undefined;
    if (publicFields && request.method === "POST") {
      // Forgot / reset password: signed out, so no session cookie is read or set.
      if (Number(request.headers.get("content-length") ?? 0) > 10000)
        throw new PortalError(413, "This request is too large.");
      const body = (await request.json()) as Record<string, unknown>;
      const forwarded: Record<string, string> = {};
      for (const field of publicFields) {
        const value = body[field];
        if (typeof value !== "string" || value.length > 1024)
          throw new PortalError(422, "Fill in every field.");
        forwarded[field] = value;
      }
      // nginx sets X-Real-IP; pass it on so the backend's per-IP limit counts the visitor,
      // not this portal server (the backend trusts forwarded headers from localhost only).
      const clientIp = request.headers.get("x-real-ip");
      const response = await upstream(path, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(clientIp && /^[0-9a-fA-F:.]{3,45}$/.test(clientIp)
            ? { "X-Forwarded-For": clientIp }
            : {}),
        },
        body: JSON.stringify(forwarded),
      });
      return new NextResponse(
        response.status === 204 ? null : await response.text(),
        {
          status: response.status,
          headers: { ...noStore, "Content-Type": "application/json" },
        },
      );
    }
    if (path === "auth/login" && request.method === "POST") {
      key();
      if (Number(request.headers.get("content-length") ?? 0) > 10000)
        throw new PortalError(413, "Login request is too large.");
      const body = (await request.json()) as Record<string, unknown>;
      if (
        typeof body.email !== "string" ||
        typeof body.password !== "string" ||
        body.email.length > 254 ||
        body.password.length > 1024
      )
        throw new PortalError(422, "Enter your email and password.");
      const response = await upstream("auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: body.email, password: body.password }),
      });
      if (!response.ok)
        return new NextResponse(await response.text(), {
          status: response.status,
          headers: { ...noStore, "Content-Type": "application/json" },
        });
      const tokens = (await response.json()) as Tokens;
      const profile = await upstream("me", {
        headers: { Authorization: `Bearer ${tokens.access_token}` },
      });
      if (!profile.ok)
        throw new PortalError(401, "Could not verify this admin account.");
      return setSession(
        NextResponse.json(await profile.json(), { headers: noStore }),
        tokens,
      );
    }
    logout = path === "auth/logout" && request.method === "POST";
    const stored = unseal(request);
    if (!stored)
      throw new PortalError(
        401,
        "Please sign in to the admin portal.",
        "session_expired",
      );
    let tokens: Tokens = stored;
    const original = tokens;
    if (Date.parse(tokens.access_expires_at) <= Date.now() + 10000)
      tokens = await rotate(tokens);
    const target =
      path === "auth/session" && request.method === "GET"
        ? "me"
        : logout
          ? "auth/logout"
          : segments[0] === "admin"
            ? segments.slice(1).join("/")
            : "";
    if (!target || (!logout && !allowed(target, request.method)))
      throw new PortalError(404, "This admin operation is unavailable.");
    let body: ArrayBuffer | undefined;
    if (!["GET", "HEAD"].includes(request.method)) {
      const max = target === "imports" ? 10 * 1024 * 1024 + 65536 : 128 * 1024;
      if (Number(request.headers.get("content-length") ?? 0) > max)
        throw new PortalError(413, "This upload is too large.");
      body = await request.arrayBuffer();
      if (body.byteLength > max)
        throw new PortalError(413, "This upload is too large.");
    }
    const send = () =>
      upstream(`${target}${request.nextUrl.search}`, {
        method: request.method,
        headers: {
          Authorization: `Bearer ${tokens.access_token}`,
          ...(request.headers.get("content-type")
            ? { "Content-Type": request.headers.get("content-type")! }
            : {}),
        },
        body,
      });
    let response = await send();
    if (response.status === 401 && tokens === original) {
      tokens = await rotate(tokens);
      response = await send();
    }
    const result = new NextResponse(
      response.status === 204 ? null : await response.text(),
      {
        status: response.status,
        headers: { ...noStore, "Content-Type": "application/json" },
      },
    );
    if (logout || response.status === 401) return setSession(result, null);
    return tokens !== original ? setSession(result, tokens) : result;
  } catch (error) {
    const known = error instanceof PortalError;
    const response = NextResponse.json(
      {
        code: known ? error.code : "service_unavailable",
        message: known
          ? error.message
          : "Could not reach the backend. Check BACKEND_URL and that the API is running.",
      },
      { status: known ? error.status : 502, headers: noStore },
    );
    return logout || (known && error.status === 401)
      ? setSession(response, null)
      : response;
  }
}
