import { type ReactNode, Suspense } from "react";

import { ConsoleShell } from "@/components/console/console-shell";
import { PageSkeleton } from "@/components/console/page-skeleton";
import { requireTenantUser } from "@/lib/auth/dal";

export default function TenantConsoleLayout({ children }: LayoutProps<"/dashboard">) {
  return (
    <ConsoleShell
      area="tenant"
      title={
        <Suspense fallback="Workspace">
          <TenantName />
        </Suspense>
      }
      label={
        <Suspense fallback="Console">
          <TenantName />
        </Suspense>
      }
      account={
        <Suspense fallback={<span className="inline-block h-3 w-32 animate-pulse rounded bg-muted" />}>
          <Account />
        </Suspense>
      }
    >
      <Suspense fallback={<PageSkeleton />}>
        <TenantUsersOnly>{children}</TenantUsersOnly>
      </Suspense>
    </ConsoleShell>
  );
}

async function TenantName() {
  return <>{(await requireTenantUser()).tenant_name}</>;
}

async function Account() {
  return <>{(await requireTenantUser()).email}</>;
}

/** Renders the page only for tenant users; the super admin is sent to the admin console. */
async function TenantUsersOnly({ children }: { children: ReactNode }) {
  await requireTenantUser();
  return children;
}
