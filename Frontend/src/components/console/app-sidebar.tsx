"use client";

import {
  Activity,
  ArrowUpRight,
  BookOpen,
  Bot,
  Building2,
  KeyRound,
  LayoutDashboard,
  LogOut,
  MessagesSquare,
  Settings,
  UserRound,
  Users,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, Suspense } from "react";

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/components/ui/sidebar";
import { logout } from "@/lib/auth/actions";

import { ThemeMenu } from "@/components/admin/theme-menu";

export type ConsoleArea = "admin" | "tenant";

// Icons can't be passed from Server Components, so each area's nav lives here.
const NAV = {
  admin: [
    { href: "/admin", label: "Dashboard", icon: LayoutDashboard, exact: true },
    { href: "/admin/tenants", label: "Tenants", icon: Building2, exact: false },
  ],
  tenant: [
    { href: "/dashboard", label: "Overview", icon: LayoutDashboard, exact: true },
    { href: "/dashboard/bots", label: "Bots", icon: Bot, exact: false },
    { href: "/dashboard/keys", label: "Provider keys", icon: KeyRound, exact: false },
    { href: "/dashboard/team", label: "Team", icon: Users, exact: false },
    { href: "/dashboard/activity", label: "Activity", icon: Activity, exact: false },
    { href: "/dashboard/account", label: "Account", icon: Settings, exact: false },
  ],
};

export function AppSidebar({
  area,
  title,
  account,
}: {
  area: ConsoleArea;
  /** Shown under the product name: "Admin console" or the tenant's name. */
  title: ReactNode;
  account: ReactNode;
}) {
  const home = area === "admin" ? "/admin" : "/dashboard";
  return (
    <Sidebar collapsible="icon" variant="inset">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" render={<Link href={home} />}>
              <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm">
                {area === "admin" ? <Bot className="size-4" /> : <MessagesSquare className="size-4" />}
              </span>
              <span className="flex min-w-0 flex-col leading-tight">
                <span className="font-semibold tracking-tight text-foreground">BOT</span>
                <span className="truncate text-xs text-muted-foreground">{title}</span>
              </span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>{area === "admin" ? "Platform" : "Workspace"}</SidebarGroupLabel>
          <SidebarGroupContent>
            {/* The pathname is request-time data; render the nav without highlighting until it streams in. */}
            <Suspense fallback={<NavItems area={area} pathname={null} />}>
              <ActiveNavItems area={area} />
            </Suspense>
          </SidebarGroupContent>
        </SidebarGroup>
        {area === "tenant" && (
          <SidebarGroup>
            <SidebarGroupLabel>Help</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                <SidebarMenuItem>
                  <SidebarMenuButton
                    tooltip="Documentation"
                    className="font-medium text-muted-foreground"
                    render={<a href="/docs" target="_blank" rel="noopener" />}
                  >
                    <BookOpen />
                    <span>Documentation</span>
                    <ArrowUpRight className="ml-auto size-3.5! opacity-60" aria-label="opens in a new tab" />
                  </SidebarMenuButton>
                </SidebarMenuItem>
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        )}
      </SidebarContent>

      <SidebarFooter>
        <SidebarMenu>
          <SidebarMenuItem>
            <div className="flex items-center gap-2 rounded-lg border bg-background p-2 shadow-xs group-data-[collapsible=icon]:hidden">
              <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-muted text-muted-foreground">
                <UserRound className="size-3.5" />
              </span>
              <span className="min-w-0 truncate text-xs font-medium text-foreground">{account}</span>
            </div>
          </SidebarMenuItem>
          <SidebarMenuItem>
            <ThemeMenu />
          </SidebarMenuItem>
          <SidebarMenuItem>
            <form action={logout}>
              <SidebarMenuButton type="submit" tooltip="Sign out">
                <LogOut />
                <span>Sign out</span>
              </SidebarMenuButton>
            </form>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}

function ActiveNavItems({ area }: { area: ConsoleArea }) {
  return <NavItems area={area} pathname={usePathname()} />;
}

function NavItems({ area, pathname }: { area: ConsoleArea; pathname: string | null }) {
  return (
    <SidebarMenu>
      {NAV[area].map(({ href, label, icon: Icon, exact }) => (
        <SidebarMenuItem key={href}>
          <SidebarMenuButton
            isActive={pathname !== null && (exact ? pathname === href : pathname.startsWith(href))}
            tooltip={label}
            className="font-medium text-muted-foreground data-active:bg-background data-active:text-foreground data-active:shadow-xs data-active:ring-1 data-active:ring-sidebar-border"
            render={<Link href={href} />}
          >
            <Icon />
            <span>{label}</span>
          </SidebarMenuButton>
        </SidebarMenuItem>
      ))}
    </SidebarMenu>
  );
}
