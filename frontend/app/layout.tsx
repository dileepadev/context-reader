import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import "./globals.css";

export const metadata: Metadata = {
  title: "ContextReader",
  description: "Ask questions about your documents and see where every answer comes from.",
  robots: { index: false }, // a private tool, not a public page
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f2f8f6" },
    { media: "(prefers-color-scheme: dark)", color: "#0b1517" },
  ],
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
