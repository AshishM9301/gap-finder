import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "gap-finder",
  description: "Local, privacy-first gap analysis.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
