import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";
import { AppState } from "react-native";
import Constants from "expo-constants";
import {
  ApiError,
  clearCustomerSession,
  customerLogin,
  customerSignup,
  verifySignup,
  resendSignupCode,
  customerLogout,
  getCustomerProfile,
  getAppConfig,
  restoreCustomerSession,
  setCustomerPassword,
  setSessionInvalidatedHandler,
} from "./api";
import type { CustomerProfile } from "./types";

type AuthState = {
  ready: boolean;
  hasSession: boolean;
  profile: CustomerProfile | null;
  updateRequired: boolean;
  minimumVersion: string | null;
  accessPaused: boolean;
  accessCheckError: string;
  accessMessage: string;
  recheckAccess: () => Promise<void>;
  refreshProfile: () => Promise<boolean>;
  clearAccessMessage: () => void;
  signIn: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string, phone: string) => Promise<void>;
  verifySignup: (email: string, code: string, password: string) => Promise<void>;
  resendSignupCode: (email: string) => Promise<void>;
  activate: (
    email: string,
    setupCode: string,
    password: string,
  ) => Promise<void>;
  signOut: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: PropsWithChildren) {
  const [ready, setReady] = useState(false);
  const [hasSession, setHasSession] = useState(false);
  const [profile, setProfile] = useState<CustomerProfile | null>(null);
  const [updateRequired, setUpdateRequired] = useState(false);
  const [minimumVersion, setMinimumVersion] = useState<string | null>(null);
  const [accessPaused, setAccessPaused] = useState(false);
  const [accessCheckError, setAccessCheckError] = useState("");
  const [accessMessage, setAccessMessage] = useState("");
  const accessCheckInFlight = useRef(false);

  useEffect(() => {
    setSessionInvalidatedHandler((reason) => {
      setHasSession(false);
      setProfile(null);
      setAccessPaused(false);
      setAccessCheckError("");
      setAccessMessage(
        reason === "account_disabled"
          ? "This account is currently disabled. Please contact Bearing Badal."
          : reason === "trial_expired"
            ? "Your five-day access window has ended. Once an administrator approves your account, sign in again."
            : "Your session has ended. Please sign in again.",
      );
    });
    return () => setSessionInvalidatedHandler(null);
  }, []);

  useEffect(() => {
    let active = true;
    void getAppConfig()
      .then(({ min_mobile_version }) => {
        if (!active) return;
        setMinimumVersion(min_mobile_version);
        const currentVersion = Constants.expoConfig?.version;
        if (!min_mobile_version || !currentVersion) return;
        const current = currentVersion.split(".").map(Number);
        const minimum = min_mobile_version.split(".").map(Number);
        if (![...current, ...minimum].every(Number.isFinite)) return;
        for (let index = 0; index < Math.max(current.length, minimum.length); index++) {
          const difference = (current[index] ?? 0) - (minimum[index] ?? 0);
          if (difference !== 0) {
            setUpdateRequired(difference < 0);
            return;
          }
        }
        setUpdateRequired(false);
      })
      .catch(() => {
        // A network failure must not be mistaken for a forced update.
      });
    void restoreCustomerSession()
      .then((restored) => {
        if (!active) return;
        setHasSession(!!restored);
        setProfile(restored?.profile ?? null);
      })
      .catch(() => {
        if (active) {
          setHasSession(false);
          setProfile(null);
        }
      })
      .finally(() => {
        if (active) setReady(true);
      });
    return () => {
      active = false;
    };
  }, []);

  const finishSignIn = useCallback(async () => {
    setHasSession(true);
    setAccessMessage("");
    try {
      setProfile(await getCustomerProfile());
    } catch (error) {
      if (
        error instanceof ApiError &&
        (error.code === "invalid_session" || error.code === "account_disabled")
      ) {
        await clearCustomerSession();
        setHasSession(false);
        throw error;
      }
      // The issued session is saved; a transient profile failure can be retried in-app.
      setProfile(null);
    }
    setReady(true);
  }, []);

  const recheckAccess = useCallback(async () => {
    if (!hasSession || accessCheckInFlight.current) return;
    accessCheckInFlight.current = true;
    setAccessPaused(true);
    setAccessCheckError("");
    try {
      setProfile(await getCustomerProfile());
      setAccessPaused(false);
    } catch (error) {
      if (error instanceof ApiError && ["invalid_session", "trial_expired", "account_disabled"].includes(error.code)) {
        await clearCustomerSession();
        setHasSession(false);
        setProfile(null);
        setAccessPaused(false);
        setAccessMessage(error.code === "account_disabled" ? "This account is currently disabled. Please contact Bearing Badal." : "Your access window has ended. Once an administrator approves your account, sign in again.");
        return;
      }
      // Keep private screens covered until the server can confirm whether approval was granted.
      setAccessCheckError("We couldn't confirm your account access. Check your connection and try again.");
    } finally {
      accessCheckInFlight.current = false;
    }
  }, [hasSession]);

  useEffect(() => {
    if (!hasSession || profile?.access_status !== "trial" || !profile.trial_ends_at) return;
    const expiry = Date.parse(profile.trial_ends_at);
    if (!Number.isFinite(expiry)) return;
    const checkIfDue = () => {
      if (Date.now() >= expiry) void recheckAccess();
    };
    const remaining = expiry - Date.now();
    const timer = remaining > 0 ? setTimeout(checkIfDue, remaining + 100) : undefined;
    const subscription = AppState.addEventListener("change", (state) => {
      if (state === "active") checkIfDue();
    });
    if (remaining <= 0 && AppState.currentState === "active") checkIfDue();
    return () => {
      if (timer) clearTimeout(timer);
      subscription.remove();
    };
  }, [hasSession, profile?.access_status, profile?.trial_ends_at, recheckAccess]);

  const signIn = useCallback(
    async (email: string, password: string) => {
      await customerLogin(email, password);
      await finishSignIn();
    },
    [finishSignIn],
  );

  const signup = useCallback(async (email: string, password: string, phone: string) => {
    await customerSignup({ email, password, phone });
  }, []);

  const verify = useCallback(async (email: string, code: string, password: string) => {
    await verifySignup({ email, code, password });
    await finishSignIn();
  }, [finishSignIn]);

  const resendCode = useCallback(async (email: string) => {
    await resendSignupCode({ email });
  }, []);

  const activate = useCallback(
    async (email: string, setupCode: string, password: string) => {
      await setCustomerPassword(email, setupCode, password);
      await finishSignIn();
    },
    [finishSignIn],
  );

  const refreshProfile = useCallback(async () => {
    try {
      setProfile(await getCustomerProfile());
      return true;
    } catch {
      return false;
    }
  }, []);

  const signOut = useCallback(async () => {
    try {
      await customerLogout();
    } finally {
      setHasSession(false);
      setProfile(null);
      setAccessPaused(false);
      // Ensure stale local state is removed even if the API request failed.
      await clearCustomerSession();
    }
  }, []);

  const value = useMemo(
    () => ({ ready, hasSession, profile, updateRequired, minimumVersion, accessPaused, accessCheckError, accessMessage, recheckAccess, refreshProfile, clearAccessMessage: () => setAccessMessage(""), signIn, signup, verifySignup: verify, resendSignupCode: resendCode, activate, signOut }),
    [ready, hasSession, profile, updateRequired, minimumVersion, accessPaused, accessCheckError, accessMessage, recheckAccess, refreshProfile, signIn, signup, verify, resendCode, activate, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("AuthProvider is required.");
  return context;
}
