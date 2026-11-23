"use client";
import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Eye, EyeOff, ShieldCheck } from "lucide-react";
import { Brand } from "@/components/brand";
import { Button } from "@/components/ui";
import { useSession } from "@/components/session";

export default function Login() {
  const { user, signIn } = useSession();
  const router = useRouter();
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    if (user) router.replace("/overview");
  }, [user, router]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await signIn(
        String(form.get("email")).trim(),
        String(form.get("password")),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="login-page">
      <section className="login-story">
        <Brand />
        <div className="login-story-copy">
          <div className="eyebrow">THE BUSINESS BEHIND EVERY BEARING</div>
          <h1>
            Keep the
            <br />
            right things
            <br />
            <span>moving.</span>
          </h1>
          <p>
            Your customers, catalogue and quote requests.
            <br />
            One considered workspace.
          </p>
          <div className="login-art" aria-hidden="true">
            <span />
            <span />
            <span />
            <span />
            <span />
          </div>
        </div>
        <div className="login-story-footer">
          PRECISION IN MOTION.<span>Bearing Badal</span>
        </div>
      </section>
      <section className="login-form-wrap">
        <div className="login-form">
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
            <label className="field">
              <span>Password</span>
              <span className="password-field">
                <input
                  type={show ? "text" : "password"}
                  name="password"
                  autoComplete="current-password"
                  required
                  maxLength={1024}
                  placeholder="Enter your password"
                />
                <button
                  type="button"
                  className="icon-button"
                  aria-label={show ? "Hide password" : "Show password"}
                  onClick={() => setShow(!show)}
                >
                  {show ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </span>
            </label>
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
        </div>
      </section>
    </main>
  );
}
