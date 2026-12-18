"use client";
import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  ArrowUpRight,
  BookOpen,
  Building2,
  ChevronsUpDown,
  CircleHelp,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Settings2,
  Upload,
  Users,
  X,
} from "lucide-react";
import { Brand } from "./brand";
import { useSession } from "./session";
import { Feedback } from "./ui";
import { load, useQuery } from "@/lib/api";
import { OVERVIEW_PATH, prefetchPage, warmWorkspace } from "@/lib/paths";
import type { Overview } from "@/lib/types";

const links = [
  { href: "/overview", text: "Overview", icon: LayoutDashboard },
  { href: "/quotes", text: "Quote requests", icon: BookOpen },
  { href: "/customers", text: "Customers", icon: Users },
  { href: "/catalog/bearings", text: "Bearings", icon: Package },
  { href: "/catalog/options", text: "Stock & prices", icon: Layers },
  { href: "/catalog/brands", text: "Brands", icon: Building2 },
  { href: "/catalog/suppliers", text: "Suppliers", icon: Building2 },
  { href: "/imports", text: "Catalogue imports", icon: Upload, admin: true },
  { href: "/settings", text: "App settings", icon: Settings2 },
];
export function Shell({ children }: { children: ReactNode }) {
  const { user, loading, signOut } = useSession();
  const path = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [user, loading, router]);
  // Once signed in, load the main screens in the background.
  const userId = user?.id;
  const overview = useQuery<Overview>(userId ? OVERVIEW_PATH : null);
  useEffect(() => {
    if (userId) void warmWorkspace();
  }, [userId]);
  useEffect(() => {
    if (!userId) return;
    const refresh = () => {
      if (document.visibilityState === "visible") void load(OVERVIEW_PATH, true);
    };
    window.addEventListener("focus", refresh);
    const timer = window.setInterval(refresh, 60_000);
    return () => {
      window.removeEventListener("focus", refresh);
      window.clearInterval(timer);
    };
  }, [userId]);
  const badges: Partial<Record<string, number>> = {
    "/quotes": overview.data?.new_requests ?? 0,
    "/customers":
      (overview.data?.trial ?? 0) + (overview.data?.trial_expired ?? 0),
  };
  if (loading || !user)
    return (
      <main className="full-loading">
        <Feedback loading />
      </main>
    );
  const section =
    links.find((link) => path.startsWith(link.href))?.text ??
    (path.includes("catalog") ? "Catalogue" : "Workspace");
  return (
    <div className="app-shell">
      {open && (
        <button
          className="nav-backdrop"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        />
      )}
      <aside className={`sidebar ${open ? "open" : ""}`}>
        <Link
          href="/overview"
          aria-label="Bearing Badal overview"
          onClick={() => setOpen(false)}
        >
          <Brand />
        </Link>
        <button
          className="icon-button mobile-close"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        >
          <X size={20} />
        </button>
        <div className="workspace-chip">
          <span className="workspace-icon">
            <Building2 size={17} />
          </span>
          <span>
            <strong>Business workspace</strong>
            <small>Administration</small>
          </span>
          <ChevronsUpDown size={14} />
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav aria-label="Main navigation">
          {links
            .filter((link) => !link.admin || user.role === "admin")
            .map(({ href, text, icon: Icon }) => {
              const badge = badges[href] ?? 0;
              return (
                <Link
                  key={href}
                  href={href}
                  className={path === href ? "nav-link active" : "nav-link"}
                  aria-current={path === href ? "page" : undefined}
                  onMouseEnter={() => prefetchPage(href)}
                  onFocus={() => prefetchPage(href)}
                  onClick={() => setOpen(false)}
                >
                  <Icon size={19} strokeWidth={1.7} />
                  {text}
                  {badge > 0 && (
                    <span className="nav-badge" aria-hidden="true">
                      {badge > 99 ? "99+" : badge}
                    </span>
                  )}
                </Link>
              );
            })}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-note">
            <CircleHelp size={18} />
            <div>
              <strong>One place. Every request.</strong>
              <small>Keep customer access and your catalogue up to date.</small>
            </div>
          </div>
          <div className="profile">
            <span className="avatar">
              {user.full_name.slice(0, 1).toUpperCase()}
            </span>
            <span>
              <strong>{user.full_name}</strong>
              <small>
                {user.role === "admin" ? "Administrator" : "Staff member"}
              </small>
            </span>
            <button
              className="icon-button"
              aria-label="Sign out"
              disabled={signingOut}
              onClick={async () => {
                setSigningOut(true);
                try {
                  await signOut();
                } catch {
                } finally {
                  setSigningOut(false);
                }
              }}
            >
              <LogOut size={18} />
            </button>
          </div>
        </div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <button
            className="icon-button mobile-menu"
            aria-label="Open navigation"
            onClick={() => setOpen(true)}
          >
            <Menu size={23} />
          </button>
          <span className="breadcrumb">
            Workspace <span>/</span> <strong>{section}</strong>
          </span>
          <span className="topbar-right">
            <span className="internal-tag">Internal workspace</span>
            <Link href="/quotes" className="topbar-link">
              View requests <ArrowUpRight size={15} />
            </Link>
          </span>
        </header>
        <main className="main-content">{children}</main>
        <footer className="workspace-footer">
          <span>Bearing Badal · Business operations</span>
          <span>Customer stock levels stay private.</span>
        </footer>
      </div>
    </div>
  );
}
