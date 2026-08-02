import type { Metadata } from "next";
import type { ReactNode } from "react";
import Sidebar from "@/components/sidebar";
import "./globals.css";

export const metadata: Metadata = {
  title: "Fantasy IQ",
  description: "NFL fantasy football intelligence and analytics platform",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-neutral-100 text-neutral-950 antialiased">
        <Sidebar />

        <main className="mx-auto min-h-screen max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {children}
        </main>
      </body>
    </html>
  );
}
