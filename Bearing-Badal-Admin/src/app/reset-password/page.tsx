import type { Metadata } from "next";
import { ResetPasswordForm } from "@/features/reset-password";

export const metadata: Metadata = { title: "Reset password" };

/** Opened from the "forgot password" email: /reset-password?token=... */
export default async function ResetPasswordPage({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const { token } = await searchParams;
  return <ResetPasswordForm token={typeof token === "string" ? token : ""} />;
}
