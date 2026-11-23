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
import type { Bearing, Customer, Page, Quote } from "@/lib/types";

export default function Overview() {
  const { user } = useSession();
  const quotes = useQuery<Page<Quote>>("admin/quotes?limit=6");
  const requested = useQuery<Page<Quote>>(
    "admin/quotes?status=requested&limit=1",
  );
  const trial = useQuery<Page<Customer>>(
    "admin/customers?status=trial&limit=4",
  );
  const expired = useQuery<Page<Customer>>(
    "admin/customers?status=trial_expired&limit=4",
  );
  const approved = useQuery<Page<Customer>>(
    "admin/customers?status=approved&limit=1",
  );
  const bearings = useQuery<Page<Bearing>>(
    "admin/bearings?is_active=true&limit=1",
  );
  const waiting =
    trial.data && expired.data
      ? trial.data.total + expired.data.total
      : undefined;
  const stats = [
    {
      text: "New quote requests",
      value: requested.data?.total,
      detail: "Ready for your team to review",
      icon: BookOpen,
      href: "/quotes?status=requested",
    },
    {
      text: "Awaiting approval",
      value: waiting,
      detail: `${expired.data ? number(expired.data.total) : "—"} accounts past their trial`,
      icon: UserCheck,
      href: "/customers?status=trial_expired",
    },
    {
      text: "Approved customers",
      value: approved.data?.total,
      detail: "Permanent customer access",
      icon: Users,
      href: "/customers?status=approved",
    },
    {
      text: "Active bearings",
      value: bearings.data?.total,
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
      <Feedback
        error={
          requested.error ||
          trial.error ||
          expired.error ||
          approved.error ||
          bearings.error
        }
        retry={() => {
          requested.reload();
          trial.reload();
          expired.reload();
          approved.reload();
          bearings.reload();
        }}
      />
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
          <Feedback
            error={quotes.error}
            loading={quotes.loading}
            retry={quotes.reload}
          />
          {quotes.data && (
            <DataTable
              rows={quotes.data.items}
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
          {(trial.loading || expired.loading) && <Feedback loading />}
          {trial.data &&
            expired.data &&
            ([...expired.data.items, ...trial.data.items].slice(0, 5).length ? (
              [...expired.data.items, ...trial.data.items]
                .slice(0, 5)
                .map((customer) => (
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
