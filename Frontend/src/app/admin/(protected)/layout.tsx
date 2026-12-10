import { type ReactNode, Suspense } from "react";

import { ConsoleShell } from "@/components/console/console-shell";
import { PageSkeleton } from "@/components/console/page-skeleton";
import { requireAdmin } from "@/lib/auth/dal";

export default function ProtectedLayout({ children }: LayoutProps<"/admin">) {
  return (
    <ConsoleShell
      area="admin"
      title="Admin console"
      label="Admin console"
      account={
        <Suspense fallback={<span className="inline-block h-3 w-32 animate-pulse rounded bg-muted" />}>
          <AdminEmail />
        </Suspense>
      }
    >
      <Suspense fallback={<PageSkeleton />}>
        <AdminOnly>{children}</AdminOnly>
      </Suspense>
    </ConsoleShell>
  );
}

async function AdminEmail() {
  return <>{(await requireAdmin()).email}</>;
}

/** Renders the page only for the super admin; tenant users are sent to their own console. */
async function AdminOnly({ children }: { children: ReactNode }) {
  await requireAdmin();
  return children;
}
