import type { Metadata } from "next";
import { Geist_Mono, Inter } from "next/font/google";
import "./globals.css";
import "leaflet/dist/leaflet.css";
import QueryProvider from "@/components/providers/query-provider";

const inter = Inter({
  variable: "--font-inter-ui",
  subsets: ["latin"],
  weight: ["300", "400", "500", "600"],
});

const geistMono = Geist_Mono({
  variable: "--font-mdio-ui",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "KSPP DASHBOARD — Plant Disease AI",
  description:
    "Upload foto daun tanaman untuk mendeteksi apakah tanaman sehat atau terkena penyakit menggunakan AI.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <QueryProvider>{children}</QueryProvider>
      </body>
    </html>
  );
}
