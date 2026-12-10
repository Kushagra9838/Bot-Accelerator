import { AlertTriangle, Info, Lightbulb } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { DOCS_PAGES } from "@/lib/docs-nav";
import { cn } from "@/lib/utils";

const slug = (text: string) =>
  text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");

export function DocHeader({ title, lead }: { title: string; lead: ReactNode }) {
  return (
    <header className="flex flex-col gap-2 border-b pb-6">
      <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
      <p className="text-[15px] leading-relaxed text-muted-foreground">{lead}</p>
    </header>
  );
}

/** A section heading with a link to itself. */
export function H2({ children }: { children: string }) {
  const id = slug(children);
  return (
    <h2 id={id} className="group mt-6 scroll-mt-20 text-xl font-semibold tracking-tight">
      <a href={`#${id}`} className="hover:underline hover:decoration-muted-foreground/40 hover:underline-offset-4">
        {children}
      </a>
    </h2>
  );
}

export function H3({ children }: { children: ReactNode }) {
  return <h3 className="mt-2 text-base font-semibold">{children}</h3>;
}

export function P({ children }: { children: ReactNode }) {
  return <p className="text-[15px] leading-7 text-foreground/90">{children}</p>;
}

export function Ul({ children }: { children: ReactNode }) {
  return <ul className="ml-5 list-disc space-y-1.5 text-[15px] leading-7 text-foreground/90 marker:text-muted-foreground">{children}</ul>;
}

/** Inline code. */
export function C({ children }: { children: ReactNode }) {
  return <code className="rounded bg-muted px-1 py-0.5 font-mono text-[0.85em]">{children}</code>;
}

export function A({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link href={href} className="font-medium underline underline-offset-4 hover:text-foreground">
      {children}
    </Link>
  );
}

const CALLOUTS = {
  note: { icon: Info, className: "border-border bg-muted/40" },
  tip: { icon: Lightbulb, className: "border-border bg-muted/40" },
  warning: { icon: AlertTriangle, className: "border-amber-500/40 bg-amber-500/10" },
};

export function Callout({ type = "note", children }: { type?: keyof typeof CALLOUTS; children: ReactNode }) {
  const { icon: Icon, className } = CALLOUTS[type];
  return (
    <div className={cn("flex gap-3 rounded-lg border p-3 text-sm leading-6", className)}>
      <Icon className={cn("mt-1 size-4 shrink-0", type === "warning" ? "text-amber-600" : "text-muted-foreground")} />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

/** A simple table; `rows` are arrays of cells in `head` order. */
export function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="overflow-x-auto rounded-lg border">
      <table className="w-full text-sm">
        <thead className="bg-muted/50">
          <tr>
            {head.map((h) => (
              <th key={h} className="px-3 py-2 text-left text-xs font-medium whitespace-nowrap text-muted-foreground">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y">
          {rows.map((row, i) => (
            <tr key={i}>
              {row.map((cell, j) => (
                <td key={j} className="px-3 py-2 align-top leading-6">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Numbered how-to steps. */
export function Steps({ items }: { items: ReactNode[] }) {
  return (
    <ol className="flex flex-col gap-3">
      {items.map((item, i) => (
        <li key={i} className="flex gap-3 text-[15px] leading-7">
          <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full border text-xs font-medium tabular-nums">
            {i + 1}
          </span>
          <div className="min-w-0 text-foreground/90">{item}</div>
        </li>
      ))}
    </ol>
  );
}

/** Marks a step or section only owners can do. */
export function OwnerOnly() {
  return (
    <span className="ml-1 inline-flex items-center rounded-full border px-1.5 text-[11px] font-medium text-muted-foreground">
      Owners
    </span>
  );
}

/** Previous / next page links at the bottom of each page. */
export function PageNav({ href }: { href: string }) {
  const i = DOCS_PAGES.findIndex((p) => p.href === href);
  const prev = DOCS_PAGES[i - 1];
  const next = DOCS_PAGES[i + 1];
  return (
    <nav className="mt-8 grid gap-3 border-t pt-6 sm:grid-cols-2" aria-label="More docs">
      {prev ? (
        <Link href={prev.href} className="rounded-lg border p-3 transition-colors hover:bg-muted/50">
          <span className="text-xs text-muted-foreground">Previous</span>
          <span className="block text-sm font-medium">{prev.title}</span>
        </Link>
      ) : (
        <span />
      )}
      {next && (
        <Link href={next.href} className="rounded-lg border p-3 text-right transition-colors hover:bg-muted/50">
          <span className="text-xs text-muted-foreground">Next</span>
          <span className="block text-sm font-medium">{next.title}</span>
        </Link>
      )}
    </nav>
  );
}

/** The column every docs page is written in. */
export function Doc({ href, children }: { href: string; children: ReactNode }) {
  return (
    <article className="flex min-w-0 flex-1 flex-col gap-5">
      {children}
      <PageNav href={href} />
    </article>
  );
}
