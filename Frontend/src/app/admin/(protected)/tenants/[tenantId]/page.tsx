import { Bot, Plus, SearchX } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { EmptyState } from "@/components/admin/empty-state";
import { ListFilters } from "@/components/admin/list-filters";
import { PageHeader } from "@/components/admin/page-header";
import { Pagination } from "@/components/admin/pagination";
import { StatusBadge } from "@/components/admin/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { listBots } from "@/lib/data/bots";
import { listProviderKeys } from "@/lib/data/provider-keys";
import { getTenant } from "@/lib/data/tenants";
import { formatDate, formatDateTime, initials } from "@/lib/format";
import { PAGE_SIZE, parseListParams } from "@/lib/list-params";
import { cn } from "@/lib/utils";

import { TenantActions } from "../tenant-actions";
import { ProviderKeysCard } from "./provider-keys-card";

export const metadata: Metadata = { title: "Tenant · BOT Admin" };

const BOT_STATUSES = ["active", "inactive"] as const;
const TABS = [
  { value: "bots", label: "Bots" },
  { value: "keys", label: "Provider keys" },
  { value: "details", label: "Details" },
] as const;
type Tab = (typeof TABS)[number]["value"];

type Props = PageProps<"/admin/tenants/[tenantId]">;

const tabOf = (raw: Record<string, string | string[] | undefined>): Tab =>
  TABS.find((t) => t.value === raw.tab)?.value ?? "bots";

export default function TenantPage({ params, searchParams }: Props) {
  return (
    <>
      <Suspense fallback={<HeaderSkeleton />}>
        <TenantHeader params={params} />
      </Suspense>

      <div className="flex flex-col gap-6">
        <Suspense fallback={<div className="h-10 border-b" />}>
          <TenantTabs params={params} searchParams={searchParams} />
        </Suspense>
        <Suspense fallback={<Skeleton className="h-56 rounded-xl" />}>
          <TabPanel params={params} searchParams={searchParams} />
        </Suspense>
      </div>
    </>
  );
}

async function TenantHeader({ params }: Pick<Props, "params">) {
  const tenant = await getTenant((await params).tenantId);
  return (
    <PageHeader
      crumbs={[{ label: "Tenants", href: "/admin/tenants" }, { label: tenant.name }]}
      title={
        <span className="flex items-center gap-4">
          <span className="flex size-12 shrink-0 items-center justify-center rounded-xl border bg-muted text-base font-semibold tracking-tight text-muted-foreground">
            {initials(tenant.name)}
          </span>
          <span className="flex min-w-0 flex-col gap-1">
            <span className="flex items-center gap-3">
              <span className="truncate">{tenant.name}</span>
              <StatusBadge status={tenant.status} />
            </span>
            <span className="truncate text-sm font-normal tracking-normal text-muted-foreground">
              <code className="font-mono text-xs">{tenant.slug}</code>
              {tenant.contact_email && <> · {tenant.contact_email}</>} · since {formatDate(tenant.created_at)}
            </span>
          </span>
        </span>
      }
      actions={<TenantActions tenant={tenant} variant="buttons" />}
    />
  );
}

async function TenantTabs({ params, searchParams }: Props) {
  const { tenantId } = await params;
  const active = tabOf(await searchParams);
  const [bots, keys] = await Promise.all([listBots(tenantId, { page: 1 }), listProviderKeys(tenantId)]);
  const counts: Partial<Record<Tab, number>> = {
    bots: bots.total,
    keys: keys.filter((k) => k.configured).length,
  };

  return (
    <nav aria-label="Tenant sections" className="flex gap-1 overflow-x-auto border-b">
      {TABS.map(({ value, label }) => (
        <Link
          key={value}
          href={value === "bots" ? `/admin/tenants/${tenantId}` : `/admin/tenants/${tenantId}?tab=${value}`}
          scroll={false}
          aria-current={value === active ? "page" : undefined}
          className={cn(
            "relative -mb-px flex shrink-0 items-center gap-2 border-b-2 border-transparent px-3 pt-1 pb-2.5 text-sm font-medium text-muted-foreground transition-colors hover:text-foreground",
            value === active && "border-foreground text-foreground",
          )}
        >
          {label}
          {counts[value] !== undefined && (
            <span className="rounded-full bg-muted px-1.5 py-px text-xs text-muted-foreground tabular-nums">
              {counts[value]}
            </span>
          )}
        </Link>
      ))}
    </nav>
  );
}

async function TabPanel({ params, searchParams }: Props) {
  const tab = tabOf(await searchParams);
  if (tab === "keys") return <ProviderKeys params={params} />;
  if (tab === "details") return <TenantDetails params={params} />;
  return (
    <section className="flex flex-col gap-4" aria-label="Bots">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Suspense>
          <ListFilters statuses={BOT_STATUSES} searchPlaceholder="Search bots…" />
        </Suspense>
        <NewBotButton params={params} />
      </div>
      <BotsTable params={params} searchParams={searchParams} />
    </section>
  );
}

