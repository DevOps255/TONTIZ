import type { Metadata } from "next";
import assets from "../content/assets.json";

export const metadata: Metadata = { title: "Tontine" };
export const viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <head>
        {assets.css.map((href) => <link key={href} rel="stylesheet" href={href} />)}
      </head>
      {/* Attributes expected by the template scripts, which also edit body classes */}
      <body id="body" data-spy="scroll" data-target=".header" suppressHydrationWarning>
        {children}
      </body>
    </html>
  );
}
