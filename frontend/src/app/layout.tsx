import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AppShell } from "@/components/auth/app-shell";
import { AuthProvider } from "@/components/auth/auth-provider";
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
        <AuthProvider>
          <AppShell>{children}</AppShell>
        </AuthProvider>
      </body>
    </html>
  );
}
