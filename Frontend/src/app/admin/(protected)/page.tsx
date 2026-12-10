import {
  ArrowRight,
  ArrowUpRight,
  Bot,
  Building2,
  Check,
  FileText,
  MessagesSquare,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { EmptyState } from "@/components/admin/empty-state";
import { PageHeader } from "@/components/admin/page-header";
import { StatusBadge } from "@/components/admin/status-badge";
import { ActivityCharts, OverviewSkeleton, StatCard } from "@/components/console/overview";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { requireAdmin } from "@/lib/auth/dal";
import { getStats } from "@/lib/data/stats";
import { listTenants } from "@/lib/data/tenants";
import { formatCompact, formatDate, initials } from "@/lib/format";
import type { PlatformStats } from "@/lib/types";
import { cn } from "@/lib/utils";

import { NewTenantButton } from "./tenants/new-tenant-button";

export const metadata: Metadata = { title: "Dashboard · BOT Admin" };

const DAYS = 14;

export default function DashboardPage() {
  return (
    <>
      <PageHeader
        title="Overview"
        description={
          <Suspense fallback="Loading…">
            <Greeting />
          </Suspense>
        }
        actions={<NewTenantButton />}
      />

      <Suspense fallback={<OverviewSkeleton />}>
        <Overview />
      </Suspense>

      <Card>
        <CardHeader>
          <CardTitle>Recent tenants</CardTitle>
          <CardDescription>The five most recently created customer accounts.</CardDescription>
          <CardAction>
            <Button variant="outline" size="sm" render={<Link href="/admin/tenants" />}>
              View all
              <ArrowRight />
            </Button>
          </CardAction>
        </CardHeader>
        <CardContent>
          <Suspense fallback={<Skeleton className="h-40" />}>
            <RecentTenants />
          </Suspense>
        </CardContent>
      </Card>
    </>
  );
}

async function Greeting() {
  const admin = await requireAdmin();
  return <>Signed in as {admin.email}. Here&apos;s what&apos;s happening across the platform.</>;
}

async function Overview() {
  const stats = await getStats(DAYS);

  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Tenants"
          value={stats.tenants.total}
          detail={`${stats.tenants.active} active · ${stats.tenants.suspended} suspended`}
          icon={Building2}
          href="/admin/tenants"
        />
        <StatCard label="Bots" value={stats.bots.total} detail={`${stats.bots.active} active`} icon={Bot} />
        <StatCard
          label="Documents"
          value={stats.documents.total}
          detail={
            stats.documents.failed > 0
              ? `${stats.documents.ready} ready · ${stats.documents.failed} failed`
              : `${stats.documents.ready} ready`
          }
          icon={FileText}
        />
        <StatCard
          label="Conversations"
          value={stats.conversations}
          detail={`${formatCompact(stats.messages)} messages in total`}
          icon={MessagesSquare}
        />
      </div>

      <ActivityCharts stats={stats} days={DAYS} botHref={(bot) => `/admin/tenants/${bot.tenant_id}/bots/${bot.bot_id}`} />

      <GettingStarted stats={stats} />
    </>
  );
}

function GettingStarted({ stats }: { stats: PlatformStats }) {
  const steps = [
    { label: "Create a tenant", description: "A customer account that owns bots and provider keys.", done: stats.tenants.total > 0, href: "/admin/tenants" },
    { label: "Build a bot", description: "Pick a model, write a system prompt and style the widget.", done: stats.bots.total > 0 },
    { label: "Add knowledge", description: "Upload documents for the bot to answer from.", done: stats.documents.ready > 0 },
    { label: "Get a first conversation", description: "Embed the widget or call the chat API.", done: stats.conversations > 0 },
  ];
  const completed = steps.filter((s) => s.done).length;
  if (completed === steps.length) return null;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Getting started</CardTitle>
        <CardDescription>
          {completed} of {steps.length} steps done. Finish setup to see your first conversations here.
        </CardDescription>
        <CardAction>
          <div className="h-1.5 w-28 overflow-hidden rounded-full bg-muted" aria-hidden>
            <div className="h-full rounded-full bg-foreground" style={{ width: `${(completed / steps.length) * 100}%` }} />
          </div>
        </CardAction>
      </CardHeader>
      <CardContent>
        <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {steps.map((step, i) => (
            <li key={step.label} className={cn("flex gap-3 rounded-lg border p-3", step.done && "bg-muted/40")}>
              <span
                className={cn(
                  "flex size-6 shrink-0 items-center justify-center rounded-full border text-xs font-medium tabular-nums",
                  step.done ? "border-foreground bg-foreground text-background" : "text-muted-foreground",
                )}
              >
                {step.done ? <Check className="size-3.5" /> : i + 1}
              </span>
              <div className="flex min-w-0 flex-col gap-0.5">
                <span className={cn("text-sm font-medium", step.done && "text-muted-foreground line-through")}>
                  {step.href && !step.done ? (
                    <Link href={step.href} className="inline-flex items-center gap-1 hover:underline">
                      {step.label}
                      <ArrowUpRight className="size-3.5" />
                    </Link>
                  ) : (
                    step.label
                  )}
                </span>
                <span className="text-xs text-muted-foreground">{step.description}</span>
              </div>
            </li>
          ))}
        </ol>
      </CardContent>
    </Card>
  );
}

async function RecentTenants() {
  const { items } = await listTenants({ page: 1 });
  if (items.length === 0) {
    return (
      <EmptyState
        icon={Building2}
        title="No tenants yet"
        description="Create the first customer account to start building bots."
        action={<NewTenantButton />}
      />
    );
  }
  return (
    <ul className="divide-y">
      {items.slice(0, 5).map((tenant) => (
        <li key={tenant.id}>
          <Link
            href={`/admin/tenants/${tenant.id}`}
            className="-mx-2 flex items-center justify-between gap-4 rounded-lg px-2 py-3 transition-colors hover:bg-muted/60"
          >
            <div className="flex min-w-0 items-center gap-3">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-lg border bg-muted text-xs font-semibold text-muted-foreground">
                {initials(tenant.name)}
              </span>
              <div className="min-w-0">
                <div className="truncate font-medium">{tenant.name}</div>
                <div className="truncate text-xs text-muted-foreground">
                  {tenant.slug} · created {formatDate(tenant.created_at)}
                </div>
              </div>
            </div>
            <StatusBadge status={tenant.status} />
          </Link>
        </li>
      ))}
    </ul>
  );
}
