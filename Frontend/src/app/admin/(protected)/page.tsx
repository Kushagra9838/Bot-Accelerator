import {
  ArrowRight,
  ArrowUpRight,
  Bot,
  Building2,
  Check,
  FileText,
  MessagesSquare,
  type LucideIcon,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { DailyBars } from "@/components/admin/daily-bars";
import { EmptyState } from "@/components/admin/empty-state";
import { PageHeader } from "@/components/admin/page-header";
import { StatusBadge } from "@/components/admin/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { getCurrentAdmin } from "@/lib/auth/dal";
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
  const admin = await getCurrentAdmin();
  return <>Signed in as {admin.email}. Here&apos;s what&apos;s happening across the platform.</>;
}

async function Overview() {
  const stats = await getStats(DAYS);
  const recent = stats.messages_by_day.reduce((sum, d) => sum + d.count, 0);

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

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Visitor messages</CardTitle>
            <CardDescription>Messages sent to bots per day, last {DAYS} days (UTC).</CardDescription>
            <CardAction className="text-right">
              <div className="text-2xl font-semibold tracking-tight tabular-nums">{formatCompact(recent)}</div>
              <div className="text-xs text-muted-foreground">in {DAYS} days</div>
            </CardAction>
          </CardHeader>
          <CardContent>
            {recent === 0 ? (
              <EmptyState
                icon={MessagesSquare}
                title="No visitor messages yet"
                description="Activity shows up here once a bot is embedded on a site or called through the chat API."
                className="h-52"
              />
            ) : (
              <DailyBars data={stats.messages_by_day} unit="messages" />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Busiest bots</CardTitle>
            <CardDescription>By visitor messages, last {DAYS} days.</CardDescription>
          </CardHeader>
          <CardContent className="flex-1">
            {stats.top_bots.length === 0 ? (
              <EmptyState icon={Bot} title="Nothing yet" description="Bots appear once they get messages." className="h-full" />
            ) : (
              <TopBots bots={stats.top_bots} />
            )}
          </CardContent>
        </Card>
      </div>

      <GettingStarted stats={stats} />
    </>
  );
}

function StatCard({
  label,
  value,
  detail,
  icon: Icon,
  href,
}: {
  label: string;
  value: number;
  detail: string;
  icon: LucideIcon;
  href?: string;
}) {
  const body = (
    <Card className={cn("h-full", href && "transition-shadow hover:shadow-md")}>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardDescription className="text-[13px] font-medium">{label}</CardDescription>
        <span className="flex size-7 items-center justify-center rounded-md border bg-muted/50">
          <Icon className="size-3.5 text-muted-foreground" />
        </span>
      </CardHeader>
      <CardContent className="flex flex-col gap-1">
        <div className="text-3xl font-semibold tracking-tight tabular-nums">{formatCompact(value)}</div>
        <div className="text-xs text-muted-foreground">{detail}</div>
      </CardContent>
    </Card>
  );
  return href ? (
    <Link href={href} className="rounded-xl focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none">
      {body}
    </Link>
  ) : (
    body
  );
}

function TopBots({ bots }: { bots: PlatformStats["top_bots"] }) {
  const max = Math.max(...bots.map((b) => b.messages));
  return (
    <ol className="flex flex-col gap-1">
      {bots.map((bot) => (
        <li key={bot.bot_id}>
          <Link
            href={`/admin/tenants/${bot.tenant_id}/bots/${bot.bot_id}`}
            className="-mx-2 flex flex-col gap-1.5 rounded-lg px-2 py-2 transition-colors hover:bg-muted/60"
          >
            <div className="flex items-baseline justify-between gap-3">
              <span className="min-w-0 truncate text-sm font-medium">
                {bot.bot_name}
                <span className="font-normal text-muted-foreground"> · {bot.tenant_name}</span>
              </span>
              <span className="text-sm tabular-nums">{formatCompact(bot.messages)}</span>
            </div>
            <div className="h-1 overflow-hidden rounded-full bg-muted" aria-hidden>
              <div className="h-full rounded-full bg-foreground/80" style={{ width: `${(bot.messages / max) * 100}%` }} />
            </div>
          </Link>
        </li>
      ))}
    </ol>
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

function OverviewSkeleton() {
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-30 rounded-xl" />
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <Skeleton className="h-72 rounded-xl lg:col-span-2" />
        <Skeleton className="h-72 rounded-xl" />
      </div>
    </>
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
