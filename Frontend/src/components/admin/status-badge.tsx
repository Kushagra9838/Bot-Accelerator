import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const ACTIVE = new Set(["active"]);

export function StatusBadge({ status }: { status: string }) {
  const active = ACTIVE.has(status);
  return (
    <Badge variant={active ? "secondary" : "outline"} className="gap-1.5 capitalize">
      <span className={cn("size-1.5 rounded-full", active ? "bg-emerald-500" : "bg-amber-500")} aria-hidden />
      {status}
    </Badge>
  );
}
