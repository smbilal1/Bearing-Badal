"use client";
import { useState, type FormEvent } from "react";
import Link from "next/link";
import { ArrowRight, LockKeyhole } from "lucide-react";
import { AuthLayout } from "@/components/auth-layout";
import {
  MIN_PASSWORD_LENGTH,
  PasswordInput,
  passwordProblem,
} from "@/components/password-input";
import { SuccessTick } from "@/components/success-tick";
import { Button } from "@/components/ui";
import { ApiError, api } from "@/lib/api";

export function ResetPasswordForm({ token }: { token: string }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [linkDead, setLinkDead] = useState(!token);
  const [done, setDone] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const password = String(form.get("password"));
    const problem = passwordProblem(password, String(form.get("repeat")));
    if (problem) return setError(problem);
    setBusy(true);
    setError("");
    try {
      await api("auth/reset-password", {
        method: "POST",
        body: JSON.stringify({ token, new_password: password }),
      });
      setDone(true);
    } catch (e) {
      if (e instanceof ApiError && e.code === "invalid_reset_link") setLinkDead(true);
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  if (done)
    return (
      <AuthLayout>
        <SuccessTick
          title="Password updated"
          detail="Your password has been changed. Sign in with your new password."
        >
          <Link className="button primary" href="/login">
            Go to sign in <ArrowRight size={16} />
          </Link>
        </SuccessTick>
      </AuthLayout>
    );
  if (linkDead)
    return (
      <AuthLayout>
        <div className="login-lock">
          <LockKeyhole size={25} />
        </div>
        <div className="eyebrow">ADMIN PORTAL</div>
        <h2>Link expired</h2>
        <p className="muted">
          This reset link is invalid or has expired. Reset links work once and
          last 30 minutes.
        </p>
        <div className="auth-actions">
          <Link className="button primary" href="/forgot-password">
            Request a new link <ArrowRight size={16} />
          </Link>
          <Link className="text-link" href="/login">
            Back to sign in
          </Link>
        </div>
      </AuthLayout>
    );
  return (
    <AuthLayout>
      <div className="login-lock">
        <LockKeyhole size={25} />
      </div>
      <div className="eyebrow">ADMIN PORTAL</div>
      <h2>Choose a new password</h2>
      <p className="muted">
        Use at least {MIN_PASSWORD_LENGTH} characters. You will be signed out
        everywhere else.
      </p>
      <form onSubmit={submit}>
        <PasswordInput
          label="New password"
          name="password"
          autoComplete="new-password"
          required
          minLength={MIN_PASSWORD_LENGTH}
          placeholder="At least 10 characters"
          autoFocus
        />
        <PasswordInput
          label="Repeat password"
          name="repeat"
          autoComplete="new-password"
          required
          minLength={MIN_PASSWORD_LENGTH}
          placeholder="Type it again"
        />
        {error && (
          <p role="alert" className="form-error">
            {error}
          </p>
        )}
        <Button type="submit" busy={busy}>
          Update password <ArrowRight size={18} />
        </Button>
      </form>
    </AuthLayout>
  );
}
