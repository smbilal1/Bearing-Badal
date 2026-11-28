"use client";
import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Package,
  UserCheck,
  Users,
} from "lucide-react";
import { useSession } from "@/components/session";
import { DataTable, Empty, Feedback, PageTitle, Pill } from "@/components/ui";
import { date, number, useQuery } from "@/lib/api";
import { OVERVIEW_PATH } from "@/lib/paths";
import type { Overview as OverviewData } from "@/lib/types";

export default function Overview() {
  const { user } = useSession();
  // Everything on this page comes from one request (GET admin/overview).
  const overview = useQuery<OverviewData>(OVERVIEW_PATH);
  const data = overview.data;
  const waiting = data ? data.trial + data.trial_expired : undefined;
  const stats = [
    {
      text: "New quote requests",
      value: data?.new_requests,
      detail: "Ready for your team to review",
      icon: BookOpen,
      href: "/quotes?status=requested",
    },
    {
      text: "Awaiting approval",
      value: waiting,
      detail: `${data ? number(data.trial_expired) : "—"} accounts past their trial`,
      icon: UserCheck,
      href: "/customers?status=trial_expired",
    },
    {
      text: "Approved customers",
      value: data?.approved_customers,
      detail: "Permanent customer access",
      icon: Users,
      href: "/customers?status=approved",
    },
    {
      text: "Active bearings",
      value: data?.active_bearings,
      detail: "Available in your catalogue",
      icon: Package,
      href: "/catalog/bearings",
    },
  ];
  return (
    <>
      <PageTitle
        eyebrow="YOUR WORKSPACE, AT A GLANCE"
        title={`Good to see you${user?.full_name ? `, ${user.full_name.split(" ")[0]}` : ""}.`}
        subtitle="A clear view of what needs your attention today."
      >
        <Link className="button secondary" href="/quotes">
          Open requests <ArrowUpRight size={16} />
        </Link>
      </PageTitle>
      <Feedback error={overview.error} retry={overview.reload} />
      <div className="stats-grid">
        {stats.map(({ text, value, detail, icon: Icon, href }) => (
          <Link href={href} key={text} className="card stat-card">
            <div className="stat-top">
              {text}
              <Icon size={17} strokeWidth={1.5} />
            </div>
            <strong className="stat-number">{number(value)}</strong>
            <p className="stat-detail">{detail}</p>
          </Link>
        ))}
      </div>
      <section className="overview-banner">
        <div>
          <h2>A little attention goes a long way.</h2>
          <p>Review new requests, approve customers and keep stock current.</p>
        </div>
        <Link href="/customers" className="button primary">
          Manage customers <ArrowRight size={16} />
        </Link>
      </section>
      <div className="dashboard-grid">
        <section className="card">
          <div className="card-header">
            <div>
              <h2>Recent requests</h2>
              <p>The latest activity from your customers.</p>
            </div>
            <Link href="/quotes">
              View all <ArrowUpRight size={12} />
            </Link>
          </div>
          <Feedback loading={overview.loading} />
          {data && (
            <DataTable
              rows={data.recent_quotes}
              columns={[
                {
                  title: "Request",
                  render: (row) => (
                    <Link
                      className="table-link"
                      href={`/quotes?open=${row.id}`}
                    >
                      {row.reference}
                      <small>
                        {row.bearing_number} · {row.brand}
                      </small>
                    </Link>
                  ),
                },
                {
                  title: "Customer",
                  render: (row) => (
                    <>
                      {row.customer_company || row.customer_email}
                      <small>{date(row.created_at)}</small>
                    </>
                  ),
                },
                {
                  title: "Status",
                  render: (row) => <Pill value={row.status} />,
                },
              ]}
            />
          )}
        </section>
        <section className="card">
          <div className="card-header">
            <div>
              <h2>Account approvals</h2>
              <p>Help your customers keep moving.</p>
            </div>
            <Link href="/customers">
              View all <ArrowUpRight size={12} />
            </Link>
          </div>
          <Feedback loading={overview.loading} />
          {data &&
            (data.awaiting_approval.length ? (
              data.awaiting_approval.map((customer) => (
                <Link
                  key={customer.id}
                  href={`/customers?open=${customer.id}`}
                  className="approval-row"
                >
                  <span className="approval-avatar">
                    {(customer.company_name || customer.email)
                      .slice(0, 1)
                      .toUpperCase()}
                  </span>
                  <div>
                    <strong>{customer.company_name || customer.email}</strong>
                    <small>{customer.contact_name || customer.email}</small>
                  </div>
                  <Pill value={customer.access_status} />
                </Link>
              ))
            ) : (
              <Empty
                title="You're all caught up"
                detail="Accounts awaiting approval will appear here."
              />
            ))}
        </section>
      </div>
    </>
  );
}
