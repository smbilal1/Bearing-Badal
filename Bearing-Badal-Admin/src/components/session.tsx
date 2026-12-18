"use client";
import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import type { Admin } from "@/lib/types";

const Context = createContext<{
  user: Admin | null;
  loading: boolean;
  /** Signs in and returns the admin; the caller decides where to go next. */
  signIn: (email: string, password: string) => Promise<Admin>;
  signOut: () => Promise<void>;
  notify: (message: string) => void;
} | null>(null);
export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Admin | null>(null);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState("");
  const router = useRouter();
  useEffect(() => {
    let active = true;
    void api<Admin>("auth/session")
      .then((profile) => {
        if (active) setUser(profile);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoading(false);
      });
    const expired = () => {
      setUser(null);
      router.replace("/login");
    };
    window.addEventListener("admin:unauthorized", expired);
    return () => {
      active = false;
      window.removeEventListener("admin:unauthorized", expired);
    };
  }, [router]);
  useEffect(() => {
    if (toast) {
      const timer = setTimeout(() => setToast(""), 5000);
      return () => clearTimeout(timer);
    }
  }, [toast]);
  return (
    <Context.Provider
      value={{
        user,
        loading,
        notify: setToast,
        signIn: async (email, password) => {
          const admin = await api<Admin>("auth/login", {
            method: "POST",
            body: JSON.stringify({ email, password }),
          });
          setUser(admin);
          return admin;
        },
        signOut: async () => {
          try {
            await api("auth/logout", { method: "POST" });
          } finally {
            setUser(null);
            router.replace("/login");
          }
        },
      }}
    >
      {children}
      {toast && (
        <div className="toast" role="status">
          {toast}
          <button
            aria-label="Dismiss notification"
            onClick={() => setToast("")}
          >
            ×
          </button>
        </div>
      )}
    </Context.Provider>
  );
}
export function useSession() {
  const value = useContext(Context);
  if (!value) throw new Error("SessionProvider is missing.");
  return value;
}
