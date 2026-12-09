import { Plus } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { ListFilters } from "@/components/admin/list-filters";
import { PageHeader } from "@/components/admin/page-header";
import { Pagination } from "@/components/admin/pagination";
import { StatusBadge } from "@/components/admin/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { listBots } from "@/lib/data/bots";
import { listProviderKeys } from "@/lib/data/provider-keys";
import { getTenant } from "@/lib/data/tenants";
import { formatDate, formatDateTime } from "@/lib/format";
import { PAGE_SIZE, parseListParams } from "@/lib/list-params";

import { TenantActions } from "../tenant-actions";
import { ProviderKeysCard } from "./provider-keys-card";

export const metadata: Metadata = { title: "Tenant · BOT Admin" };

const BOT_STATUSES = ["active", "inactive"] as const;

type Props = PageProps<"/admin/tenants/[tenantId]">;

export default function TenantPage({ params, searchParams }: Props) {
  return (
    <>
      <Suspense fallback={<HeaderSkeleton />}>
        <TenantOverview params={params} />
      </Suspense>

      <Suspense fallback={<Skeleton className="h-52 rounded-xl" />}>
        <ProviderKeys params={params} />
      </Suspense>

      <section className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-semibold tracking-tight">Bots</h2>
          <Suspense>
            <NewBotButton params={params} />
          </Suspense>
        </div>
        <Suspense>
          <ListFilters statuses={BOT_STATUSES} searchPlaceholder="Search bots…" />
        </Suspense>
        <Suspense fallback={<Skeleton className="h-56 rounded-xl" />}>
          <BotsTable params={params} searchParams={searchParams} />
        </Suspense>
      </section>
    </>
  );
}

async function TenantOverview({ params }: Pick<Props, "params">) {
  const tenant = await getTenant((await params).tenantId);
  const details = [
    { label: "Slug", value: <code className="font-mono text-xs">{tenant.slug}</code> },
    { label: "Contact email", value: tenant.contact_email ?? "—" },
    { label: "Created", value: formatDateTime(tenant.created_at) },
    { label: "Last updated", value: formatDateTime(tenant.updated_at) },
  ];

  return (
    <>
      <PageHeader
        crumbs={[{ label: "Tenants", href: "/admin/tenants" }, { label: tenant.name }]}
        title={
          <span className="flex items-center gap-3">
            {tenant.name}
            <StatusBadge status={tenant.status} />
          </span>
        }
        actions={<TenantActions tenant={tenant} variant="buttons" />}
      />
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Details</CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {details.map(({ label, value }) => (
              <div key={label} className="flex flex-col gap-1">
                <dt className="text-xs text-muted-foreground">{label}</dt>
                <dd className="truncate text-sm">{value}</dd>
              </div>
            ))}
          </dl>
        </CardContent>
      </Card>
    </>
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
              <TableRow>
                <TableCell colSpan={5} className="py-12 text-center text-muted-foreground">
                  {filtered ? "No bots match these filters." : "This tenant has no bots yet."}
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
      <Skeleton className="h-8 w-64" />
      <Skeleton className="h-28 rounded-xl" />
    </div>
  );
}
