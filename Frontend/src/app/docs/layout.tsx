import { BookOpen } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { LanguageProvider } from "@/components/docs/code";
import { DocsSidebar } from "@/components/docs/docs-sidebar";
import { Button } from "@/components/ui/button";

export const metadata: Metadata = {
  title: { template: "%s · BOT docs", default: "BOT docs" },
  description: "How to build, train and launch chatbots on BOT.",
};

/** Public docs: readable without signing in, so a tenant's developers can use them too. */
export default function DocsLayout({ children }: LayoutProps<"/docs">) {
  return (
    <div className="flex min-h-full flex-1 flex-col bg-background">
      <header className="sticky top-0 z-20 border-b bg-background/80 backdrop-blur-md">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-4 px-4 md:px-8">
          <Link href="/docs" className="flex items-center gap-2 font-semibold tracking-tight">
            <span className="flex size-7 items-center justify-center rounded-md bg-primary text-primary-foreground">
              <BookOpen className="size-3.5" />
            </span>
            BOT docs
          </Link>
          <Button variant="outline" size="sm" render={<Link href="/dashboard" />}>
            Open console
          </Button>
        </div>
      </header>
      <LanguageProvider>
        <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-6 px-4 py-8 md:px-8 lg:flex-row lg:gap-12 lg:py-12">
          <Suspense>
            <DocsSidebar />
          </Suspense>
          <div className="flex min-w-0 max-w-3xl flex-1">{children}</div>
        </div>
      </LanguageProvider>
    </div>
  );
}
