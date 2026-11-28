"use client";
import {
  useEffect,
  useId,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  ChevronLeft,
  ChevronRight,
  LoaderCircle,
  Search,
  X,
  Inbox,
} from "lucide-react";
import { api, label, number, query, useDebounced, useQuery } from "@/lib/api";
import type { Page } from "@/lib/types";

export function Button({
  children,
  variant = "primary",
  busy,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "quiet" | "danger";
  busy?: boolean;
}) {
  return (
    <button
      {...props}
      disabled={props.disabled || busy}
      className={`button ${variant} ${className}`}
    >
      {busy && <LoaderCircle size={16} className="spin" />}
      {children}
    </button>
  );
}
export function PageTitle({
  eyebrow,
  title,
  subtitle,
  children,
}: {
  eyebrow: string;
  title: string;
  subtitle: string;
  children?: ReactNode;
}) {
  return (
    <header className="page-heading">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      <div className="heading-actions">{children}</div>
    </header>
  );
}
export function Pill({ value }: { value: string }) {
  return <span className={`pill ${value}`}>{label(value)}</span>;
}
export function Feedback({
  error,
  loading,
  retry,
}: {
  error?: string;
  loading?: boolean;
  retry?: () => void;
}) {
  if (error)
    return (
      <div className="feedback error" role="alert">
        <p>{error}</p>
        {retry && (
          <Button variant="secondary" onClick={retry}>
            Try again
          </Button>
        )}
      </div>
    );
  return loading ? <Skeleton /> : null;
}
/** Placeholder rows while a page loads for the first time (cached pages show at once). */
export function Skeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="skeleton" role="status">
      <span className="visually-hidden">Loading…</span>
      {Array.from({ length: rows }, (_, index) => (
        <div className="skeleton-row" key={index} aria-hidden="true">
          <span style={{ width: `${34 - (index % 3) * 6}%` }} />
          <span style={{ width: "22%" }} />
          <span style={{ width: `${14 + (index % 2) * 6}%` }} />
        </div>
      ))}
    </div>
  );
}
export function Empty({
  title = "Nothing here yet",
  detail = "Records will appear here when they are available.",
}: {
  title?: string;
  detail?: string;
}) {
  return (
    <div className="empty">
      <Inbox size={30} strokeWidth={1.4} />
      <h3>{title}</h3>
      <p>{detail}</p>
    </div>
  );
}
export function SearchBox({
  value,
  onChange,
  placeholder = "Search…",
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
}) {
  return (
    <label className="search-box">
      <Search size={18} />
      <input
        aria-label={placeholder}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        maxLength={100}
      />
      <kbd>Search</kbd>
    </label>
  );
}
export function Pager({
  offset,
  total,
  onChange,
  size = 25,
}: {
  offset: number;
  total: number;
  onChange: (offset: number) => void;
  size?: number;
}) {
  return (
    <div className="pager">
      <span>
        {total
          ? `${number(offset + 1)}–${number(Math.min(total, offset + size))} of ${number(total)}`
          : "0 records"}
      </span>
      <div>
        <Button
          variant="quiet"
          aria-label="Previous page"
          disabled={offset === 0}
          onClick={() => onChange(Math.max(0, offset - size))}
        >
          <ChevronLeft size={17} />
        </Button>
        <Button
          variant="quiet"
          aria-label="Next page"
          disabled={offset + size >= total}
          onClick={() => onChange(offset + size)}
        >
          <ChevronRight size={17} />
        </Button>
      </div>
    </div>
  );
}
export type Column<T> = { title: string; render: (row: T) => ReactNode };
export function DataTable<T extends { id: string }>({
  rows,
  columns,
  onOpen,
  openLabel,
  onPreview,
}: {
  rows: T[];
  columns: Column<T>[];
  onOpen?: (row: T) => void;
  openLabel?: (row: T) => string;
  /** Called when the pointer or focus reaches a row: a chance to prefetch its details. */
  onPreview?: (row: T) => void;
}) {
  if (!rows.length)
    return (
      <Empty
        title="No matching records"
        detail="Try another search or adjust your filters."
      />
    );
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.title} scope="col">
                {col.title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.id}
              onMouseEnter={onPreview && (() => onPreview(row))}
              onFocus={onPreview && (() => onPreview(row))}
            >
              {columns.map((col, index) => (
                <td key={col.title}>
                  {index === 0 && onOpen ? (
                    <button
                      className="table-link"
                      aria-label={openLabel?.(row)}
                      onClick={() => onOpen(row)}
                    >
                      {col.render(row)}
                    </button>
                  ) : (
                    col.render(row)
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function Dialog({
  title,
  children,
  onClose,
  wide = false,
}: {
  title: string;
  children: ReactNode;
  onClose: () => void;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const heading = useId();
  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby={heading}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      className={wide ? "dialog wide" : "dialog"}
    >
      <div className="dialog-inner">
        <header>
          <h2 id={heading}>{title}</h2>
          <button
            aria-label="Close dialog"
            className="icon-button"
            onClick={onClose}
          >
            <X size={21} />
          </button>
        </header>
        {children}
      </div>
    </dialog>
  );
}
export function Confirm({
  title,
  detail,
  onConfirm,
  onClose,
  danger = false,
}: {
  title: string;
  detail: string;
  onConfirm: () => Promise<void>;
  onClose: () => void;
  danger?: boolean;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  return (
    <Dialog
      title={title}
      onClose={() => {
        if (!busy) onClose();
      }}
    >
      <p className="muted">{detail}</p>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <div className="dialog-actions">
        <Button variant="secondary" disabled={busy} onClick={onClose}>
          Cancel
        </Button>
        <Button
          variant={danger ? "danger" : "primary"}
          busy={busy}
          onClick={async () => {
            setBusy(true);
            try {
              await onConfirm();
              onClose();
            } catch (e) {
              setError((e as Error).message);
            } finally {
              setBusy(false);
            }
          }}
        >
          Confirm
        </Button>
      </div>
    </Dialog>
  );
}
export type Field = {
  name: string;
  label: string;
  type?:
    | "text"
    | "email"
    | "tel"
    | "number"
    | "textarea"
    | "checkbox"
    | "select"
    | "lookup";
  required?: boolean;
  maxLength?: number;
  min?: number;
  max?: number;
  options?: { value: string; label: string }[];
  resource?: string;
  selectedLabel?: string;
  hint?: string;
  /** Number fields: 1 (whole numbers) unless set, e.g. 0.01 for prices. */
  step?: number;
};
export function Editor({
  title,
  fields,
  initial = {},
  onSave,
  onClose,
  submitLabel = "Save changes",
}: {
  title: string;
  fields: Field[];
  initial?: Record<string, unknown>;
  onSave: (values: Record<string, unknown>) => Promise<void>;
  onClose: () => void;
  submitLabel?: string;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const result: Record<string, unknown> = {};
    fields.forEach((field) => {
      const raw = data.get(field.name);
      result[field.name] =
        field.type === "checkbox"
          ? raw === "on"
          : field.type === "number"
            ? // Blank means "no value" (e.g. no price), not 0.
              String(raw ?? "").trim() === ""
              ? null
              : Number(raw)
            : String(raw ?? "").trim() || null;
    });
    setBusy(true);
    setError("");
    try {
      await onSave(result);
      onClose();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog
      title={title}
      onClose={() => {
        if (!busy) onClose();
      }}
    >
      <form onSubmit={save} className="form-grid">
        {fields.map((field) => (
          <label
            className={`field ${field.type === "checkbox" ? "check-field" : ""}`}
            key={field.name}
          >
            <span>
              {field.label}
              {field.required && <small> *</small>}
            </span>
            {field.type === "lookup" ? (
              <EntitySelect
                name={field.name}
                resource={field.resource!}
                initialId={String(initial[field.name] ?? "")}
                initialLabel={field.selectedLabel}
                required={field.required}
              />
            ) : field.type === "textarea" ? (
              <textarea
                name={field.name}
                maxLength={field.maxLength ?? 2000}
                defaultValue={String(initial[field.name] ?? "")}
                rows={3}
              />
            ) : field.type === "select" ? (
              <select
                name={field.name}
                required={field.required}
                defaultValue={String(initial[field.name] ?? "")}
              >
                <option value="">Select…</option>
                {field.options?.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            ) : field.type === "checkbox" ? (
              <input
                name={field.name}
                type="checkbox"
                defaultChecked={Boolean(initial[field.name])}
              />
            ) : (
              <input
                name={field.name}
                type={field.type ?? "text"}
                required={field.required}
                defaultValue={String(initial[field.name] ?? "")}
                min={field.min}
                max={field.max}
                step={field.type === "number" ? (field.step ?? 1) : undefined}
                maxLength={field.maxLength ?? 200}
              />
            )}
            {field.hint && <small>{field.hint}</small>}
          </label>
        ))}
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <div className="dialog-actions">
          <Button
            variant="secondary"
            type="button"
            disabled={busy}
            onClick={onClose}
          >
            Cancel
          </Button>
          <Button type="submit" busy={busy}>
            {submitLabel}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
export function EntitySelect({
  resource,
  name,
  initialId = "",
  initialLabel,
  required,
  onChange,
}: {
  resource: string;
  name: string;
  initialId?: string;
  initialLabel?: string;
  required?: boolean;
  onChange?: (value: string) => void;
}) {
  const [search, setSearch] = useState("");
  const debounced = useDebounced(search);
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState(initialId);
  const { data, loading, error } = useQuery<
    Page<{ id: string; name?: string; number?: string; email?: string }>
  >(`admin/${resource}?${query({ q: debounced, limit: 50, offset })}`);
  return (
    <span className="entity-select">
      <input
        aria-label={`Find ${resource}`}
        placeholder={`Find ${resource}…`}
        value={search}
        onChange={(e) => {
          setSearch(e.target.value);
          setOffset(0);
        }}
      />
      <select
        name={name}
        required={required}
        aria-label={`Choose ${resource}`}
        value={selected}
        onChange={(e) => {
          setSelected(e.target.value);
          onChange?.(e.target.value);
        }}
      >
        <option value="">{loading ? "Loading…" : "Choose…"}</option>
        {selected && !data?.items.some((row) => row.id === selected) && (
          <option value={selected}>{initialLabel || selected}</option>
        )}
        {data?.items.map((row) => (
          <option key={row.id} value={row.id}>
            {row.name || row.number || row.email}
          </option>
        ))}
      </select>
      {error && <small role="alert">{error}</small>}
      {data && data.total > 50 && (
        <span className="lookup-pages">
          <button
            type="button"
            disabled={!offset}
            onClick={() => setOffset(Math.max(0, offset - 50))}
          >
            Previous
          </button>
          <small>
            {offset + 1}–{Math.min(offset + 50, data.total)} of {data.total}
          </small>
          <button
            type="button"
            disabled={offset + 50 >= data.total}
            onClick={() => setOffset(offset + 50)}
          >
            Next
          </button>
        </span>
      )}
    </span>
  );
}
export function DetailGrid({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="detail-grid">
      {items.map(([name, value]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{value || "—"}</dd>
        </div>
      ))}
    </dl>
  );
}
export async function mutate(path: string, method = "POST", body?: unknown) {
  return api(path, {
    method,
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
}
