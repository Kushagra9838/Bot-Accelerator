import { LogOut } from "lucide-react";
import { Suspense } from "react";

import { logout } from "@/app/admin/actions";
import { Button } from "@/components/ui/button";
import { getCurrentAdmin } from "@/lib/auth/dal";

export default function ProtectedLayout({ children }: LayoutProps<"/admin">) {
  return (
    <div className="flex flex-1 flex-col">
      <header className="border-b">
        <div className="mx-auto flex h-14 w-full max-w-6xl items-center justify-between px-4">
          <div className="flex items-center gap-2 text-sm font-semibold tracking-tight">
            <span className="flex size-7 items-center justify-center rounded-md bg-primary text-primary-foreground">
              B
            </span>
            BOT Admin
          </div>
          <div className="flex items-center gap-3">
            <Suspense fallback={<span className="h-4 w-32 animate-pulse rounded bg-muted" />}>
              <AdminEmail />
            </Suspense>
            <form action={logout}>
              <Button type="submit" variant="outline" size="sm">
                <LogOut />
                Sign out
              </Button>
            </form>
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">{children}</main>
    </div>
  );
}

async function AdminEmail() {
  const admin = await getCurrentAdmin();
  return <span className="hidden text-sm text-muted-foreground sm:inline">{admin.email}</span>;
}
