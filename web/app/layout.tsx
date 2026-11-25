import { AuthProvider } from "@/components/AuthProvider";
import { AuthBoundary } from "@/components/AuthBoundary";
import "./globals.css";
import "./theme.css";

export const metadata = {
  title: "reTedAI",
  description: "AI-assisted case diagnosis",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>
          <AuthBoundary>{children}</AuthBoundary>
        </AuthProvider>
      </body>
    </html>
  );
}