async function TenantDetails({ params }: Pick<Props, "params">) {
  const tenant = await getTenant((await params).tenantId);
  const details = [
    { label: "Name", value: tenant.name },
    { label: "Slug", value: <code className="font-mono text-xs">{tenant.slug}</code> },
    { label: "Contact email", value: tenant.contact_email ?? "—" },
    { label: "Status", value: <StatusBadge status={tenant.status} /> },
    { label: "Created", value: formatDateTime(tenant.created_at) },
    { label: "Last updated", value: formatDateTime(tenant.updated_at) },
    { label: "Tenant ID", value: <code className="font-mono text-xs">{tenant.id}</code> },
  ];

  return (
    <Card>
      <CardHeader className="border-b">
        <CardTitle>Details</CardTitle>
        <CardDescription>Account information for this tenant. Use Edit above to change it.</CardDescription>
      </CardHeader>
      <CardContent>
        <dl className="divide-y">
          {details.map(({ label, value }) => (
            <div key={label} className="grid gap-1 py-3 first:pt-0 last:pb-0 sm:grid-cols-[200px_1fr] sm:items-center">
              <dt className="text-sm text-muted-foreground">{label}</dt>
              <dd className="min-w-0 truncate text-sm">{value}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}

async function ProviderKeys({ params }: Pick<Props, "params">) {
  const { tenantId } = await params;
  const keys = (await listProviderKeys(tenantId)).map((key) => ({
    ...key,
    updatedLabel: key.updated_at ? formatDateTime(key.updated_at) : null,
  }));
  return <ProviderKeysCard tenantId={tenantId} keys={keys} />;
}

async function NewBotButton({ params }: Pick<Props, "params">) {
  const { tenantId } = await params;
  return (
    <Button render={<Link href={`/admin/tenants/${tenantId}/bots/new`} />}>
      <Plus />
      New bot
    </Button>
  );
}

async function BotsTable({ params, searchParams }: Props) {
  const { tenantId } = await params;
  const raw = await searchParams;
  const list = parseListParams(raw, BOT_STATUSES);
  const { items, total } = await listBots(tenantId, list);
  const filtered = Boolean(list.search || list.status);

  return (
    <div className="flex flex-col gap-4">
      <Card className="overflow-hidden py-0">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="pl-4">Name</TableHead>
              <TableHead className="hidden md:table-cell">Model</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="hidden sm:table-cell">Knowledge</TableHead>
              <TableHead className="hidden pr-4 sm:table-cell">Created</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={5} className="p-4 whitespace-normal">
                  {filtered ? (
                    <EmptyState
                      icon={SearchX}
                      title="No bots match these filters"
                      description="Try a different search or status."
                      className="border-0 bg-transparent"
                      action={
                        <Button variant="outline" size="sm" render={<Link href={`/admin/tenants/${tenantId}`} />}>
                          Clear filters
                        </Button>
                      }
                    />
                  ) : (
                    <EmptyState
                      icon={Bot}
                      title="No bots yet"
                      description="Create a bot, give it a model and knowledge, then embed it on the tenant's site."
                      className="border-0 bg-transparent"
                      action={<NewBotButton params={params} />}
                    />
                  )}
                </TableCell>
              </TableRow>
            ) : (
              items.map((bot) => (
                <TableRow key={bot.id}>
                  <TableCell className="pl-4">
                    <Link href={`/admin/tenants/${tenantId}/bots/${bot.id}`} className="font-medium hover:underline">
                      {bot.name}
                    </Link>
                    {bot.description && (
                      <div className="max-w-xs truncate text-xs text-muted-foreground">{bot.description}</div>
                    )}
                  </TableCell>
                  <TableCell className="hidden text-muted-foreground md:table-cell">
                    <span className="font-mono text-xs">{bot.config.model.model}</span>
                  </TableCell>
                  <TableCell>
                    <StatusBadge status={bot.status} />
                  </TableCell>
                  <TableCell className="hidden text-muted-foreground sm:table-cell">
                    {bot.config.rag.enabled ? `On · top ${bot.config.rag.top_k}` : "Off"}
                  </TableCell>
                  <TableCell className="hidden pr-4 text-muted-foreground sm:table-cell">
                    {formatDate(bot.created_at)}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </Card>
      <Pagination
        pathname={`/admin/tenants/${tenantId}`}
        searchParams={raw}
        page={list.page}
        pageSize={PAGE_SIZE}
        total={total}
      />
    </div>
  );
}

function HeaderSkeleton() {
  return (
    <div className="flex flex-col gap-4">
      <Skeleton className="h-4 w-40" />
      <div className="flex items-center gap-4">
        <Skeleton className="size-12 rounded-xl" />
        <div className="flex flex-col gap-2">
          <Skeleton className="h-7 w-56" />
          <Skeleton className="h-4 w-72" />
        </div>
      </div>
    </div>
  );
}
