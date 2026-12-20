"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Brain, LogOut } from "lucide-react";
import { getSupabase } from "@/lib/supabase/client";
import { homeFor, useSession } from "@/lib/session";
import { cn } from "@/lib/utils";

const PUBLIC_LINKS = [
  { href: "/research", label: "Research" },
  { href: "/demo", label: "Try the model" },
  { href: "/chat", label: "Assistant" },
  { href: "/about", label: "About" },
];

export function SiteHeader() {
  const { user, profile, loading } = useSession();
  const pathname = usePathname();
  const router = useRouter();

  async function signOut() {
    await getSupabase().auth.signOut();
    router.push("/");
    router.refresh();
  }

  const links = [...PUBLIC_LINKS];
  if (profile) links.unshift({ href: homeFor(profile.role), label: "Dashboard" });

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-surface/90 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-6xl items-center gap-6 px-4">
        <Link href="/" className="flex items-center gap-2 font-semibold">
          <Brain className="size-5 text-brand" aria-hidden />
          NeuroScan AI
        </Link>
        <nav className="hidden flex-1 items-center gap-1 md:flex" aria-label="Main">
          {links.map((l) => (
            <Link
              key={l.href}
              href={l.href}
              className={cn(
                "rounded-md px-3 py-1.5 text-sm text-muted hover:bg-brand-soft hover:text-brand",
                pathname.startsWith(l.href) && "bg-brand-soft text-brand",
              )}
            >
              {l.label}
            </Link>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-2">
          {loading ? null : user ? (
            <>
              <span className="hidden text-sm text-muted sm:inline">
                {profile?.full_name || user.email}
                {profile && <span className="ml-1.5 rounded bg-brand-soft px-1.5 py-0.5 text-xs capitalize text-brand">{profile.role}</span>}
              </span>
              <button onClick={signOut} className="rounded-md p-2 text-muted hover:bg-brand-soft hover:text-brand" title="Sign out">
                <LogOut className="size-4" aria-hidden />
                <span className="sr-only">Sign out</span>
              </button>
            </>
          ) : (
            <>
              <Link href="/login" className="rounded-md px-3 py-1.5 text-sm text-muted hover:text-brand">
                Sign in
              </Link>
              <Link href="/signup" className="rounded-lg bg-brand px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-hover">
                Create account
              </Link>
            </>
          )}
        </div>
      </div>
      <nav className="flex gap-1 overflow-x-auto border-t border-border px-4 py-1 md:hidden" aria-label="Main mobile">
        {links.map((l) => (
          <Link key={l.href} href={l.href} className="whitespace-nowrap rounded-md px-2 py-1 text-xs text-muted">
            {l.label}
          </Link>
        ))}
      </nav>
    </header>
  );
}
