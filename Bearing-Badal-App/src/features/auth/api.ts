import { Platform } from "react-native";
import * as SecureStore from "expo-secure-store";
import type { paths } from "../api/generated";
import type {
  ApiErrorBody,
  AppConfig,
  CustomerLoginInput,
  CustomerProfile,
  SignupInput,
  VerifyEmailInput,
  ResendCodeInput,
  SetPasswordInput,
  TokenPair,
} from "./types";

const API_ORIGIN = process.env.EXPO_PUBLIC_API_URL?.replace(/\/$/, "");
const TOKEN_KEY = "bearing-badal.customer-session.v1";
const REFRESH_WINDOW_MS = 30_000;
type CustomerPath = keyof paths & string;

export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function apiUrl(path: CustomerPath) {
  if (!API_ORIGIN) {
    throw new ApiError(
      "api_not_configured",
      "The app is not connected to a service yet. Please try again later.",
      0,
    );
  }
  return `${API_ORIGIN}${path}`;
}

async function request<T>(
  path: CustomerPath,
  init: RequestInit = {},
  accessToken?: string,
): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) headers.set("Content-Type", "application/json");
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);

  let response: Response;
  try {
    response = await fetch(apiUrl(path), { ...init, headers });
  } catch {
    throw new ApiError(
      "network_error",
      "Could not reach the service. Check your connection and try again.",
      0,
    );
  }

  if (!response.ok) {
    let error: ApiErrorBody | undefined;
    try {
      error = (await response.json()) as ApiErrorBody;
    } catch {
      // Keep transport errors generic if the server did not return the API envelope.
    }
    throw new ApiError(
      error?.code ?? "request_failed",
      error?.message ?? "The request could not be completed. Please try again.",
      response.status,
    );
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

// Browsers have no OS secure storage. Development web builds keep the session in this tab's
// sessionStorage (cleared when the tab closes) so the app can be tested in a browser.
// Release web builds still refuse to store a session; phones always use SecureStore.
const devWebStorage: Storage | null =
  Platform.OS === "web" && __DEV__ && typeof sessionStorage !== "undefined"
    ? sessionStorage
    : null;

async function readSession() {
  if (devWebStorage) {
    const value = devWebStorage.getItem(TOKEN_KEY);
    if (!value) return null;
    try {
      return JSON.parse(value) as TokenPair;
    } catch {
      devWebStorage.removeItem(TOKEN_KEY);
      return null;
    }
  }
  if (Platform.OS === "web" || !(await SecureStore.isAvailableAsync())) {
    return null;
  }
  const value = await SecureStore.getItemAsync(TOKEN_KEY);
  if (!value) return null;
  try {
    return JSON.parse(value) as TokenPair;
  } catch {
    await SecureStore.deleteItemAsync(TOKEN_KEY);
    return null;
  }
}

async function writeSession(tokens: TokenPair) {
  if (devWebStorage) {
    devWebStorage.setItem(TOKEN_KEY, JSON.stringify(tokens));
    return;
  }
  if (Platform.OS === "web" || !(await SecureStore.isAvailableAsync())) {
    throw new ApiError(
      "secure_storage_unavailable",
      "Secure sign-in storage is unavailable on this device.",
      0,
    );
  }
  await SecureStore.setItemAsync(TOKEN_KEY, JSON.stringify(tokens));
}

async function deleteSession() {
  if (devWebStorage) {
    devWebStorage.removeItem(TOKEN_KEY);
    return;
  }
  if (Platform.OS !== "web" && (await SecureStore.isAvailableAsync())) {
    await SecureStore.deleteItemAsync(TOKEN_KEY);
  }
}

export async function customerLogin(
  email: string,
  password: string,
): Promise<TokenPair> {
  const body: CustomerLoginInput = { email: email.trim(), password };
  const tokens = await request<TokenPair>("/api/v1/customer/auth/login", {
    method: "POST",
    body: JSON.stringify(body),
  });
  await writeSession(tokens);
  return tokens;
}

export async function customerSignup(input: SignupInput): Promise<void> {
  await request("/api/v1/customer/auth/signup", {
    method: "POST",
    body: JSON.stringify({ ...input, email: input.email.trim() }),
  });
}

export async function verifySignup(input: VerifyEmailInput): Promise<TokenPair> {
  const tokens = await request<TokenPair>("/api/v1/customer/auth/verify-email", {
    method: "POST",
    body: JSON.stringify({ ...input, email: input.email.trim(), code: input.code.trim() }),
  });
  await writeSession(tokens);
  return tokens;
}

export async function resendSignupCode(input: ResendCodeInput): Promise<void> {
  await request("/api/v1/customer/auth/resend-code", {
    method: "POST",
    body: JSON.stringify({ email: input.email.trim() }),
  });
}

export async function customerGet<T>(path: string): Promise<T> {
  return authenticatedRequest<T>(path as CustomerPath);
}

export async function customerPost<T>(
  path: string,
  body: unknown,
  headers?: Record<string, string>,
): Promise<T> {
  const session = await validSession();
  try {
    return await request<T>(path as CustomerPath, { method: "POST", body: JSON.stringify(body), headers }, session.access_token);
  } catch (error) {
    if (!(error instanceof ApiError) || error.code !== "invalid_token") throw error;
    const refreshed = await refreshSession(session);
    return request<T>(path as CustomerPath, { method: "POST", body: JSON.stringify(body), headers }, refreshed.access_token);
  }
}

export async function setCustomerPassword(
  email: string,
  setupCode: string,
  newPassword: string,
): Promise<TokenPair> {
  const body: SetPasswordInput = {
    email: email.trim(),
    setup_code: setupCode.trim(),
    new_password: newPassword,
  };
  const tokens = await request<TokenPair>("/api/v1/customer/auth/set-password", {
    method: "POST",
    body: JSON.stringify(body),
  });
  await writeSession(tokens);
  return tokens;
}

let refreshInFlight: Promise<TokenPair> | undefined;

async function refreshSession(observed?: TokenPair): Promise<TokenPair> {
  const current = await readSession();
  if (!current) {
    throw new ApiError("invalid_session", "Please sign in again.", 401);
  }

  // Another request may already have rotated this token while this request was in flight.
  if (observed && current.refresh_token !== observed.refresh_token) return current;
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    try {
      const latest = await readSession();
      if (!latest) {
        throw new ApiError("invalid_session", "Please sign in again.", 401);
      }
      if (observed && latest.refresh_token !== observed.refresh_token) return latest;
      const next = await request<TokenPair>("/api/v1/customer/auth/refresh", {
        method: "POST",
        body: JSON.stringify({ refresh_token: latest.refresh_token }),
      });
      const stillCurrent = await readSession();
      if (stillCurrent?.refresh_token !== latest.refresh_token) {
        if (stillCurrent) return stillCurrent;
        throw new ApiError("invalid_session", "Please sign in again.", 401);
      }
      await writeSession(next);
      return next;
    } catch (error) {
      if (
        error instanceof ApiError &&
        (error.code === "invalid_session" || error.code === "account_disabled")
      ) {
        await deleteSession();
      }
      throw error;
    } finally {
      refreshInFlight = undefined;
    }
  })();

  return refreshInFlight;
}

