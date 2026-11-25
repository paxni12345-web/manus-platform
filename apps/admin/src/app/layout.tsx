import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import { ShieldAlert } from "lucide-react";
import { Banner } from "@agent/ui";

export const metadata: Metadata = {
  title: "Manus Admin Console",
  robots: { index: false, follow: false },
};

const NAV_ITEMS = [
  { href: "/", label: "Overview" },
  { href: "/users", label: "Users" },
  { href: "/orgs", label: "Orgs" },
  { href: "/tasks", label: "Tasks" },
  { href: "/sandboxes", label: "Sandboxes" },
  { href: "/costs", label: "Costs" },
  { href: "/flags", label: "Flags" },
  { href: "/moderation", label: "Moderation" },
  { href: "/system", label: "System" },
  { href: "/audit", label: "Audit" },
  { href: "/announcements", label: "Announcements" },
  { href: "/channels", label: "Channels" },
  { href: "/verification", label: "Verification" },
  { href: "/sandbox-pools", label: "Sandbox Pools" },
  { href: "/redteam", label: "Red Team" },
] as const;

export default function AdminRootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-bg font-sans text-text antialiased">
        <Banner
          variant="warning"
          dismissible={false}
          title="ADMIN MODE ACTIVE"
        >
          <span className="inline-flex items-center gap-1.5 text-xs">
            <ShieldAlert className="h-3.5 w-3.5" />
            All actions in this console are audited and require admin privileges.
          </span>
        </Banner>

        <div className="flex min-h-[calc(100vh-3.5rem)]">
          <aside className="w-56 shrink-0 border-r border-border bg-surface p-4">
            <div className="mb-4 text-sm font-bold tracking-tight text-text">
              Manus Ops Admin
            </div>
            <nav aria-label="Admin navigation" className="space-y-1">
              {NAV_ITEMS.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  className="block rounded-md px-3 py-1.5 text-sm text-text-muted transition-colors hover:bg-surface-elevated hover:text-text"
                >
                  {item.label}
                </Link>
              ))}
            </nav>
          </aside>

          <main className="flex-1 p-6">{children}</main>
        </div>
      </body>
    </html>
  );
}
