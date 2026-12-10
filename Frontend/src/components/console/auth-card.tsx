import { Bot, MessagesSquare, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

/** The centred card used by the sign-in and invite pages. The admin variant is always dark and marked
 * "restricted", so it can't be mistaken for the tenant sign-in. */
export function AuthCard({
  area,
  title,
  subtitle,
  footer,
  children,
}: {
  area: "admin" | "tenant";
  title: string;
  subtitle: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
}) {
  const Icon = area === "admin" ? Bot : MessagesSquare;
  return (
    <main
      className={cn(
        "relative flex flex-1 items-center justify-center overflow-hidden px-4 py-12",
        // `dark` re-themes this page only, whatever the visitor's theme.
        area === "admin" ? "dark bg-background text-foreground" : "bg-muted/30",
      )}
    >
      <div
        className="pointer-events-none absolute inset-0 bg-dot-grid [mask-image:radial-gradient(ellipse_at_center,black_20%,transparent_70%)]"
        aria-hidden
      />
      <div className="relative flex w-full max-w-sm flex-col gap-8">
        <div className="flex flex-col items-center gap-4 text-center">
          {area === "admin" && (
            <span className="inline-flex items-center gap-1.5 rounded-full border bg-muted/50 px-2.5 py-1 text-xs font-medium text-muted-foreground">
              <ShieldCheck className="size-3.5" />
              Platform admin · Restricted
            </span>
          )}
          <span className="flex size-11 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-lg shadow-black/10">
            <Icon className="size-5" />
          </span>
          <div className="flex flex-col gap-1">
            <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
            <p className="text-sm text-muted-foreground">{subtitle}</p>
          </div>
        </div>
        <Card className="shadow-xl shadow-black/[0.04] [--card-spacing:--spacing(6)]">
          <CardHeader className="sr-only">
            <CardTitle>{title}</CardTitle>
            <CardDescription>{subtitle}</CardDescription>
          </CardHeader>
          <CardContent>{children}</CardContent>
        </Card>
        {footer && <div className="text-center text-sm text-muted-foreground">{footer}</div>}
      </div>
    </main>
  );
}
