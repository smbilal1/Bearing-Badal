"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, ShieldCheck } from "lucide-react";
import { AuthLayout } from "@/components/auth-layout";
import { PasswordInput } from "@/components/password-input";
import { SuccessTick } from "@/components/success-tick";
import { Button } from "@/components/ui";
import { useSession } from "@/components/session";

/** How long the success tick shows before the workspace opens. */
const WELCOME_MS = 1400;

export default function Login() {
  const { user, signIn } = useSession();
  const router = useRouter();
  const signingIn = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [welcome, setWelcome] = useState("");
  useEffect(() => {
    // Already signed in (e.g. opened /login again): go straight to the workspace.
    if (user && !signingIn.current) router.replace("/overview");
  }, [user, router]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    signingIn.current = true;
    try {
      const admin = await signIn(
        String(form.get("email")).trim(),
        String(form.get("password")),
      );
      setWelcome(admin.full_name.split(" ")[0] || admin.full_name);
      router.prefetch("/overview");
      setTimeout(() => router.replace("/overview"), WELCOME_MS);
    } catch (e) {
      signingIn.current = false;
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  if (welcome)
    return (
      <AuthLayout>
        <SuccessTick
          title={`Welcome back, ${welcome}`}
          detail="Signed in. Opening your workspace…"
        />
      </AuthLayout>
    );
  return (
    <AuthLayout>
      <div className="login-lock">
        <ShieldCheck size={25} />
      </div>
      <div className="eyebrow">ADMIN PORTAL</div>
      <h2>Welcome back.</h2>
      <p className="muted">Sign in to your business workspace.</p>
      <form onSubmit={submit}>
        <label className="field">
          <span>Email address</span>
          <input
            type="email"
            name="email"
            autoComplete="username"
            required
            maxLength={254}
            placeholder="you@company.com"
          />
        </label>
        <div className="password-with-link">
          <PasswordInput
            label="Password"
            name="password"
            autoComplete="current-password"
            required
            placeholder="Enter your password"
          />
          <Link className="text-link" href="/forgot-password">
            Forgot password?
          </Link>
        </div>
        {error && (
          <p role="alert" className="form-error">
            {error}
          </p>
        )}
        <Button type="submit" busy={busy}>
          Sign in <ArrowRight size={18} />
        </Button>
      </form>
      <p className="login-footnote">
        For authorised administrators and staff.
        <br />
        Need access? Contact your workspace owner.
      </p>
    </AuthLayout>
  );
}
