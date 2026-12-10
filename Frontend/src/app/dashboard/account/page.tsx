import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/admin/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { requireTenantUser } from "@/lib/auth/dal";

import { PasswordForm } from "./password-form";

export const metadata: Metadata = { title: "Account · BOT" };

export default function AccountPage() {
  return (
    <>
      <PageHeader title="Account" description="Your sign-in details." />
      <Suspense fallback={<Skeleton className="h-40 rounded-xl" />}>
        <Profile />
      </Suspense>
      <Card className="max-w-xl">
        <CardHeader className="border-b">
          <CardTitle>Change password</CardTitle>
          <CardDescription>You&apos;ll stay signed in here; other devices are signed out.</CardDescription>
        </CardHeader>
        <CardContent>
          <PasswordForm />
        </CardContent>
      </Card>
    </>
  );
}

async function Profile() {
  const viewer = await requireTenantUser();
  const rows = [
    { label: "Name", value: viewer.name },
    { label: "Email", value: viewer.email },
    { label: "Workspace", value: viewer.tenant_name },
    { label: "Role", value: viewer.role === "owner" ? "Owner" : "Member" },
  ];
  return (
    <Card className="max-w-xl">
      <CardContent>
        <dl className="divide-y">
          {rows.map(({ label, value }) => (
            <div key={label} className="grid gap-1 py-3 first:pt-0 last:pb-0 sm:grid-cols-[140px_1fr] sm:items-center">
              <dt className="text-sm text-muted-foreground">{label}</dt>
              <dd className="min-w-0 truncate text-sm">{value}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}
