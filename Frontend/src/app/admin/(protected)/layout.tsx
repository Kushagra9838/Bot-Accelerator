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
          <header className="sticky top-0 z-10 flex h-12 shrink-0 items-center gap-2 border-b bg-background/80 px-4 backdrop-blur-md md:rounded-t-xl">
            <SidebarTrigger className="-ml-1 text-muted-foreground hover:text-foreground" />
            <Separator orientation="vertical" className="mr-2 data-vertical:h-4 data-vertical:self-center" />
            <span className="text-[13px] font-medium text-muted-foreground">Admin console</span>
          </header>
          <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-8 px-4 py-8 md:px-8 md:py-10">{children}</div>
        </SidebarInset>
      </SidebarProvider>
    </TooltipProvider>
  );
}

async function AdminEmail() {
  const admin = await getCurrentAdmin();
  return <>{admin.email}</>;
}
