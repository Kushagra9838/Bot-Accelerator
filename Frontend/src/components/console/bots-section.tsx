import { Bot, Plus, SearchX } from "lucide-react";
import Link from "next/link";
import { Suspense } from "react";

import { EmptyState } from "@/components/admin/empty-state";
import { ListFilters } from "@/components/admin/list-filters";
import { Pagination } from "@/components/admin/pagination";
import { StatusBadge } from "@/components/admin/status-badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { listBots } from "@/lib/data/bots";
import { formatDate } from "@/lib/format";
import { PAGE_SIZE, parseListParams } from "@/lib/list-params";

const BOT_STATUSES = ["active", "inactive"] as const;

type SearchParams = Record<string, string | string[] | undefined>;

/** Bot pages live at `${base}/bots/<id>`; the list itself is at `listPath`. */
export type BotsPaths = { base: string; listPath: string };

export function NewBotButton({ base }: { base: string }) {
  return (
    <Button render={<Link href={`${base}/bots/new`} />}>
      <Plus />
      New bot
    </Button>
  );
}

/** Search, status filter and the paginated bot list, in either console. */
export function BotsSection({
  tenantId,
  searchParams,
  paths,
}: {
  tenantId: string;
  searchParams: SearchParams;
  paths: BotsPaths;
}) {
  return (
    <section className="flex flex-col gap-4" aria-label="Bots">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Suspense>
          <ListFilters statuses={BOT_STATUSES} searchPlaceholder="Search bots…" />
        </Suspense>
        <NewBotButton base={paths.base} />
      </div>
      <BotsTable tenantId={tenantId} raw={searchParams} paths={paths} />
    </section>
  );
}

async function BotsTable({ tenantId, raw, paths }: { tenantId: string; raw: SearchParams; paths: BotsPaths }) {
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
                        <Button variant="outline" size="sm" render={<Link href={paths.listPath} />}>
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
                      action={<NewBotButton base={paths.base} />}
                    />
                  )}
                </TableCell>
              </TableRow>
            ) : (
              items.map((bot) => (
                <TableRow key={bot.id}>
                  <TableCell className="pl-4">
                    <Link href={`${paths.base}/bots/${bot.id}`} className="font-medium hover:underline">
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
        pathname={paths.listPath}
        searchParams={raw}
        page={list.page}
        pageSize={PAGE_SIZE}
        total={total}
      />
    </div>
  );
}
