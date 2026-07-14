import "./globals.css";

export const metadata = {
  title: "Knowlify — Turn every video into knowledge.",
  description: "Upload any video. Understand it in minutes. Turn it into knowledge.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-neutral-50 text-neutral-900">{children}</body>
    </html>
  );
}
