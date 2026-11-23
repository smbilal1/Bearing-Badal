"use client";
import Link from "next/link";
import { useState } from "react";
import { Plus, RefreshCw } from "lucide-react";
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
  type Column,
  type Field,
} from "@/components/ui";
import { date, number, query, useDebounced, useQuery } from "@/lib/api";
import type {
  Bearing,
  BearingDetail,
  Brand,
  Option,
  Page,
  Supplier,
} from "@/lib/types";

export type Resource = "bearings" | "options" | "brands" | "suppliers";
type Row = Bearing | Brand | Supplier | Option;
const names: Record<Resource, string> = {
  bearings: "Bearing",
  options: "Option",
  brands: "Brand",
  suppliers: "Supplier",
};
const tabs: [Resource, string][] = [
  ["bearings", "Bearings"],
  ["options", "Stock & options"],
  ["brands", "Brands"],
  ["suppliers", "Suppliers"],
];
function title(row: Row) {
  return "number" in row
    ? row.number
    : "name" in row
      ? row.name
      : `${row.bearing_number} · ${row.brand.name}`;
}
function fields(resource: Resource, row?: Row): Field[] {
  let result: Field[];
  if (resource === "bearings")
    result = [
      {
        name: "number",
        label: "Bearing number",
        required: true,
        maxLength: 64,
      },
      {
        name: "description",
        label: "Description",
        type: "textarea",
        maxLength: 500,
      },
    ];
  else if (resource === "brands")
    result = [{ name: "name", label: "Brand name", required: true }];
  else if (resource === "suppliers")
    result = [
      { name: "name", label: "Supplier name", required: true },
      { name: "notes", label: "Internal notes", type: "textarea" },
      ...(!row
        ? [
            {
              name: "contact_emails",
              label: "Contact emails",
              hint: "Separate multiple addresses with commas. Contacts only; quote emails go to the business inbox.",
            } as Field,
          ]
        : []),
    ];
  else {
    const option = row as Option | undefined;
    result = [
      ...(!row
        ? [
            {
              name: "bearing_id",
              label: "Bearing",
              type: "lookup",
              resource: "bearings",
              required: true,
            } as Field,
          ]
        : []),
      {
        name: "brand_id",
        label: "Brand",
        type: "lookup",
        resource: "brands",
        required: true,
        selectedLabel: option?.brand.name,
      },
      {
        name: "supplier_id",
        label: "Supplier",
        type: "lookup",
        resource: "suppliers",
        required: true,
        selectedLabel: option?.supplier.name,
      },
      { name: "type", label: "Type / configuration", maxLength: 50 },
      { name: "city", label: "City", maxLength: 100 },
      {
        name: "supplier_part_no",
        label: "Supplier part number",
        maxLength: 100,
      },
      ...(!row
        ? [
            {
              name: "stock",
              label: "Stock quantity",
              type: "number",
              min: 0,
              max: 100000000,
              required: true,
            } as Field,
          ]
        : []),
    ];
  }
  return [
    ...result,
    ...(row
      ? [{ name: "is_active", label: "Active", type: "checkbox" } as Field]
      : []),
  ];
}
function columns(resource: Resource): Column<Row>[] {
  const active: Column<Row> = {
    title: "Visibility",
    render: (row) => <Pill value={row.is_active ? "active" : "inactive"} />,
  };
  if (resource === "options")
    return [
      {
        title: "Bearing",
        render: (row) => {
          const o = row as Option;
          return (
            <>
              {o.bearing_number}
              <small>{o.type || "Standard"}</small>
            </>
          );
        },
      },
      { title: "Brand", render: (row) => (row as Option).brand.name },
      { title: "Supplier", render: (row) => (row as Option).supplier.name },
      { title: "City", render: (row) => (row as Option).city || "—" },
      {
        title: "Stock",
        render: (row) => <strong>{number((row as Option).stock)}</strong>,
      },
      active,
    ];
  return [
    {
      title: names[resource],
      render: (row) => (
        <>
          {title(row)}
          {"description" in row && <small>{row.description}</small>}
        </>
      ),
    },
    ...(resource === "suppliers"
      ? [
          {
            title: "Contact email",
            render: (row: Row) =>
              (row as Supplier).emails
                .filter((email) => email.is_active)
                .map((email) => email.email)
                .join(", ") || "—",
          },
        ]
      : []),
    active,
    { title: "Updated", render: (row) => date(row.updated_at) },
  ];
}
export function Catalogue({
  resource,
  initialBearing = "",
}: {
  resource: Resource;
  initialBearing?: string;
}) {
  const { user, notify } = useSession();
  const canEdit = user?.role === "admin";
  const [search, setSearch] = useState("");
  const term = useDebounced(search);
  const [active, setActive] = useState("");
  const [offset, setOffset] = useState(0);
  const [bearing, setBearing] = useState(initialBearing);
  const [brand, setBrand] = useState("");
  const [supplier, setSupplier] = useState("");
  const [selected, setSelected] = useState("");
  const [editor, setEditor] = useState<{ row?: Row } | null>(null);
  const [stock, setStock] = useState<Option | null>(null);
  const [emailEdit, setEmailEdit] = useState<{
    supplier: string;
    email?: Supplier["emails"][number];
  } | null>(null);
  const list = useQuery<Page<Row>>(
    `admin/${resource}?${query({ q: resource === "options" ? undefined : term, is_active: active, bearing_id: resource === "options" ? bearing : undefined, brand_id: ["bearings", "options"].includes(resource) ? brand : undefined, supplier_id: ["bearings", "options"].includes(resource) ? supplier : undefined, offset, limit: 25 })}`,
  );
  const detail = useQuery<Row & Partial<BearingDetail>>(
    selected ? `admin/${resource}/${selected}` : null,
  );
  const row = detail.data;
  function changed() {
    list.reload();
    detail.reload();
  }
  return (
    <>
      <PageTitle
        eyebrow="CATALOGUE MANAGEMENT"
        title={
          resource === "options"
            ? "Stock, kept in order."
            : resource === "bearings"
              ? "Your catalogue. Clearly organised."
              : resource === "brands"
                ? "The brands you work with."
                : "Your supply network."
        }
        subtitle={
          resource === "options"
            ? "Manage each bearing, brand and supplier combination. Exact stock is visible only to your team."
            : "Keep records accurate. Deactivate entries when they should no longer be offered."
        }
      >
        <Button variant="secondary" onClick={list.reload}>
          <RefreshCw size={15} />
          Refresh
        </Button>
        {canEdit && (
          <Button onClick={() => setEditor({})}>
            <Plus size={16} />
            Add {names[resource].toLowerCase()}
          </Button>
        )}
      </PageTitle>
      <nav className="tabs" aria-label="Catalogue sections">
        {tabs.map(([key, text]) => (
          <Link
            key={key}
            href={`/catalog/${key}`}
            className={resource === key ? "active" : ""}
          >
            {text}
          </Link>
        ))}
      </nav>
      <section className="card">
        <div className="filters">
          {resource !== "options" ? (
            <SearchBox
              value={search}
              onChange={(value) => {
                setSearch(value);
                setOffset(0);
              }}
              placeholder={`Search ${resource}…`}
            />
          ) : (
            <strong className="muted">Filter stock & options below</strong>
          )}
          <select
            aria-label="Visibility"
            value={active}
            onChange={(e) => {
              setActive(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All entries</option>
            <option value="true">Active only</option>
            <option value="false">Inactive only</option>
          </select>
        </div>
        {["bearings", "options"].includes(resource) && (
          <div className="advanced-filters">
            {resource === "options" && (
              <div className="field">
                <span>Bearing</span>
                <EntitySelect
                  name="bearing-filter"
                  resource="bearings"
                  initialId={initialBearing}
                  onChange={(value) => {
                    setBearing(value);
                    setOffset(0);
                  }}
                />
              </div>
            )}
            <div className="field">
              <span>Brand</span>
              <EntitySelect
                name="brand-filter"
                resource="brands"
                onChange={(value) => {
                  setBrand(value);
                  setOffset(0);
                }}
              />
            </div>
            <div className="field">
              <span>Supplier</span>
              <EntitySelect
                name="supplier-filter"
                resource="suppliers"
                onChange={(value) => {
                  setSupplier(value);
                  setOffset(0);
                }}
              />
            </div>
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
              columns={columns(resource)}
              onOpen={(row) => setSelected(row.id)}
              openLabel={(row) => `Open ${title(row)}`}
            />
            <Pager
              offset={offset}
              total={list.data.total}
              onChange={setOffset}
            />
          </>
        )}
      </section>
      {selected && (
        <Dialog
          title={`${names[resource]} details`}
          onClose={() => setSelected("")}
          wide
        >
          <Feedback
            error={detail.error}
            loading={detail.loading}
            retry={detail.reload}
          />
          {row && (
            <>
              <DetailGrid
                items={[
                  ["Name / number", title(row)],
                  [
                    "Visibility",
                    <Pill
                      key="visibility"
                      value={row.is_active ? "active" : "inactive"}
                    />,
                  ],
                  ["Created", date(row.created_at)],
                  ["Updated", date(row.updated_at)],
                  ...("stock" in row
                    ? ([
                        ["Stock quantity", number(row.stock)],
                        ["Brand", row.brand.name],
                        ["Supplier", row.supplier.name],
                        ["City", row.city],
                        ["Configuration", row.type],
                        ["Supplier part number", row.supplier_part_no],
                        ["Stock updated", date(row.stock_updated_at)],
                      ] as [string, React.ReactNode][])
                    : []),
                ]}
              />
              {"description" in row && row.description && (
                <p className="detail-note">{row.description}</p>
              )}
              {"notes" in row && row.notes && (
                <p className="detail-note">{row.notes}</p>
              )}
              {canEdit && (
                <div className="action-row">
                  <Button
                    variant="secondary"
                    onClick={() => setEditor({ row })}
                  >
                    Edit {names[resource].toLowerCase()}
                  </Button>
                  {"stock" in row && (
                    <Button onClick={() => setStock(row)}>Update stock</Button>
                  )}
                </div>
              )}
              {row.options && (
                <section className="detail-section">
                  <h3>Configurations & stock</h3>
                  <DataTable
                    rows={row.options}
                    columns={[
                      { title: "Brand", render: (o) => o.brand.name },
                      { title: "Supplier", render: (o) => o.supplier.name },
                      {
                        title: "Type / city",
                        render: (o) => (
                          <>
                            {o.type || "Standard"}
                            <small>{o.city || "No city set"}</small>
                          </>
                        ),
                      },
                      {
                        title: "Stock",
                        render: (o) =>
                          canEdit ? (
                            <button
                              className="table-link"
                              onClick={() => setStock(o)}
                            >
                              {number(o.stock)} · Edit
                            </button>
                          ) : (
                            number(o.stock)
                          ),
                      },
                      {
                        title: "Visibility",
                        render: (o) => (
                          <Pill value={o.is_active ? "active" : "inactive"} />
                        ),
                      },
                    ]}
                  />
                  <Link
                    className="button secondary"
                    href={`/catalog/options?bearing_id=${row.id}`}
                  >
                    Manage these options
                  </Link>
                </section>
              )}
              {"emails" in row && (
                <section className="detail-section">
                  <h3>Supplier contact emails</h3>
                  <p className="muted">
                    These are contact records. Quote notifications go to the
                    business inbox.
                  </p>
                  {row.emails.map((email) => (
                    <div className="email-row" key={email.id}>
                      <div>
                        <span>
                          {email.email}
                          <small className="muted">
                            {" "}
                            · {email.kind.toUpperCase()}
                          </small>
                        </span>
                        <div className="action-row">
                          <Pill
                            value={email.is_active ? "active" : "inactive"}
                          />
                          {canEdit && (
                            <Button
                              variant="quiet"
                              onClick={() =>
                                setEmailEdit({ supplier: row.id, email })
                              }
                            >
                              Edit
                            </Button>
                          )}
                        </div>
                      </div>
                    </div>
                  ))}
                  {canEdit && (
                    <Button
                      variant="secondary"
                      onClick={() => setEmailEdit({ supplier: row.id })}
                    >
                      <Plus size={14} />
                      Add email
                    </Button>
                  )}
                </section>
              )}
            </>
          )}
        </Dialog>
      )}
      {editor && (
        <Editor
          title={`${editor.row ? "Edit" : "Add"} ${names[resource].toLowerCase()}`}
          fields={fields(resource, editor.row)}
          initial={
            editor.row
              ? {
                  ...editor.row,
                  ...("stock" in editor.row
                    ? {
                        brand_id: editor.row.brand.id,
                        supplier_id: editor.row.supplier.id,
                      }
                    : {}),
                }
              : { stock: 0 }
          }
          onClose={() => setEditor(null)}
          onSave={async (values) => {
            if (resource === "suppliers" && !editor.row) {
              const contacts = String(values.contact_emails ?? "")
                .split(",")
                .map((email) => email.trim())
                .filter(Boolean);
              delete values.contact_emails;
              values.emails = contacts.map((email) => ({ email, kind: "to" }));
            }
            await mutate(
              `admin/${resource}${editor.row ? `/${editor.row.id}` : ""}`,
              editor.row ? "PATCH" : "POST",
              values,
            );
            changed();
            notify(`${names[resource]} saved.`);
          }}
        />
      )}
      {stock && (
        <Editor
          title={`Update stock · ${stock.bearing_number}`}
          fields={[
            {
              name: "stock",
              label: "Exact stock quantity",
              type: "number",
              min: 0,
              max: 100000000,
              required: true,
              hint: `${stock.brand.name} · ${stock.supplier.name}. Customers only see whether their requested quantity is available.`,
            },
          ]}
          initial={{ stock: stock.stock }}
          onClose={() => setStock(null)}
          onSave={async (values) => {
            await mutate(`admin/options/${stock.id}/stock`, "PATCH", values);
            changed();
            notify("Stock updated.");
          }}
        />
      )}
      {emailEdit && (
        <Editor
          title={emailEdit.email ? "Edit contact email" : "Add contact email"}
          fields={[
            ...(!emailEdit.email
              ? [
                  {
                    name: "email",
                    label: "Email",
                    type: "email",
                    required: true,
                  } as Field,
                ]
              : []),
            {
              name: "kind",
              label: "Contact type",
              type: "select",
              required: true,
              options: [
                { value: "to", label: "To" },
                { value: "cc", label: "Cc" },
              ],
            },
            ...(emailEdit.email
              ? [
                  {
                    name: "is_active",
                    label: "Active",
                    type: "checkbox",
                  } as Field,
                ]
              : []),
          ]}
          initial={emailEdit.email ? { ...emailEdit.email } : { kind: "to" }}
          onClose={() => setEmailEdit(null)}
          onSave={async (values) => {
            await mutate(
              `admin/suppliers/${emailEdit.supplier}/emails${emailEdit.email ? `/${emailEdit.email.id}` : ""}`,
              emailEdit.email ? "PATCH" : "POST",
              values,
            );
            changed();
            notify("Contact email saved.");
          }}
        />
      )}
    </>
  );
}
