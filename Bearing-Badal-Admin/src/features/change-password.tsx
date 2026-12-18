"use client";
import { useState, type FormEvent } from "react";
import { KeyRound } from "lucide-react";
import {
  MIN_PASSWORD_LENGTH,
  PasswordInput,
  passwordProblem,
} from "@/components/password-input";
import { SuccessTick } from "@/components/success-tick";
import { Button } from "@/components/ui";
import { api } from "@/lib/api";

/** Settings > Change password. Needs the current password; other devices are signed out. */
export function ChangePassword() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const password = String(form.get("password"));
    const problem = passwordProblem(password, String(form.get("repeat")));
    if (problem) return setError(problem);
    setBusy(true);
    setError("");
    try {
      await api("admin/auth/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: String(form.get("current")),
          new_password: password,
        }),
      });
      formElement.reset();
      setDone(true);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2>
            <KeyRound size={18} /> Change password
          </h2>
          <p>
            Enter your current password, then the new one. You stay signed in
            here; other devices are signed out.
          </p>
        </div>
      </div>
      <div className="card-body">
        {done ? (
          <SuccessTick
            title="Password changed"
            detail="Use your new password the next time you sign in."
          >
            <Button variant="secondary" onClick={() => setDone(false)}>
              Done
            </Button>
          </SuccessTick>
        ) : (
          <form className="form-grid" onSubmit={submit}>
            <PasswordInput
              label="Current password"
              name="current"
              autoComplete="current-password"
              required
            />
            <PasswordInput
              label="New password"
              name="password"
              autoComplete="new-password"
              required
              minLength={MIN_PASSWORD_LENGTH}
              hint={`At least ${MIN_PASSWORD_LENGTH} characters.`}
            />
            <PasswordInput
              label="Repeat new password"
              name="repeat"
              autoComplete="new-password"
              required
              minLength={MIN_PASSWORD_LENGTH}
            />
            {error && (
              <p role="alert" className="form-error">
                {error}
              </p>
            )}
            <Button type="submit" busy={busy}>
              Update password
            </Button>
          </form>
        )}
      </div>
    </section>
  );
}
