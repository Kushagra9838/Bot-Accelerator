import { History } from "lucide-react";
import Link from "next/link";

import { EmptyState } from "@/components/admin/empty-state";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { consoleFetch, getViewer } from "@/lib/auth/dal";
import { listActivity } from "@/lib/data/team";
import { formatDateTime } from "@/lib/format";
import { type ActivityEvent, type Bot, type Page, PROVIDER_LABELS, type Provider } from "@/lib/types";

const ACTIONS: Record<string, string> = {
  "tenant.create": "created the tenant",
  "tenant.update": "updated the tenant's details",
  "tenant.delete": "deleted the tenant",
  "provider_key.set": "set the {provider} key",
  "provider_key.remove": "removed the {provider} key",
  "bot.create": "created a bot",
  "bot.update": "updated {bot}",
  "bot.delete": "deleted a bot",
  "bot.rotate_public_key": "rotated the public key of {bot}",
  "document.upload": "uploaded a document to {bot}",
  "document.delete": "deleted a document from {bot}",
  "document.reprocess": "re-processed a document in {bot}",
  "tool.create": "added a tool to {bot}",
  "tool.update": "updated a tool in {bot}",
  "tool.delete": "deleted a tool from {bot}",
  "tool.rotate_secret": "rotated a tool's signing secret in {bot}",
  "tool.test": "tested a tool in {bot}",
  "api_key.create": "created an API key for {bot}",
  "api_key.revoke": "revoked an API key of {bot}",
  "invite.create": "invited someone to the team",
  "invite.revoke": "revoked an invite",
  "user.update": "changed a team member's role or access",
  "user.remove": "removed a team member",
};

/** Who changed what in a tenant, newest first. */
export async function ActivityPanel({ tenantId, basePath }: { tenantId: string; basePath: string }) {
  const [viewer, events, bots] = await Promise.all([
    getViewer(),
    listActivity(tenantId, 100),
    consoleFetch<Page<Bot>>(`/admin/tenants/${encodeURIComponent(tenantId)}/bots?limit=100`),
  ]);
  const botNames = new Map(bots.items.map((bot) => [bot.id, bot.name]));

  function actor(event: ActivityEvent) {
    if (viewer.kind === "tenant_user" && event.actor_email === viewer.email) return "You";
    // Tenant users see the platform team as "support", not individual staff emails.
    if (event.actor_type === "admin") return viewer.kind === "admin" ? `${event.actor_email} (platform admin)` : "Platform support";
    return event.actor_email;
  }

  function describe(event: ActivityEvent) {
    const template = ACTIONS[event.action] ?? event.action;
    const parts = template.split(/(\{bot\}|\{provider\})/);
    return parts.map((part, i) => {
      if (part === "{provider}") return PROVIDER_LABELS[event.target.provider as Provider] ?? event.target.provider;
      if (part !== "{bot}") return part;
      const botId = event.target.bot_id;
      const name = botNames.get(botId);
      return name ? (
        <Link key={i} href={`${basePath}/bots/${botId}`} className="font-medium text-foreground hover:underline">
          {name}
        </Link>
      ) : (
        "a deleted bot"
      );
    });
  }

  return (
    <Card>
      <CardHeader className="border-b">
        <CardTitle>Activity</CardTitle>
        <CardDescription>Changes made in the console and who made them, newest first.</CardDescription>
      </CardHeader>
      <CardContent>
        {events.length === 0 ? (
          <EmptyState icon={History} title="No activity yet" description="Changes to bots, keys and the team show up here." />
        ) : (
          <ol className="flex flex-col" aria-label="Activity">
            {events.map((event) => (
              <li key={event.id} className="relative flex gap-3 pb-4 last:pb-0">
                <span className="relative mt-1.5 flex size-2 shrink-0 rounded-full bg-foreground/60" aria-hidden />
                <div className="flex min-w-0 flex-col gap-0.5">
                  <p className="text-sm text-muted-foreground">
                    <span className="font-medium text-foreground">{actor(event)}</span> {describe(event)}
                  </p>
                  <time className="text-xs text-muted-foreground" dateTime={event.created_at}>
                    {formatDateTime(event.created_at)}
                  </time>
                </div>
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}
