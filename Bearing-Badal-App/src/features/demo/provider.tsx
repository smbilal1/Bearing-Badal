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
  quotes: Quote[];
  createQuote: (
    bearing: Bearing,
    option: Option,
    quantity: number,
    key: string,
  ) => Quote;
  reset: () => void;
};
const DemoContext = createContext<DemoState | null>(null);
export function DemoProvider({ children }: PropsWithChildren) {
  const [signedIn, setSignedIn] = useState(false);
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
        quotes,
        signIn: () => {
          if (demoEnabled) setSignedIn(true);
        },
        signOut: () => {
          setSignedIn(false);
          reset();
        },
        reset,
        createQuote: (bearing, option, quantity, key) => {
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
            status: "Requested",
            createdAt: new Date().toISOString(),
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
