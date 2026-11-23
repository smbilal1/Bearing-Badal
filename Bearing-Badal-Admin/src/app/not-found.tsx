import Link from "next/link";
export default function NotFound() {
  return (
    <main className="empty">
      <h1>Page not found</h1>
      <p>This page is no longer available.</p>
      <Link href="/overview" className="button primary">
        Back to workspace
      </Link>
    </main>
  );
}
