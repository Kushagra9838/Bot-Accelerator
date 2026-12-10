import { Bot, MessagesSquare, type LucideIcon } from "lucide-react";
import Link from "next/link";

import { DailyBars } from "@/components/admin/daily-bars";
import { EmptyState } from "@/components/admin/empty-state";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatCompact } from "@/lib/format";
import type { PlatformStats } from "@/lib/types";
import { cn } from "@/lib/utils";

/** Visitor messages per day, and the busiest bots, for the platform or one tenant. */
export function ActivityCharts({
  stats,
  days,
  botHref,
}: {
  stats: PlatformStats;
  days: number;
  botHref: (bot: PlatformStats["top_bots"][number]) => string;
}) {
  const recent = stats.messages_by_day.reduce((sum, d) => sum + d.count, 0);
  return (
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Visitor messages</CardTitle>
            <CardDescription>Messages sent to bots per day, last {days} days (UTC).</CardDescription>
            <CardAction className="text-right">
              <div className="text-2xl font-semibold tracking-tight tabular-nums">{formatCompact(recent)}</div>
              <div className="text-xs text-muted-foreground">in {days} days</div>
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
            <CardDescription>By visitor messages, last {days} days.</CardDescription>
          </CardHeader>
          <CardContent className="flex-1">
            {stats.top_bots.length === 0 ? (
              <EmptyState icon={Bot} title="Nothing yet" description="Bots appear once they get messages." className="h-full" />
            ) : (
              <TopBots bots={stats.top_bots} botHref={botHref} />
            )}
          </CardContent>
        </Card>
      </div>
  );
}

export function StatCard({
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

function TopBots({
  bots,
  botHref,
}: {
  bots: PlatformStats["top_bots"];
  botHref: (bot: PlatformStats["top_bots"][number]) => string;
}) {
  const max = Math.max(...bots.map((b) => b.messages));
  return (
    <ol className="flex flex-col gap-1">
      {bots.map((bot) => (
        <li key={bot.bot_id}>
          <Link
            href={botHref(bot)}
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

export function OverviewSkeleton() {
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
