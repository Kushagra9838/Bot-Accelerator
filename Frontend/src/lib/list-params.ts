export const PAGE_SIZE = 20;

export type ListParams<S extends string> = { search?: string; status?: S; page: number };

/** Parses ?search=&status=&page= from page searchParams. */
export function parseListParams<S extends string>(
  searchParams: Record<string, string | string[] | undefined>,
  statuses: readonly S[],
): ListParams<S> {
  const one = (key: string) => {
    const value = searchParams[key];
    return typeof value === "string" ? value : undefined;
  };
  const status = one("status");
  const page = Number.parseInt(one("page") ?? "1", 10);
  return {
    search: one("search")?.trim() || undefined,
    status: statuses.includes(status as S) ? (status as S) : undefined,
    page: Number.isFinite(page) && page > 0 ? page : 1,
  };
}

export function toQuery(params: ListParams<string>): string {
  const query = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String((params.page - 1) * PAGE_SIZE) });
  if (params.search) query.set("search", params.search);
  if (params.status) query.set("status", params.status);
  return query.toString();
}
