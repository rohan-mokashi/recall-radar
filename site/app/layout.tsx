import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Recall Radar: who else is exposed when a supplier's part is recalled?",
  description:
    "Recall Radar reads NHTSA's official recall reports, finds the supplier behind each recall, and shows which other carmakers have recalled parts from the same supplier.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GB">
      <body>{children}</body>
    </html>
  );
}
