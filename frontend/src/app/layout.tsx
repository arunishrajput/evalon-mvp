export const metadata = {
  title: "Evalon",
  description: "AI-native hackathon evaluation platform",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