async function validSession() {
  const current = await readSession();
  if (!current) {
    throw new ApiError("invalid_session", "Please sign in again.", 401);
  }
  if (Date.parse(current.access_expires_at) <= Date.now() + REFRESH_WINDOW_MS) {
    return refreshSession(current);
  }
  return current;
}

async function authenticatedRequest<T>(path: CustomerPath): Promise<T> {
  const session = await validSession();
  try {
    return await request<T>(path, {}, session.access_token);
  } catch (error) {
    if (!(error instanceof ApiError) || error.code !== "invalid_token") throw error;
    const refreshed = await refreshSession(session);
    try {
      return await request<T>(path, {}, refreshed.access_token);
    } catch (retryError) {
      if (
        retryError instanceof ApiError &&
        (retryError.code === "invalid_session" ||
          retryError.code === "account_disabled")
      ) {
        await deleteSession();
      }
      throw retryError;
    }
  }
}

export function getCustomerProfile() {
  return authenticatedRequest<CustomerProfile>("/api/v1/customer/me");
}

export function getAppConfig() {
  return request<AppConfig>("/api/v1/customer/app-config");
}

export async function restoreCustomerSession() {
  const current = await readSession();
  if (!current) return null;
  try {
    const profile = await getCustomerProfile();
    return { tokens: (await readSession()) ?? current, profile };
  } catch (error) {
    if (
      error instanceof ApiError &&
      (error.code === "invalid_session" || error.code === "account_disabled")
    ) {
      await deleteSession();
      return null;
    }
    // Network problems do not prove revocation; keep the saved session for retry.
    return { tokens: current, profile: null };
  }
}

export async function customerLogout() {
  try {
    await authenticatedRequest<void>("/api/v1/customer/auth/logout");
  } finally {
    await deleteSession();
  }
}

export async function clearCustomerSession() {
  await deleteSession();
}
