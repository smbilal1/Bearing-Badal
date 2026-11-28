"use client";
import { useEffect, useState } from "react";
import { Check, Copy, Plus, RefreshCw } from "lucide-react";
import { useSession } from "@/components/session";
import {
  Button,
  Confirm,
  DataTable,
  DetailGrid,
  Dialog,
  Editor,
  Feedback,
  PageTitle,
  Pager,
  Pill,
  SearchBox,
  mutate,
  type Field,
} from "@/components/ui";
import {
  api,
  date,
  optimistic,
  prefetch,
  useDebounced,
  useQuery,
} from "@/lib/api";
import { PAGE_SIZE, customersPath, detailPath } from "@/lib/paths";
import type { Customer, Page, Phone, SetupCode } from "@/lib/types";

const customerFields: Field[] = [
  {
    name: "email",
    label: "Email address",
    type: "email",
    required: true,
    maxLength: 254,
  },
  { name: "company_name", label: "Company", maxLength: 200 },
  { name: "contact_name", label: "Contact name", maxLength: 200 },
  {
    name: "phone",
    label: "Mobile / WhatsApp number",
    type: "tel",
    maxLength: 24,
    hint: "International format, for example +923001234567.",
  },
  { name: "notes", label: "Internal notes", type: "textarea", maxLength: 2000 },
];
/** What approve/activate/deactivate will change, shown before the server answers. */
function instantPatch(
  operation: string,
  customer: Customer,
): Partial<Customer> | null {
  if (operation === "approve")
    return {
      approved_at: new Date().toISOString(),
      access_status: customer.is_active ? "approved" : customer.access_status,
    };
  if (operation === "deactivate")
    return { is_active: false, access_status: "deactivated" };
  if (operation === "activate")
    return {
      is_active: true,
      ...(customer.approved_at ? { access_status: "approved" } : {}),
    };
  return null;
}
type Confirmation = {
  title: string;
  detail: string;
  action: () => Promise<void>;
  danger?: boolean;
};
export function Customers({
  initialStatus = "",
  initialOpen = "",
}: {
  initialStatus?: string;
  initialOpen?: string;
}) {
  const { user, notify } = useSession();
  const canEdit = user?.role === "admin";
  const [search, setSearch] = useState("");
  const term = useDebounced(search);
  const [status, setStatus] = useState(initialStatus);
  const [offset, setOffset] = useState(0);
  const [open, setOpen] = useState(initialOpen);
  const [creating, setCreating] = useState(false);
  const [setup, setSetup] = useState<SetupCode | null>(null);
  const list = useQuery<Page<Customer>>(
    customersPath({ q: term, status, offset }),
  );
  // The next page is usually wanted next: fetch it in the background.
  const nextPage =
    list.data && offset + PAGE_SIZE < list.data.total
      ? customersPath({ q: term, status, offset: offset + PAGE_SIZE })
      : null;
  useEffect(() => {
    if (nextPage) prefetch(nextPage);
  }, [nextPage]);
  return (
    <>
      <PageTitle
        eyebrow="CUSTOMER RELATIONSHIPS"
        title="People behind the requests."
        subtitle="Approve accounts, manage access and keep customer details current."
      >
        <Button variant="secondary" onClick={list.reload}>
          <RefreshCw size={15} />
          Refresh
        </Button>
        {canEdit && (
          <Button onClick={() => setCreating(true)}>
            <Plus size={16} />
            Add customer
          </Button>
        )}
      </PageTitle>
      <section className="card">
        <div className="filters">
          <SearchBox
            value={search}
            onChange={(value) => {
              setSearch(value);
              setOffset(0);
            }}
            placeholder="Search customers…"
          />
          <select
            aria-label="Customer access"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All accounts</option>
            <option value="trial">Trial — awaiting approval</option>
            <option value="trial_expired">Trial expired</option>
            <option value="approved">Approved</option>
            <option value="deactivated">Deactivated</option>
          </select>
        </div>
        <Feedback
          loading={list.loading}
          error={list.error}
          retry={list.reload}
        />
        {list.data && (
          <>
            <DataTable
              rows={list.data.items}
              onOpen={(row) => setOpen(row.id)}
              onPreview={(row) => {
                prefetch(detailPath("customers", row.id));
                prefetch(`${detailPath("customers", row.id)}/phones`);
              }}
              openLabel={(row) => `Open customer ${row.email}`}
              columns={[
                {
                  title: "Customer",
                  render: (row) => (
                    <>
                      {row.company_name || row.email}
                      <small>{row.contact_name || row.email}</small>
                    </>
                  ),
                },
                {
                  title: "Contact",
                  render: (row) => (
                    <>
                      {row.email}
                      <small>{row.phone || "No mobile number"}</small>
                    </>
                  ),
                },
                {
                  title: "Access",
                  render: (row) => <Pill value={row.access_status} />,
                },
                {
                  title: "Trial ends",
                  render: (row) =>
                    row.approved_at ? "Approved" : date(row.trial_ends_at),
                },
                { title: "Joined", render: (row) => date(row.created_at) },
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
      {creating && (
        <Editor
          title="Add customer"
          fields={customerFields}
          onClose={() => setCreating(false)}
          submitLabel="Create approved account"
          onSave={async (values) => {
            const created = await api<{ customer: Customer; setup: SetupCode }>(
              "admin/customers",
              { method: "POST", body: JSON.stringify(values) },
            );
            setSetup(created.setup);
            list.reload();
            notify("Customer created with approved access.");
          }}
        />
      )}
      {open && (
        <CustomerDetail
          id={open}
          canEdit={canEdit}
          onClose={() => setOpen("")}
          onChanged={list.reload}
          onSetup={setSetup}
        />
      )}
      {setup && <SetupDialog setup={setup} onClose={() => setSetup(null)} />}
    </>
  );
}
function SetupDialog({
  setup,
  onClose,
}: {
  setup: SetupCode;
  onClose: () => void;
}) {
  const [copied, setCopied] = useState(false);
  return (
    <Dialog title="One-time setup code" onClose={onClose}>
      <p className="muted">
        Give this code to the customer securely. It is shown once and is used
        with their email to set a password.
      </p>
      <div className="code-panel">
        <code>{setup.setup_code}</code>
        <p>Expires {date(setup.expires_at)}</p>
      </div>
      <div className="dialog-actions">
        <Button
          variant="secondary"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(setup.setup_code);
              setCopied(true);
            } catch {
              setCopied(false);
            }
          }}
        >
          {copied ? <Check size={16} /> : <Copy size={16} />}
          {copied ? "Copied" : "Copy code"}
        </Button>
        <Button onClick={onClose}>Done</Button>
      </div>
    </Dialog>
  );
}
function CustomerDetail({
  id,
  canEdit,
  onClose,
  onChanged,
  onSetup,
}: {
  id: string;
  canEdit: boolean;
  onClose: () => void;
  onChanged: () => void;
  onSetup: (setup: SetupCode) => void;
}) {
  const { notify } = useSession();
  const detail = useQuery<Customer>(detailPath("customers", id));
  const phones = useQuery<Phone[]>(`${detailPath("customers", id)}/phones`);
  const [editing, setEditing] = useState(false);
  const [addingPhone, setAddingPhone] = useState(false);
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const customer = detail.data;
  function changed() {
    detail.reload();
    phones.reload();
    onChanged();
  }
  function action(
    operation: string,
    title: string,
    description: string,
    danger = false,
  ) {
    setConfirmation({
      title,
      detail: description,
      danger,
      action: async () => {
        // Approve, activate and deactivate show their effect at once; the server confirms
        // in the background. Others wait for the server (reset needs the returned code).
        const guess = customer && instantPatch(operation, customer);
        if (guess) {
          optimistic(id, guess, () =>
            api<Customer>(`admin/customers/${id}/${operation}`, {
              method: "POST",
            }),
          )
            .then(() => notify(`${title} completed.`))
            .catch((error: Error) =>
              notify(
                `${title} failed: ${error.message} The previous state is shown again.`,
              ),
            );
          return;
        }
        const result = await api<SetupCode>(
          `admin/customers/${id}/${operation}`,
          { method: "POST" },
        );
        if (operation === "reset-credential") onSetup(result);
        changed();
        notify(`${title} completed.`);
      },
    });
  }
  return (
    <>
      <Dialog title="Customer details" onClose={onClose} wide>
        <Feedback
          loading={detail.loading}
          error={detail.error}
          retry={detail.reload}
        />
        {customer && (
          <>
            <DetailGrid
              items={[
                ["Email", customer.email],
                [
                  "Access",
                  <Pill key="status" value={customer.access_status} />,
                ],
                ["Company", customer.company_name],
                ["Contact", customer.contact_name],
                ["Mobile / WhatsApp", customer.phone],
                ["Joined", date(customer.created_at)],
                [
                  "Trial ends",
                  customer.approved_at
                    ? "Approved — no deadline"
                    : date(customer.trial_ends_at),
                ],
                [
                  "Credential",
                  customer.has_password
                    ? "Password set"
                    : customer.setup_pending
                      ? "Setup pending"
                      : "No password set",
                ],
              ]}
            />
            {customer.notes && <p className="detail-note">{customer.notes}</p>}
            {canEdit && (
              <div className="detail-section">
                <h3>Account access</h3>
                <div className="action-row">
                  <Button variant="secondary" onClick={() => setEditing(true)}>
                    Edit details
                  </Button>
                  {!customer.approved_at && (
                    <Button
                      onClick={() =>
                        action(
                          "approve",
                          "Approve account",
                          "Give this customer permanent access? A deactivated account must also be activated.",
                        )
                      }
                    >
                      Approve account
                    </Button>
                  )}
                  <Button
                    variant={customer.is_active ? "danger" : "secondary"}
                    onClick={() =>
                      action(
                        customer.is_active ? "deactivate" : "activate",
                        customer.is_active
                          ? "Deactivate account"
                          : "Activate account",
                        customer.is_active
                          ? "This blocks access and signs out all customer devices."
                          : "Restore access according to this customer's approval and trial state.",
                        customer.is_active,
                      )
                    }
                  >
                    {customer.is_active ? "Deactivate" : "Activate"}
                  </Button>
                  <Button
                    variant="secondary"
                    onClick={() =>
                      action(
                        "reset-credential",
                        "Reset password",
                        "This clears the password and signs out every device. A new setup code will be shown once.",
                        true,
                      )
                    }
                  >
                    Reset password
                  </Button>
                  <Button
                    variant="quiet"
                    onClick={() =>
                      action(
                        "revoke-sessions",
                        "Sign out all devices",
                        "The customer will need to log in again on all devices.",
                        true,
                      )
                    }
                  >
                    Sign out devices
                  </Button>
                </div>
              </div>
            )}
            <section className="detail-section">
              <h3>Linked WhatsApp numbers</h3>
              <Feedback
                error={phones.error}
                loading={phones.loading}
                retry={phones.reload}
              />
              {phones.data?.map((phone) => (
                <div className="email-row" key={phone.id}>
                  <div>
                    <span>{phone.phone_e164}</span>
                    <div className="action-row">
                      <Pill value={phone.is_active ? "active" : "inactive"} />
                      {canEdit && phone.is_active && (
                        <Button
                          variant="quiet"
                          onClick={() =>
                            setConfirmation({
                              title: "Deactivate linked number",
                              detail:
                                "This number will no longer be authorised for the WhatsApp bot.",
                              danger: true,
                              action: async () => {
                                await mutate(
                                  `admin/customers/${id}/phones/${phone.id}/deactivate`,
                                );
                                phones.reload();
                              },
                            })
                          }
                        >
                          Deactivate
                        </Button>
                      )}
                    </div>
                  </div>
                </div>
              ))}
              {phones.data?.length === 0 && (
                <p className="muted">No linked WhatsApp numbers.</p>
              )}
              {canEdit && (
                <Button
                  variant="secondary"
                  onClick={() => setAddingPhone(true)}
                >
                  <Plus size={14} />
                  Link number
                </Button>
              )}
            </section>
          </>
        )}
      </Dialog>
      {editing && customer && (
        <Editor
          title="Edit customer"
          fields={customerFields}
          initial={{ ...customer }}
          onClose={() => setEditing(false)}
          onSave={async (values) => {
            await mutate(`admin/customers/${id}`, "PATCH", values);
            changed();
            notify("Customer updated.");
          }}
        />
      )}
      {addingPhone && (
        <Editor
          title="Link WhatsApp number"
          fields={[
            {
              name: "phone",
              label: "International mobile number",
              type: "tel",
              required: true,
              maxLength: 24,
            },
          ]}
          onClose={() => setAddingPhone(false)}
          onSave={async (values) => {
            await mutate(`admin/customers/${id}/phones`, "POST", values);
            phones.reload();
          }}
        />
      )}
      {confirmation && (
        <Confirm
          {...confirmation}
          onConfirm={confirmation.action}
          onClose={() => setConfirmation(null)}
        />
      )}
    </>
  );
}
