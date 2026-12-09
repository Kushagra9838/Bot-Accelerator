import type { Metadata } from "next";
import { Suspense } from "react";

import { configuredProviders } from "@/lib/data/provider-keys";
import { getTenant } from "@/lib/data/tenants";

import { BotEditor } from "../bot-editor";
import { EditorSkeleton } from "../editor-skeleton";

export const metadata: Metadata = { title: "New bot · BOT Admin" };

type Props = PageProps<"/admin/tenants/[tenantId]/bots/new">;

export default function NewBotPage({ params }: Props) {
  return (
    <Suspense fallback={<EditorSkeleton />}>
      <NewBot params={params} />
    </Suspense>
  );
}

async function NewBot({ params }: Pick<Props, "params">) {
  const { tenantId } = await params;
  const [tenant, providers] = await Promise.all([getTenant(tenantId), configuredProviders(tenantId)]);
  return <BotEditor tenant={tenant} configuredProviders={providers} />;
}
