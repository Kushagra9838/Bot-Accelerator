import { Suspense } from "react";

import { AppSidebar } from "@/components/admin/app-sidebar";
import { Separator } from "@/components/ui/separator";
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar";
import { TooltipProvider } from "@/components/ui/tooltip";
import { getCurrentAdmin } from "@/lib/auth/dal";

export default function ProtectedLayout({ children }: LayoutProps<"/admin">) {
  return (
    <TooltipProvider>
      <SidebarProvider>
        <AppSidebar
          account={
            <Suspense fallback={<span className="inline-block h-3 w-32 animate-pulse rounded bg-muted" />}>
              <AdminEmail />
            </Suspense>
          }
        />
        <SidebarInset>
          <header className="sticky top-0 z-10 flex h-12 shrink-0 items-center gap-2 border-b bg-background/95 px-4 backdrop-blur">
            <SidebarTrigger className="-ml-1" />
            <Separator orientation="vertical" className="mr-2 data-vertical:h-4" />
            <span className="text-sm text-muted-foreground">Admin console</span>
          </header>
          <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-6 px-4 py-6 md:px-6">{children}</div>
        </SidebarInset>
      </SidebarProvider>
    </TooltipProvider>
  );
}

async function AdminEmail() {
  const admin = await getCurrentAdmin();
  return <>{admin.email}</>;
}
