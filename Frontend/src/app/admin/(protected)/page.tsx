import { ArrowRight, Building2, CircleCheck, CirclePause } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { PageHeader } from "@/components/admin/page-header";
import { StatusBadge } from "@/components/admin/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { getCurrentAdmin } from "@/lib/auth/dal";
import { countTenants, listTenants } from "@/lib/data/tenants";
import { formatDate } from "@/lib/format";

export const metadata: Metadata = { title: "Dashboard · BOT Admin" };

export default function DashboardPage() {
  return (
    <>
      <PageHeader title="Dashboard" description={<Suspense fallback="Loading…"><Greeting /></Suspense>} />
      <Suspense fallback={<StatsSkeleton />}>
        <Stats />
      </Suspense>
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div className="flex flex-col gap-1">
            <CardTitle>Recent tenants</CardTitle>
            <CardDescription>The five most recently created tenants.</CardDescription>
          </div>
          <Button variant="outline" size="sm" render={<Link href="/admin/tenants" />}>
            View all
            <ArrowRight />
          </Button>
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
  return <>Signed in as {admin.email}</>;
}

async function Stats() {
  const [total, active, suspended] = await Promise.all([
    countTenants(),
    countTenants("active"),
    countTenants("suspended"),
  ]);
  const stats = [
    { label: "Total tenants", value: total, icon: Building2 },
    { label: "Active", value: active, icon: CircleCheck },
    { label: "Suspended", value: suspended, icon: CirclePause },
  ];
  return (
    <div className="grid gap-4 sm:grid-cols-3">
      {stats.map(({ label, value, icon: Icon }) => (
        <Card key={label}>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardDescription>{label}</CardDescription>
            <Icon className="size-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-semibold tabular-nums">{value}</div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function StatsSkeleton() {
  return (
    <div className="grid gap-4 sm:grid-cols-3">
      {[0, 1, 2].map((i) => (
        <Skeleton key={i} className="h-28 rounded-xl" />
      ))}
    </div>
  );
}

async function RecentTenants() {
  const { items } = await listTenants({ page: 1 });
  if (items.length === 0) {
    return (
      <p className="py-6 text-center text-sm text-muted-foreground">
        No tenants yet.{" "}
        <Link href="/admin/tenants" className="font-medium text-foreground underline-offset-4 hover:underline">
          Create the first one
        </Link>
      </p>
    );
  }
  return (
    <ul className="divide-y">
      {items.slice(0, 5).map((tenant) => (
        <li key={tenant.id}>
          <Link
            href={`/admin/tenants/${tenant.id}`}
            className="-mx-2 flex items-center justify-between gap-4 rounded-md px-2 py-3 hover:bg-muted/50"
          >
            <div className="min-w-0">
              <div className="truncate font-medium">{tenant.name}</div>
              <div className="truncate text-xs text-muted-foreground">
                {tenant.slug} · created {formatDate(tenant.created_at)}
              </div>
            </div>
            <StatusBadge status={tenant.status} />
          </Link>
        </li>
      ))}
    </ul>
  );
}
