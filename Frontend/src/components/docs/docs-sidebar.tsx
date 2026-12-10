"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { DOCS_NAV, DOCS_PAGES } from "@/lib/docs-nav";
import { cn } from "@/lib/utils";

/** Section list on wide screens; a page picker on phones. */
export function DocsSidebar() {
  const pathname = usePathname();
  const router = useRouter();
  return (
    <>
      <nav aria-label="Documentation" className="hidden w-56 shrink-0 lg:block">
        <div className="sticky top-20 flex flex-col gap-6">
          {DOCS_NAV.map((group) => (
            <div key={group.group} className="flex flex-col gap-1">
              <p className="px-2 text-xs font-medium text-muted-foreground">{group.group}</p>
              {group.items.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={pathname === item.href ? "page" : undefined}
                  className={cn(
                    "rounded-md px-2 py-1.5 text-sm text-muted-foreground transition-colors hover:bg-muted hover:text-foreground",
                    pathname === item.href && "bg-muted font-medium text-foreground",
                  )}
                >
                  {item.title}
                </Link>
              ))}
            </div>
          ))}
        </div>
      </nav>
      <label className="flex flex-col gap-1.5 lg:hidden">
        <span className="text-xs font-medium text-muted-foreground">Jump to</span>
        <select
          className="h-9 rounded-lg border bg-background px-2.5 text-sm"
          value={pathname}
          onChange={(e) => router.push(e.target.value)}
        >
          {DOCS_PAGES.map((item) => (
            <option key={item.href} value={item.href}>
              {item.title}
            </option>
          ))}
        </select>
      </label>
    </>
  );
}
