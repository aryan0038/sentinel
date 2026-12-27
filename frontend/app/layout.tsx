import "./globals.css";
import type { Metadata } from "next";
import CursorGlow from "@/components/CursorGlow";

export const metadata: Metadata = {
  title: "SENTINEL — Explainable Cloud Threat Intelligence",
  description: "See the anomaly. Understand the threat. Explainable anomaly detection on AWS CloudTrail logs.",
  authors: [{ name: "Sujal Das" }],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&family=Space+Grotesk:wght@400;500;600&display=swap" rel="stylesheet" />
      </head>
      <body className="bg-ink font-sans text-text antialiased">
        <CursorGlow />
        {children}
      </body>
    </html>
  );
}