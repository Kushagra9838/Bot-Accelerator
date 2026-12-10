import type { ReactNode } from "react";

import { Separator } from "@/components/ui/separator";
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar";
import { TooltipProvider } from "@/components/ui/tooltip";

import { AppSidebar, type ConsoleArea } from "./app-sidebar";

/** Sidebar + top bar + content column, shared by the admin console and the tenant console. */
export function ConsoleShell({
  area,
  title,
  account,
  label,
  children,
}: {
  area: ConsoleArea;
  title: ReactNode;
  account: ReactNode;
  /** Small text in the top bar. */
  label: ReactNode;
  children: ReactNode;
}) {
  return (
    <TooltipProvider>
      <SidebarProvider>
        <AppSidebar area={area} title={title} account={account} />
        <SidebarInset>
          <header className="sticky top-0 z-10 flex h-12 shrink-0 items-center gap-2 border-b bg-background/80 px-4 backdrop-blur-md md:rounded-t-xl">
            <SidebarTrigger className="-ml-1 text-muted-foreground hover:text-foreground" />
            <Separator orientation="vertical" className="mr-2 data-vertical:h-4 data-vertical:self-center" />
            <span className="text-[13px] font-medium text-muted-foreground">{label}</span>
          </header>
          <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-8 px-4 py-8 md:px-8 md:py-10">{children}</div>
        </SidebarInset>
      </SidebarProvider>
    </TooltipProvider>
  );
}
