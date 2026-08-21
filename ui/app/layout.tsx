import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "MemoryOS",
  description:
    "Local-first, retrieval-grounded Q&A over your own files.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="h-full">{children}</body>
    </html>
  );
}