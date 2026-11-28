"use client";
import { useEffect, useState } from "react";
import {
  ArrowUpRight,
  Download,
  RefreshCw,
  SlidersHorizontal,
} from "lucide-react";
import { useSession } from "@/components/session";
import {
  Button,
  DataTable,
  DetailGrid,
  Dialog,
  Editor,
  EntitySelect,
  Feedback,
  PageTitle,
  Pager,
  Pill,
  SearchBox,
  mutate,
} from "@/components/ui";
import {
  api,
  date,
  downloadCsv,
  label,
  number,
  optimistic,
  prefetch,
  query,
  useDebounced,
  useQuery,
} from "@/lib/api";
import { PAGE_SIZE, detailPath, quotesPath } from "@/lib/paths";
import type { Page, Quote, QuoteDetail, QuoteStatus } from "@/lib/types";

export function Quotes({
  initialStatus = "",
  initialOpen = "",
}: {
  initialStatus?: string;
  initialOpen?: string;
}) {
  const { notify } = useSession();
  const [search, setSearch] = useState("");
  const term = useDebounced(search);
  const [status, setStatus] = useState(initialStatus);
  const [offset, setOffset] = useState(0);
  const [open, setOpen] = useState(initialOpen);
  const [advanced, setAdvanced] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState("");
  const [filters, setFilters] = useState({
    customer_id: "",
    supplier_id: "",
    channel: "",
    reply_via: "",
    is_backorder: "",
    from: "",
    to: "",
  });
  const args = {
    q: term,
    status,
    customer_id: filters.customer_id,
    supplier_id: filters.supplier_id,
    channel: filters.channel,
    reply_via: filters.reply_via,
    is_backorder: filters.is_backorder,
    created_from: filters.from ? `${filters.from}T00:00:00+05:00` : "",
    created_to: filters.to
      ? new Date(
          Date.parse(`${filters.to}T00:00:00+05:00`) + 86400000,
        ).toISOString()
      : "",
  };
  const list = useQuery<Page<Quote>>(quotesPath(args, offset));
  // The next page is usually wanted next: fetch it in the background.
  const nextPage =
    list.data && offset + PAGE_SIZE < list.data.total
      ? quotesPath(args, offset + PAGE_SIZE)
      : null;
  useEffect(() => {
    if (nextPage) prefetch(nextPage);
  }, [nextPage]);
  function filter(name: keyof typeof filters, value: string) {
    setFilters((current) => ({ ...current, [name]: value }));
    setOffset(0);
  }
  async function exportQuotes() {
    setExporting(true);
    setExportError("");
    try {
      const records: Quote[] = [];
      let total = 1;
      while (records.length < total) {
        const page = await api<Page<Quote>>(
          `admin/quotes?${query({ ...args, offset: records.length, limit: 100 })}`,
        );
        total = page.total;
        if (total > 10000)
          throw new Error(
            "Narrow your filters to 10,000 requests or fewer before exporting.",
          );
        if (!page.items.length) break;
        records.push(...page.items);
      }
      downloadCsv(
        `bearing-badal-requests-${new Date().toISOString().slice(0, 10)}.csv`,
        [
          [
            "Reference",
            "Status",
            "Customer",
            "Email",
            "Bearing",
            "Brand",
            "Supplier",
            "Type",
            "Quantity",
            "Request type",
            "Reply via",
            "Reply to",
            "Channel",
            "Created",
          ],
          ...records.map((row) => [
            row.reference,
            row.status,
            row.customer_company,
            row.customer_email,
            row.bearing_number,
            row.brand,
            row.supplier,
            row.type,
            row.quantity,
            row.is_backorder ? "Order request" : "Quote request",
            row.reply_via,
            row.reply_to,
            row.channel,
            row.created_at,
          ]),
        ],
      );
      notify(`Exported ${number(records.length)} requests.`);
    } catch (error) {
      setExportError((error as Error).message);
    } finally {
      setExporting(false);
    }
  }
  return (
    <>
      <PageTitle
        eyebrow="REQUEST MANAGEMENT"
        title="Every request, in view."
        subtitle="Review customer needs, reply through their preferred channel and record your team's progress."
      >
        <Button variant="secondary" onClick={list.reload}>
          <RefreshCw size={15} />
          Refresh
        </Button>
        <Button variant="secondary" busy={exporting} onClick={exportQuotes}>
          <Download size={15} />
          Export CSV
        </Button>
      </PageTitle>
      {exportError && (
        <p className="form-error" role="alert">
          {exportError}
        </p>
      )}
      <section className="card list-card">
        <div className="filters">
          <SearchBox
            value={search}
            onChange={(value) => {
              setSearch(value);
              setOffset(0);
            }}
            placeholder="Search requests…"
          />
          <select
            aria-label="Request status"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All statuses</option>
            {["requested", "quoted", "closed", "cancelled"].map((value) => (
              <option key={value} value={value}>
                {label(value)}
              </option>
            ))}
          </select>
          <Button
            variant="quiet"
            onClick={() => setAdvanced(!advanced)}
            aria-expanded={advanced}
          >
            <SlidersHorizontal size={16} />
            Filters
          </Button>
        </div>
        {advanced && (
          <div className="advanced-filters">
            <div className="field">
              <span>Customer</span>
              <EntitySelect
                name="customer"
                resource="customers"
                initialId={filters.customer_id}
                onChange={(value) => filter("customer_id", value)}
              />
            </div>
            <div className="field">
              <span>Supplier</span>
              <EntitySelect
                name="supplier"
                resource="suppliers"
                initialId={filters.supplier_id}
                onChange={(value) => filter("supplier_id", value)}
              />
            </div>
            <label className="field">
              <span>Request type</span>
              <select
                value={filters.is_backorder}
                onChange={(e) => filter("is_backorder", e.target.value)}
              >
                <option value="">All types</option>
                <option value="false">Quote request</option>
                <option value="true">Order request</option>
              </select>
            </label>
            <label className="field">
              <span>Source</span>
              <select
                value={filters.channel}
                onChange={(e) => filter("channel", e.target.value)}
              >
                <option value="">All sources</option>
                <option value="app">App</option>
                <option value="whatsapp">WhatsApp</option>
              </select>
            </label>
            <label className="field">
              <span>Reply preference</span>
              <select
                value={filters.reply_via}
                onChange={(e) => filter("reply_via", e.target.value)}
              >
                <option value="">All preferences</option>
                <option value="email">Email</option>
                <option value="whatsapp">WhatsApp</option>
              </select>
            </label>
            <label className="field">
              <span>From date · Pakistan time</span>
              <input
                type="date"
                value={filters.from}
                max={filters.to || undefined}
                onChange={(e) => filter("from", e.target.value)}
              />
            </label>
            <label className="field">
              <span>To date · Pakistan time</span>
              <input
                type="date"
                value={filters.to}
                min={filters.from || undefined}
                onChange={(e) => filter("to", e.target.value)}
              />
            </label>
          </div>
        )}
        <Feedback
          error={list.error}
          loading={list.loading}
          retry={list.reload}
        />
        {list.data && (
          <>
            <DataTable
              rows={list.data.items}
              onOpen={(row) => setOpen(row.id)}
              onPreview={(row) => prefetch(detailPath("quotes", row.id))}
              openLabel={(row) => `Open request ${row.reference}`}
              columns={[
                {
                  title: "Request",
                  render: (row) => (
                    <>
                      {row.reference}
                      <small>{date(row.created_at)}</small>
                    </>
                  ),
                },
                {
                  title: "Customer",
                  render: (row) => (
                    <>
                      {row.customer_company || row.customer_email}
                      <small>{row.customer_email}</small>
                    </>
                  ),
                },
                {
                  title: "Bearing",
                  render: (row) => (
                    <>
                      {row.bearing_number} · {row.brand}
                      <small>{row.supplier}</small>
                    </>
                  ),
                },
                { title: "Quantity", render: (row) => number(row.quantity) },
                {
                  title: "Type / reply",
                  render: (row) => (
                    <>
                      {row.is_backorder ? "Order request" : "Quote request"}
                      <small>
                        {row.reply_via === "email" ? "Email" : "WhatsApp"}
                      </small>
                    </>
                  ),
                },
                {
                  title: "Status",
                  render: (row) => <Pill value={row.status} />,
                },
              ]}
            />
            <Pager
              offset={offset}
              total={list.data.total}
              onChange={setOffset}
            />
          </>
        )}
      </section>
      {open && (
        <QuoteDetails
          id={open}
          onClose={() => setOpen("")}
          onChanged={list.reload}
        />
      )}
    </>
  );
}
function QuoteDetails({
  id,
  onClose,
  onChanged,
}: {
  id: string;
  onClose: () => void;
  onChanged: () => void;
}) {
  const { notify } = useSession();
  const detail = useQuery<QuoteDetail>(detailPath("quotes", id));
  const [editing, setEditing] = useState(false);
  const data = detail.data;
  const row = data?.quote;
  const transitions: Record<string, QuoteStatus[]> = {
    requested: ["quoted", "cancelled"],
    quoted: ["closed", "cancelled"],
    closed: [],
    cancelled: [],
  };
  const allowed = row ? (transitions[row.status] ?? []) : [];
  const replyLink =
    row?.reply_via === "email"
      ? `mailto:${encodeURIComponent(row.reply_to)}?subject=${encodeURIComponent(`Re: ${row.reference} · ${row.bearing_number}`)}`
      : row && /^\+?\d{8,15}$/.test(row.reply_to)
        ? `https://wa.me/${row.reply_to.replace(/\D/g, "")}`
        : null;
  return (
    <>
      <Dialog
        title={row?.reference || "Request details"}
        onClose={onClose}
        wide
      >
        <Feedback
          error={detail.error}
          loading={detail.loading}
          retry={detail.reload}
        />
        {row && data && (
          <>
            <DetailGrid
              items={[
                ["Status", <Pill key="status" value={row.status} />],
                ["Created", date(row.created_at)],
                ["Customer", row.customer_company || row.customer_email],
                ["Customer email", row.customer_email],
                ["Bearing", `${row.bearing_number} · ${row.brand}`],
                ["Type", row.type],
                ["Supplier", row.supplier],
                ["Quantity requested", number(row.quantity)],
                [
                  "Request type",
                  row.is_backorder
                    ? "Order request — customer consented"
                    : "Quote request",
                ],
                ["Source", label(row.channel)],
                ["Reply via", row.reply_via === "email" ? "Email" : "WhatsApp"],
                ["Reply destination", row.reply_to],
              ]}
            />
            {row.customer_note && (
              <p className="detail-note">{row.customer_note}</p>
            )}
            <div className="action-row">
              {replyLink && (
                <a
                  className="button primary"
                  href={replyLink}
                  target={row.reply_via === "whatsapp" ? "_blank" : undefined}
                  rel="noreferrer"
                >
                  Reply via {row.reply_via === "email" ? "email" : "WhatsApp"}{" "}
                  <ArrowUpRight size={15} />
                </a>
              )}
              {allowed.length > 0 && (
                <Button variant="secondary" onClick={() => setEditing(true)}>
                  Update status
                </Button>
              )}
            </div>
            <p className="muted" style={{ marginTop: 12, fontSize: 11 }}>
              Reply manually, then update the internal status. Opening a reply
              does not send a message or change the status.
            </p>
            <section className="detail-section">
              <h3>Activity</h3>
              <ol className="timeline">
                {data.history.map((item, index) => (
                  <li key={`${item.created_at}-${index}`}>
                    <strong>
                      {item.from_status
                        ? `${label(item.from_status)} → ${label(item.to_status)}`
                        : "Request created"}
                    </strong>
                    <small>
                      {date(item.created_at)} ·{" "}
                      {item.changed_by_admin_id
                        ? `Staff ID ${item.changed_by_admin_id.slice(0, 8)}`
                        : "Customer"}
                    </small>
                    {item.note && <p>{item.note}</p>}
                  </li>
                ))}
              </ol>
            </section>
            <section className="detail-section">
              <h3>Business inbox email delivery</h3>
              {data.emails.length ? (
                data.emails.map((email) => (
                  <div className="email-row" key={email.id}>
                    <div>
                      <strong>{email.subject}</strong>
                      <Pill value={email.status} />
                    </div>
                    <p>
                      To: {email.to.join(", ")} · Attempts: {email.attempts}
                    </p>
                    {email.sent_at && <p>Sent {date(email.sent_at)}</p>}
                    {email.last_error && (
                      <p className="form-error">{email.last_error}</p>
                    )}
                  </div>
                ))
              ) : (
                <p className="muted">
                  No email delivery records for this request.
                </p>
              )}
            </section>
          </>
        )}
      </Dialog>
      {editing && row && (
        <Editor
          title="Update internal status"
          fields={[
            {
              name: "status",
              label: "New status",
              type: "select",
              required: true,
              options: allowed.map((status) => ({
                value: status,
                label: label(status),
              })),
            },
            {
              name: "note",
              label: "Internal note",
              type: "textarea",
              maxLength: 1000,
              hint: "Use Quoted after replying to the customer. Closed and Cancelled are final.",
            },
          ]}
          initial={{ status: allowed[0] }}
          onClose={() => setEditing(false)}
          onSave={async (values) => {
            // The new status shows at once; the server confirms in the background (and the
            // history refreshes when it does).
            optimistic(id, { status: values.status }, () =>
              mutate(`admin/quotes/${id}/status`, "POST", values),
            )
              .then(() => {
                onChanged();
                notify("Request status updated.");
              })
              .catch((error: Error) =>
                notify(
                  `The status was not changed: ${error.message} The previous status is shown again.`,
                ),
              );
          }}
        />
      )}
    </>
  );
}
