import type { Metadata } from "next";
import { Archivo, Geist } from "next/font/google";
import { AppShell } from "@/components/shell/AppShell";
import { Providers } from "./providers";
import "./globals.css";

// next/font self-hosts these at build time, so the app works fully offline.
const inter = Geist({ variable: "--font-inter", subsets: ["latin"], display: "swap" });
// The width axis gives the timing-board figures their wide cut.
const archivo = Archivo({
  variable: "--font-archivo",
  subsets: ["latin"],
  axes: ["wdth"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "Daedalus X",
  description: "Veloira autonomous race engineering system",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${inter.variable} ${archivo.variable}`}>
      <body>
        <Providers>
          <AppShell>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}
