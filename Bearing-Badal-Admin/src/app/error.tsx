"use client";
import { Button } from "@/components/ui";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <main className="empty">
      <h1>Something interrupted this page.</h1>
      <p>
        Your changes may not have been saved. Reload the data before trying
        again.
      </p>
      <Button onClick={reset}>Try again</Button>
    </main>
  );
}
