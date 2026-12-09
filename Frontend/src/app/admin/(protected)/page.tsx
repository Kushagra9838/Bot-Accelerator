import type { Metadata } from "next";
import { Suspense } from "react";

import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getCurrentAdmin } from "@/lib/auth/dal";

export const metadata: Metadata = {
  title: "Dashboard · BOT Admin",
};

export default function AdminHomePage() {
  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold tracking-tight">Dashboard</h1>
      <Suspense fallback={<div className="h-24 animate-pulse rounded-xl bg-muted" />}>
        <Welcome />
      </Suspense>
    </div>
  );
}

async function Welcome() {
  // Verifies the session with the backend; redirects to login if it's invalid.
  const admin = await getCurrentAdmin();
  return (
    <Card>
      <CardHeader>
        <CardTitle>Welcome back</CardTitle>
        <CardDescription>
          Signed in as {admin.email}. Tenant and bot management will appear here.
        </CardDescription>
      </CardHeader>
    </Card>
  );
}
