"use client";
import { useId, useState, type InputHTMLAttributes } from "react";
import { Eye, EyeOff } from "lucide-react";

/** A password field with a show/hide button, labelled for screen readers and tests. */
export function PasswordInput({
  label,
  hint,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string }) {
  const [show, setShow] = useState(false);
  const id = useId();
  // The hint stays outside the <label> so the field's name is just the label.
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <span className="password-field">
        <input
          {...props}
          id={id}
          aria-describedby={hint ? `${id}-hint` : undefined}
          type={show ? "text" : "password"}
          maxLength={128}
        />
        <button
          type="button"
          className="icon-button"
          aria-label={show ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
          onClick={() => setShow(!show)}
        >
          {show ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      </span>
      {hint && <small id={`${id}-hint`}>{hint}</small>}
    </div>
  );
}

export const MIN_PASSWORD_LENGTH = 10;

/** The same rules as the backend, checked before sending. Empty string means valid. */
export function passwordProblem(password: string, repeat: string) {
  if (password.length < MIN_PASSWORD_LENGTH)
    return `Use at least ${MIN_PASSWORD_LENGTH} characters.`;
  if (password !== repeat) return "The two passwords do not match.";
  return "";
}
