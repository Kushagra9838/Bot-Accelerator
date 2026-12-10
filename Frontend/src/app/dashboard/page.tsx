import { ArrowUpRight, Bot, Check, FileText, MessagesSquare, Plus } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { PageHeader } from "@/components/admin/page-header";
import { ActivityCharts, OverviewSkeleton, StatCard } from "@/components/console/overview";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { requireTenantUser } from "@/lib/auth/dal";
import { listProviderKeys } from "@/lib/data/provider-keys";
import { getTenantStats } from "@/lib/data/team";
import { formatCompact } from "@/lib/format";
import type { PlatformStats } from "@/lib/types";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "Overview · BOT" };

const DAYS = 14;

export default function OverviewPage() {
  return (
    <>
      <PageHeader
        title="Overview"
        description={
          <Suspense fallback="Loading…">
            <Greeting />
          </Suspense>
        }
        actions={
          <Button render={<Link href="/dashboard/bots/new" />}>
            <Plus />
            New bot
          </Button>
        }
      />
      <Suspense fallback={<OverviewSkeleton />}>
        <Overview />
      </Suspense>
    </>
  );
}

async function Greeting() {
  const viewer = await requireTenantUser();
  return (
    <>
      Welcome back, {viewer.name.split(" ")[0]}. Here&apos;s how {viewer.tenant_name}&apos;s bots are doing.
    </>
  );
}

async function Overview() {
  const viewer = await requireTenantUser();
  const [stats, keys] = await Promise.all([getTenantStats(viewer.tenant_id, DAYS), listProviderKeys(viewer.tenant_id)]);
  const hasKey = keys.some((k) => k.configured);
  const recent = stats.messages_by_day.reduce((sum, d) => sum + d.count, 0);

  return (
    <>
      <SetupChecklist stats={stats} hasKey={hasKey} isOwner={viewer.role === "owner"} />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Bots"
          value={stats.bots.total}
          detail={`${stats.bots.active} active`}
          icon={Bot}
          href="/dashboard/bots"
        />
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
        <StatCard
          label={`Visitor messages · ${DAYS}d`}
          value={recent}
          detail="Sent to your bots"
          icon={MessagesSquare}
        />
      </div>

      <ActivityCharts stats={stats} days={DAYS} botHref={(bot) => `/dashboard/bots/${bot.bot_id}`} />
    </>
  );
}

function SetupChecklist({ stats, hasKey, isOwner }: { stats: PlatformStats; hasKey: boolean; isOwner: boolean }) {
  const steps = [
    {
      label: "Add an AI provider key",
      description: isOwner ? "Your OpenAI, Anthropic, Gemini or xAI key." : "An owner adds your OpenAI, Anthropic, Gemini or xAI key.",
      done: hasKey,
      href: "/dashboard/keys",
    },
    { label: "Create a bot", description: "Pick a model, write its instructions and style the widget.", done: stats.bots.total > 0, href: "/dashboard/bots/new" },
    { label: "Add knowledge", description: "Upload documents for the bot to answer from.", done: stats.documents.ready > 0, href: "/dashboard/bots" },
    { label: "Go live", description: "Paste the widget code on your site, or call the chat API.", done: stats.conversations > 0, href: "/dashboard/bots" },
  ];
  const completed = steps.filter((s) => s.done).length;
  if (completed === steps.length) return null;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Get set up</CardTitle>
        <CardDescription>
          {completed} of {steps.length} steps done.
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
                  {step.done ? (
                    step.label
                  ) : (
                    <Link href={step.href} className="inline-flex items-center gap-1 hover:underline">
                      {step.label}
                      <ArrowUpRight className="size-3.5" />
                    </Link>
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
