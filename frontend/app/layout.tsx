import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Shoonya Algo Terminal",
  description: "NSE F&O Gainers & Losers trading terminal",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
