import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";
import { Platform } from "react-native";
import Constants from "expo-constants";
import { demoEnabled } from "@/features/demo/provider";
import {
  ApiError,
  clearCustomerSession,
  customerLogin,
  customerLogout,
  getCustomerProfile,
  getAppConfig,
  restoreCustomerSession,
  setCustomerPassword,
} from "./api";
import type { CustomerProfile } from "./types";

type AuthState = {
  ready: boolean;
  hasSession: boolean;
  profile: CustomerProfile | null;
  updateRequired: boolean;
  minimumVersion: string | null;
  signIn: (username: string, password: string) => Promise<void>;
  activate: (
    username: string,
    setupCode: string,
    password: string,
  ) => Promise<void>;
  signOut: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: PropsWithChildren) {
  const [ready, setReady] = useState(Platform.OS === "web" || demoEnabled);
  const [hasSession, setHasSession] = useState(false);
  const [profile, setProfile] = useState<CustomerProfile | null>(null);
  const [updateRequired, setUpdateRequired] = useState(false);
  const [minimumVersion, setMinimumVersion] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    // The browser preview uses isolated fixtures and does not restore live credentials.
    if (Platform.OS === "web" || demoEnabled) {
      return () => {
        active = false;
      };
    }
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

  const signIn = useCallback(
    async (username: string, password: string) => {
      await customerLogin(username, password);
      await finishSignIn();
    },
    [finishSignIn],
  );

  const activate = useCallback(
    async (username: string, setupCode: string, password: string) => {
      await setCustomerPassword(username, setupCode, password);
      await finishSignIn();
    },
    [finishSignIn],
  );

  const signOut = useCallback(async () => {
    try {
      await customerLogout();
    } finally {
      setHasSession(false);
      setProfile(null);
      // Ensure stale local state is removed even if the API request failed.
      await clearCustomerSession();
    }
  }, []);

  const value = useMemo(
    () => ({ ready, hasSession, profile, updateRequired, minimumVersion, signIn, activate, signOut }),
    [ready, hasSession, profile, updateRequired, minimumVersion, signIn, activate, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("AuthProvider is required.");
  return context;
}
