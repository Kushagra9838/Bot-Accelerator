import type { Metadata } from "next";
import { Suspense } from "react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

import { LoginForm, LoginFormSkeleton } from "./login-form";

export const metadata: Metadata = {
  title: "Sign in · BOT Admin",
};

export default function LoginPage({ searchParams }: PageProps<"/admin/login">) {
  return (
    <main className="flex flex-1 items-center justify-center bg-muted/40 px-4 py-12">
      <div className="flex w-full max-w-sm flex-col gap-6">
        <div className="flex items-center justify-center gap-2 text-sm font-semibold tracking-tight">
          <span className="flex size-7 items-center justify-center rounded-md bg-primary text-primary-foreground">
            B
          </span>
          BOT Admin
        </div>
        <Card>
          <CardHeader>
            <CardTitle className="text-xl">Sign in</CardTitle>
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
