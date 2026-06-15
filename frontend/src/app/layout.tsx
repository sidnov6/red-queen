import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { Sidebar } from "@/components/Sidebar";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "RED QUEEN — co-evolutionary AML sandbox",
  description:
    "An adversarial population invents novel laundering schemes; a deep-learning detector learns to catch them. Both co-evolve — the Red Queen dynamic.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full">
        <div className="flex min-h-screen">
          <Sidebar />
          <main className="flex-1 min-w-0 md:pl-[248px]">
            <div className="mx-auto max-w-[1400px] px-5 md:px-8 py-7">{children}</div>
          </main>
        </div>
      </body>
    </html>
  );
}
