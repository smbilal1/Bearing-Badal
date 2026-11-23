import {
  createContext,
  useContext,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";
import {
  initialQuotes,
  type Bearing,
  type Option,
  type Quote,
} from "./fixtures";

export const demoEnabled =
  __DEV__ && process.env.EXPO_PUBLIC_DEMO_MODE === "true";
type DemoState = {
  signedIn: boolean;
  signIn: () => void;
  signOut: () => void;
  signup: (email: string, password: string, phone: string) => void;
  verifySignup: (email: string, code: string, password: string) => void;
  signInWithPassword: (email: string, password: string) => void;
  profile: { email: string; phone: string; company_name?: string | null; contact_name?: string | null; access_status: "trial" | "approved"; trial_ends_at: string | null } | null;
  quotes: Quote[];
  createQuote: (
    bearing: Bearing,
    option: Option,
    quantity: number,
    key: string,
    replyVia: "email" | "whatsapp",
    isBackorder: boolean,
  ) => Quote;
  reset: () => void;
};
const DemoContext = createContext<DemoState | null>(null);
export function DemoProvider({ children }: PropsWithChildren) {
  const [signedIn, setSignedIn] = useState(false);
  const [credentials, setCredentials] = useState<{ email: string; password: string; phone: string } | null>(null);
  const [profile, setProfile] = useState<DemoState["profile"]>(null);
  const [quotes, setQuotes] = useState<Quote[]>(
    demoEnabled ? initialQuotes : [],
  );
  const intents = useRef(new Map<string, Quote>());
  const sequence = useRef(104);
  function reset() {
    intents.current.clear();
    sequence.current = 104;
    setQuotes(demoEnabled ? initialQuotes : []);
  }
  return (
    <DemoContext.Provider
      value={{
        signedIn,
        profile,
        quotes,
        signIn: () => {
          if (demoEnabled) {
            setProfile({ email: "demo@bearingbadal.com", phone: "+923001234567", access_status: "trial", trial_ends_at: new Date(Date.now() + 5 * 86400000).toISOString() });
            setSignedIn(true);
          }
        },
        signup: (email, password, phone) => {
          if (!demoEnabled) throw new Error("Demo is unavailable.");
          setCredentials({ email: email.trim().toLowerCase(), password, phone });
        },
        verifySignup: (email, code, password) => {
          if (!demoEnabled || code.trim() !== "482913" || credentials?.email !== email.trim().toLowerCase() || credentials.password !== password) throw new Error("That verification code is incorrect or expired.");
          setProfile({ email: credentials.email, phone: credentials.phone, access_status: "trial", trial_ends_at: new Date(Date.now() + 5 * 86400000).toISOString() });
          setSignedIn(true);
        },
        signInWithPassword: (email, password) => {
          if (email.trim().toLowerCase() === "demo@bearingbadal.com" && password === "demo-password") {
            setProfile({ email: "demo@bearingbadal.com", phone: "+923001234567", access_status: "trial", trial_ends_at: new Date(Date.now() + 5 * 86400000).toISOString() });
            setSignedIn(true);
            return;
          }
          if (credentials?.email === email.trim().toLowerCase() && credentials.password === password) {
            setProfile({ email: credentials.email, phone: credentials.phone, access_status: "trial", trial_ends_at: new Date(Date.now() + 5 * 86400000).toISOString() });
            setSignedIn(true);
            return;
          }
          throw new Error("Check your email and password, then try again.");
        },
        signOut: () => {
          setSignedIn(false);
          setProfile(null);
          reset();
        },
        reset,
        createQuote: (bearing, option, quantity, key, replyVia, isBackorder) => {
          if (!demoEnabled || !signedIn)
            throw new Error("Demo session required.");
          const existing = intents.current.get(key);
          if (existing) return existing;
          const quote: Quote = {
            id: `demo-${sequence.current}`,
            reference: `DEMO-${String(sequence.current++).padStart(6, "0")}`,
            bearing: bearing.number,
            option,
            quantity,
            createdAt: new Date().toISOString(),
            replyVia,
            replyTo: replyVia === "email" ? (profile?.email ?? "demo@bearingbadal.com") : (profile?.phone ?? "+923001234567"),
            isBackorder,
          };
          intents.current.set(key, quote);
          setQuotes((current) => [quote, ...current]);
          return quote;
        },
      }}
    >
      {children}
    </DemoContext.Provider>
  );
}
export function useDemo() {
  const context = useContext(DemoContext);
  if (!context) throw new Error("DemoProvider is required.");
  return context;
}
