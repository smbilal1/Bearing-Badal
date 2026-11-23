import type { Metadata } from "next";
import localFont from "next/font/local";
import { SessionProvider } from "@/components/session";
import "./globals.css";

const sans = localFont({
  src: [
    { path: "./fonts/dm-sans-regular.ttf", weight: "400" },
    { path: "./fonts/dm-sans-semibold.ttf", weight: "600 800" },
  ],
  variable: "--font-sans",
  display: "swap",
});
const logo = localFont({
  src: "./fonts/dynapuff-semibold.ttf",
  variable: "--font-logo",
  weight: "600",
  display: "swap",
});
export const metadata: Metadata = {
  title: { default: "Bearing Badal · Admin", template: "%s · Bearing Badal" },
  description: "Bearing Badal business administration",
  robots: { index: false, follow: false },
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className={`${sans.variable} ${logo.variable}`}>
        <SessionProvider>{children}</SessionProvider>
      </body>
    </html>
  );
}
