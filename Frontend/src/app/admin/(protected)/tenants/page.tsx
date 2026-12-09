import { Building2, SearchX } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { EmptyState } from "@/components/admin/empty-state";
import { ListFilters } from "@/components/admin/list-filters";
import { PageHeader } from "@/components/admin/page-header";
import { Pagination } from "@/components/admin/pagination";
import { StatusBadge } from "@/components/admin/status-badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { listTenants } from "@/lib/data/tenants";
import { formatDate } from "@/lib/format";
import { PAGE_SIZE, parseListParams } from "@/lib/list-params";

import { NewTenantButton } from "./new-tenant-button";
import { TenantActions } from "./tenant-actions";

export const metadata: Metadata = { title: "Tenants · BOT Admin" };

const STATUSES = ["active", "suspended"] as const;

export default function TenantsPage({ searchParams }: PageProps<"/admin/tenants">) {
  return (
    <>
      <PageHeader
        crumbs={[{ label: "Tenants" }]}
        title="Tenants"
        description="Customer accounts and the bots they own."
        actions={<NewTenantButton />}
      />
      <Suspense>
        <ListFilters statuses={STATUSES} searchPlaceholder="Search name, slug or email…" />
      </Suspense>
      <Suspense fallback={<Skeleton className="h-72 rounded-xl" />}>
        <TenantsTable searchParams={searchParams} />
      </Suspense>
    </>
  );
}

async function TenantsTable({ searchParams }: Pick<PageProps<"/admin/tenants">, "searchParams">) {
  const raw = await searchParams;
  const params = parseListParams(raw, STATUSES);
  const { items, total } = await listTenants(params);
  const filtered = Boolean(params.search || params.status);

  return (
    <div className="flex flex-col gap-4">
      <Card className="overflow-hidden py-0">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="pl-4">Name</TableHead>
              <TableHead className="hidden md:table-cell">Contact</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="hidden sm:table-cell">Created</TableHead>
              <TableHead className="w-12 pr-4">
                <span className="sr-only">Actions</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={5} className="p-4 whitespace-normal">
                  {filtered ? (
                    <EmptyState
                      icon={SearchX}
                      title="No tenants match these filters"
                      description="Try a different search or status."
                      className="border-0 bg-transparent"
                      action={
                        <Button variant="outline" size="sm" render={<Link href="/admin/tenants" />}>
                          Clear filters
                        </Button>
                      }
                    />
                  ) : (
                    <EmptyState
                      icon={Building2}
                      title="No tenants yet"
                      description="A tenant is a customer account. Create one, add its provider keys, then build its bots."
                      className="border-0 bg-transparent"
                      action={<NewTenantButton />}
                    />
                  )}
                </TableCell>
              </TableRow>
            ) : (
              items.map((tenant) => (
                <TableRow key={tenant.id}>
                  <TableCell className="pl-4">
                    <Link href={`/admin/tenants/${tenant.id}`} className="font-medium hover:underline">
                      {tenant.name}
                    </Link>
                    <div className="text-xs text-muted-foreground">{tenant.slug}</div>
                  </TableCell>
                  <TableCell className="hidden text-muted-foreground md:table-cell">
                    {tenant.contact_email ?? "—"}
                  </TableCell>
                  <TableCell>
                    <StatusBadge status={tenant.status} />
                  </TableCell>
                  <TableCell className="hidden text-muted-foreground sm:table-cell">
                    {formatDate(tenant.created_at)}
                  </TableCell>
                  <TableCell className="pr-4 text-right">
                    <TenantActions tenant={tenant} variant="menu" />
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </Card>
      <Pagination pathname="/admin/tenants" searchParams={raw} page={params.page} pageSize={PAGE_SIZE} total={total} />
    </div>
  );
}
