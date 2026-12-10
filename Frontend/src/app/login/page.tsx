import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthCard } from "@/components/console/auth-card";
import { LoginForm, LoginFormSkeleton } from "@/components/console/login-form";
import { tenantLogin } from "@/lib/auth/actions";

export const metadata: Metadata = {
  title: "Sign in · BOT",
};

export default function TenantLoginPage({ searchParams }: PageProps<"/login">) {
  return (
    <AuthCard
      area="tenant"
      title="Welcome back"
      subtitle="Sign in to manage your bots."
      footer="New here? Ask your team's owner for an invite link."
    >
      <Suspense fallback={<LoginFormSkeleton />}>
        <LoginFormFromParams searchParams={searchParams} />
      </Suspense>
    </AuthCard>
  );
}

async function LoginFormFromParams({ searchParams }: Pick<PageProps<"/login">, "searchParams">) {
  const { next, reason } = await searchParams;
  return (
    <LoginForm
      action={tenantLogin}
      next={typeof next === "string" ? next : undefined}
      reason={reason === "expired" || reason === "suspended" ? reason : undefined}
    />
  );
}
