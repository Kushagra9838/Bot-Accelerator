import type { Metadata } from "next";
import { Suspense } from "react";

import { NewBot } from "@/components/console/bot/bot-pages";
import { EditorSkeleton } from "@/components/console/bot/editor-skeleton";
import { requireTenantUser } from "@/lib/auth/dal";

import { TENANT_PATHS } from "../paths";

export const metadata: Metadata = { title: "New bot · BOT" };

export default function NewBotPage() {
  return (
    <Suspense fallback={<EditorSkeleton />}>
      <TenantNewBot />
    </Suspense>
  );
}

async function TenantNewBot() {
  const viewer = await requireTenantUser();
  return <NewBot tenantId={viewer.tenant_id} paths={TENANT_PATHS} crumbs={[{ label: "Bots", href: "/dashboard/bots" }]} />;
}
