"use client";
import { useState } from "react";
import { Download, Upload } from "lucide-react";
import { useSession } from "@/components/session";
import {
  Button,
  Confirm,
  DataTable,
  DetailGrid,
  Dialog,
  Feedback,
  PageTitle,
  Pager,
  Pill,
} from "@/components/ui";
import { api, date, downloadCsv, label, number, useQuery } from "@/lib/api";
import type { ImportDetail, ImportRecord, Page } from "@/lib/types";

export default function Imports() {
  const { user, notify } = useSession();
  const canEdit = user?.role === "admin";
  const [offset, setOffset] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState("");
  const [confirming, setConfirming] = useState<"apply" | "revert" | null>(null);
  const list = useQuery<Page<ImportRecord>>(
    canEdit ? `admin/imports?limit=25&offset=${offset}` : null,
  );
  const detail = useQuery<ImportDetail>(
    canEdit && selected ? `admin/imports/${selected}` : null,
  );
  if (!canEdit)
    return (
      <Feedback error="Catalogue imports are available to administrators only." />
    );
  async function upload(file?: File) {
    if (!file) return;
    setError("");
    if (!/\.(csv|xlsx)$/i.test(file.name)) {
      setError("Choose a UTF-8 CSV or Excel .xlsx file.");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setError("The file must be 10 MB or smaller.");
      return;
    }
    const data = new FormData();
    data.append("file", file);
    setUploading(true);
    try {
      const result = await api<ImportDetail>("admin/imports", {
        method: "POST",
        body: data,
      });
      setSelected(result.id);
      list.reload();
      notify("File checked. Review the preview before applying.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setUploading(false);
    }
  }
  return (
    <>
      <PageTitle
        eyebrow="BULK CATALOGUE UPDATES"
        title="A considered update. In one upload."
        subtitle="Upload a catalogue file, review validation, then apply the changes. Uploading alone changes no stock."
      >
        <Button
          variant="secondary"
          onClick={() =>
            downloadCsv("stock-list-template.csv", [
              ["Item", "Brand", "Quantity", "Price"],
              ["6014-2Z NKE", "NKE", 14, 4000],
              ["NU208ECJ SKF", "SKF", 1, ""],
            ])
          }
        >
          <Download size={15} />
          Stock list template
        </Button>
        <Button
          variant="secondary"
          onClick={() =>
            downloadCsv("catalogue-template.csv", [
              [
                "bearing_number",
                "brand",
                "supplier",
                "type",
                "city",
                "supplier_part_no",
                "description",
                "stock",
                "price",
                "active",
              ],
              [
                "6205",
                "SKF",
                "",
                "2RS",
                "Lahore",
                "",
                "Deep groove ball bearing",
                25,
                3950,
                "yes",
              ],
            ])
          }
        >
          <Download size={15} />
          Full template
        </Button>
      </PageTitle>
      <section className="card">
        <div className="card-body">
          <label className="upload-zone">
            <Upload size={27} strokeWidth={1.5} />
            <strong>
              {uploading ? "Checking your file…" : "Choose your catalogue file"}
            </strong>
            <small>UTF-8 CSV or .xlsx · up to 10 MB · 100,000 rows</small>
            <input
              aria-label="Catalogue file"
              type="file"
              accept=".csv,.xlsx"
              disabled={uploading}
              onChange={(event) => {
                void upload(event.target.files?.[0]);
                event.target.value = "";
              }}
            />
          </label>
          <p className="muted" style={{ marginTop: 14, fontSize: 11 }}>
            Your stock list (Item, Brand, Quantity, Price) uploads as it is:
            &ldquo;6014-2Z NKE&rdquo; is saved as bearing 6014-2Z of brand NKE.
            Bearing number (or Item) and brand are required; new brands are
            created for you. Supplier is optional but must already exist when
            given. Rows with the same bearing + brand + supplier + type update
            the existing entry. Blank values keep existing information. Prices
            are visible only to your team, never to customers.
          </p>
          {error && (
            <p role="alert" className="form-error">
              {error}
            </p>
          )}
        </div>
      </section>
      <section className="card list-card">
        <div className="card-header">
          <div>
            <h2>Import history</h2>
            <p>Review previews and the changes already applied.</p>
          </div>
          <Button variant="quiet" onClick={list.reload}>
            Refresh
          </Button>
        </div>
        <Feedback
          error={list.error}
          loading={list.loading}
          retry={list.reload}
        />
        {list.data && (
          <>
            <DataTable
              rows={list.data.items}
              onOpen={(row) => setSelected(row.id)}
              columns={[
                {
                  title: "File",
                  render: (row) => (
                    <>
                      {row.filename}
                      <small>{date(row.created_at)}</small>
                    </>
                  ),
                },
                { title: "Rows", render: (row) => number(row.rows_total) },
                {
                  title: "Valid / errors",
                  render: (row) =>
                    `${number(row.rows_ok)} / ${number(row.rows_error)}`,
                },
                {
                  title: "Status",
                  render: (row) => <Pill value={row.status} />,
                },
                { title: "Applied", render: (row) => date(row.applied_at) },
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
      {selected && (
        <Dialog
          title={detail.data?.filename || "Import preview"}
          onClose={() => setSelected("")}
          wide
        >
          <Feedback
            error={detail.error}
            loading={detail.loading}
            retry={detail.reload}
          />
          {detail.data && (
            <>
              <DetailGrid
                items={[
                  ["Status", <Pill key="status" value={detail.data.status} />],
                  ["Uploaded", date(detail.data.created_at)],
                ]}
              />
              <div className="import-summary">
                <div>
                  Total rows<strong>{number(detail.data.rows_total)}</strong>
                </div>
                <div>
                  Valid rows<strong>{number(detail.data.rows_ok)}</strong>
                </div>
                <div>
                  Rows with errors
                  <strong>{number(detail.data.rows_error)}</strong>
                </div>
              </div>
              <DetailGrid
                items={Object.entries(detail.data.summary).map(
                  ([name, value]) =>
                    [label(name), number(value)] as [string, string],
                )}
              />
              {detail.data.errors.length > 0 && (
                <section className="detail-section">
                  <h3>Validation issues</h3>
                  <Button
                    variant="secondary"
                    onClick={() =>
                      downloadCsv("import-errors.csv", [
                        ["Line", "Column", "Message"],
                        ...detail.data!.errors.map((issue) => [
                          issue.line,
                          issue.column,
                          issue.message,
                        ]),
                      ])
                    }
                  >
                    <Download size={14} />
                    Download error report
                  </Button>
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>Line</th>
                          <th>Column</th>
                          <th>Issue</th>
                        </tr>
                      </thead>
                      <tbody>
                        {detail.data.errors.map((issue, index) => (
                          <tr key={index}>
                            <td>{issue.line}</td>
                            <td>{issue.column || "—"}</td>
                            <td style={{ whiteSpace: "normal" }}>
                              {issue.message}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="muted">
                    The backend reports up to the first 1,000 issues. Correct
                    the file and upload a new preview.
                  </p>
                </section>
              )}
              <div className="dialog-actions">
                {detail.data.status === "previewed" && (
                  <Button
                    disabled={
                      detail.data.rows_error > 0 || !detail.data.rows_ok
                    }
                    onClick={() => setConfirming("apply")}
                  >
                    Apply import
                  </Button>
                )}
                {detail.data.status === "applied" && (
                  <Button
                    variant="danger"
                    onClick={() => setConfirming("revert")}
                  >
                    Revert import
                  </Button>
                )}
              </div>
            </>
          )}
        </Dialog>
      )}
      {confirming && (
        <Confirm
          title={
            confirming === "apply"
              ? "Apply catalogue import"
              : "Revert catalogue import"
          }
          detail={
            confirming === "apply"
              ? "This will update the catalogue and stock using the validated rows. The backend revalidates before making changes."
              : "This restores the values replaced by the import. Only the most recent applied import can be reverted; the backend will enforce that rule."
          }
          danger={confirming === "revert"}
          onClose={() => setConfirming(null)}
          onConfirm={async () => {
            const result = await api<ImportDetail>(
              `admin/imports/${selected}/${confirming}`,
              { method: "POST" },
            );
            detail.reload();
            list.reload();
            if (result.status === "failed")
              throw new Error(
                "The import was not applied because validation changed. Close this confirmation and review the updated errors.",
              );
            notify(
              confirming === "apply" ? "Import applied." : "Import reverted.",
            );
          }}
        />
      )}
    </>
  );
}
