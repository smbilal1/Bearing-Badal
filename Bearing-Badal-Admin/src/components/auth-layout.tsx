import type { ReactNode } from "react";
import { Brand } from "@/components/brand";

/** The two-panel layout of the signed-out pages: login, forgot and reset password. */
export function AuthLayout({ children }: { children: ReactNode }) {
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
        <div className="login-form">{children}</div>
      </section>
    </main>
  );
}
