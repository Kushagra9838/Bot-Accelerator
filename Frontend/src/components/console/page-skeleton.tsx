import { Skeleton } from "@/components/ui/skeleton";

/** Shown while the console checks who is signed in. */
export function PageSkeleton() {
  return (
    <div className="flex flex-col gap-8" aria-hidden>
      <div className="flex flex-col gap-2">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-4 w-80" />
      </div>
      <Skeleton className="h-64 rounded-xl" />
    </div>
  );
}
