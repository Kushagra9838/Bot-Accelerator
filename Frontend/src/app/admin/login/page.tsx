import type { Metadata } from "next";
import { Suspense } from "react";

import { Bot } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

import { LoginForm, LoginFormSkeleton } from "./login-form";

export const metadata: Metadata = {
  title: "Sign in · BOT Admin",
};

export default function LoginPage({ searchParams }: PageProps<"/admin/login">) {
  return (
    <main className="relative flex flex-1 items-center justify-center overflow-hidden bg-muted/30 px-4 py-12">
      <div
        className="pointer-events-none absolute inset-0 bg-dot-grid [mask-image:radial-gradient(ellipse_at_center,black_20%,transparent_70%)]"
        aria-hidden
      />
      <div className="relative flex w-full max-w-sm flex-col gap-8">
        <div className="flex flex-col items-center gap-4 text-center">
          <span className="flex size-11 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-lg shadow-black/10">
            <Bot className="size-5" />
          </span>
          <div className="flex flex-col gap-1">
            <h1 className="text-2xl font-semibold tracking-tight">Welcome back</h1>
            <p className="text-sm text-muted-foreground">Sign in to the BOT admin console.</p>
          </div>
        </div>
        <Card className="shadow-xl shadow-black/[0.04] [--card-spacing:--spacing(6)]">
          <CardHeader className="sr-only">
            <CardTitle>Sign in</CardTitle>
            <CardDescription>Use your admin email and password.</CardDescription>
          </CardHeader>
          <CardContent>
            {/* ?next= and ?reason= are request-time data, so the form streams in. */}
            <Suspense fallback={<LoginFormSkeleton />}>
              <LoginFormFromParams searchParams={searchParams} />
            </Suspense>
          </CardContent>
        </Card>
      </div>
    </main>
  );
}

async function LoginFormFromParams({ searchParams }: Pick<PageProps<"/admin/login">, "searchParams">) {
  const { next, reason } = await searchParams;
  return <LoginForm next={typeof next === "string" ? next : undefined} expired={reason === "expired"} />;
}
