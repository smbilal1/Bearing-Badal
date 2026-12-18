"use client";
import { useState, type FormEvent } from "react";
import Link from "next/link";
import { ArrowLeft, KeyRound, Send } from "lucide-react";
import { AuthLayout } from "@/components/auth-layout";
import { SuccessTick } from "@/components/success-tick";
import { Button } from "@/components/ui";
import { api } from "@/lib/api";

export default function ForgotPassword() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sentTo, setSentTo] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const email = String(new FormData(event.currentTarget).get("email")).trim();
    setBusy(true);
    setError("");
    try {
      await api("auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setSentTo(email);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  if (sentTo)
    return (
      <AuthLayout>
        <SuccessTick
          title="Check your email"
          detail={
            <>
              If <strong>{sentTo}</strong> belongs to an admin account, we have
              sent it a link to reset the password. The link works once and
              expires in 30 minutes.
            </>
          }
        >
          <Link className="button secondary" href="/login">
            <ArrowLeft size={16} /> Back to sign in
          </Link>
        </SuccessTick>
      </AuthLayout>
    );
  return (
    <AuthLayout>
      <div className="login-lock">
        <KeyRound size={25} />
      </div>
      <div className="eyebrow">ADMIN PORTAL</div>
      <h2>Forgot password?</h2>
      <p className="muted">
        Enter your admin email address and we will email you a link to choose a
        new password.
      </p>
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
            autoFocus
          />
        </label>
        {error && (
          <p role="alert" className="form-error">
            {error}
          </p>
        )}
        <Button type="submit" busy={busy}>
          Send reset link <Send size={17} />
        </Button>
      </form>
      <p className="login-footnote">
        <Link className="text-link" href="/login">
          Back to sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
