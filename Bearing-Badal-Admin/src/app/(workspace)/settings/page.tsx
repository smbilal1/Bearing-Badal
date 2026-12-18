"use client";
import { useState } from "react";
import { ShieldCheck, Smartphone } from "lucide-react";
import { useSession } from "@/components/session";
import {
  Button,
  Confirm,
  DetailGrid,
  Feedback,
  PageTitle,
  mutate,
} from "@/components/ui";
import { ChangePassword } from "@/features/change-password";
import { useQuery } from "@/lib/api";

export default function Settings() {
  const { user, notify } = useSession();
  const config = useQuery<{ min_mobile_version: string | null }>(
    "admin/app-config",
  );
  const [version, setVersion] = useState("");
  const [pending, setPending] = useState(false);
  return (
    <>
      <PageTitle
        eyebrow="WORKSPACE SETTINGS"
        title="The essentials, in place."
        subtitle="Manage the minimum supported mobile version, review your admin access and change your password."
      />
      <div className="dashboard-grid">
        <section className="card">
          <div className="card-header">
            <div>
              <h2>
                <Smartphone size={18} /> Mobile compatibility
              </h2>
              <p>Older app versions will be asked to update before use.</p>
            </div>
          </div>
          <div className="card-body">
            <Feedback
              error={config.error}
              loading={config.loading}
              retry={config.reload}
            />
            {config.data && (
              <>
                <DetailGrid
                  items={[
                    [
                      "Current minimum",
                      config.data.min_mobile_version || "No minimum set",
                    ],
                  ]}
                />
                {user?.role === "admin" && (
                  <form
                    className="form-grid"
                    onSubmit={(event) => {
                      event.preventDefault();
                      setPending(true);
                    }}
                  >
                    <label className="field">
                      <span>New minimum version</span>
                      <input
                        placeholder="1.0.0"
                        aria-label="New minimum version"
                        required
                        pattern="\d+\.\d+\.\d+"
                        maxLength={14}
                        value={version}
                        onChange={(event) => setVersion(event.target.value)}
                      />
                      <small>
                        Use major.minor.patch. Confirm an update is available
                        before raising the minimum.
                      </small>
                    </label>
                    <Button type="submit">Update minimum version</Button>
                  </form>
                )}
              </>
            )}
          </div>
        </section>
        <section className="card">
          <div className="card-header">
            <h2>
              <ShieldCheck size={18} /> Your access
            </h2>
          </div>
          <div className="card-body">
            <DetailGrid
              items={[
                ["Name", user?.full_name],
                ["Email", user?.email],
                ["Role", user?.role === "admin" ? "Administrator" : "Staff"],
              ]}
            />
            <p className="detail-note">
              Administrators manage customers, approvals, catalogue, stock and
              imports. Staff can view customers and catalogue records and manage
              quote requests. Backend permissions are enforced for every
              operation.
            </p>
          </div>
        </section>
        <ChangePassword />
      </div>
      {pending && (
        <Confirm
          title="Update minimum app version"
          detail={`Customers using an app older than ${version} will have to update before continuing. Confirm this version is available to them.`}
          onClose={() => setPending(false)}
          onConfirm={async () => {
            await mutate("admin/app-config", "PUT", {
              min_mobile_version: version,
            });
            config.reload();
            notify("Minimum app version updated.");
          }}
        />
      )}
    </>
  );
}
