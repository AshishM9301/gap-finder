import type { Metadata } from "next";

import { PrivacyBanner } from "@/components/privacy-banner";
import { SessionBeacon } from "@/components/session-beacon";
import "../styles/globals.css";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: "gap-finder",
  description: "Local, privacy-first gap analysis for a resume and a job description.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <PrivacyBanner />
        <SessionBeacon />
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
