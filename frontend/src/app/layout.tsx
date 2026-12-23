import type { Metadata } from "next";
import "./globals.css";
import { Navbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "Lallooji & Sons — Vista Dome Tourism Experiences | Rann Utsav, Dhordo",
  description:
    "Book panoramic Vista Dome coach seats for Dholavira and White Rann Sunset experiences at Rann Utsav, Dhordo.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#fbf8f3] text-[#0d1523] antialiased selection:bg-[#b8502c]/20">
        <Navbar />
        {children}
      </body>
    </html>
  );
}
