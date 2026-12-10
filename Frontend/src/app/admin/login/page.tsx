import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthCard } from "@/components/console/auth-card";
import { LoginForm, LoginFormSkeleton } from "@/components/console/login-form";
import { adminLogin } from "@/lib/auth/actions";

export const metadata: Metadata = {
  title: "Sign in · BOT",
  robots: { index: false, follow: false },
};

export default function AdminLoginPage({ searchParams }: PageProps<"/admin/login">) {
  return (
    <AuthCard
      area="admin"
      title="Admin console"
      subtitle="Authorized platform staff only."
    >
      {/* ?next= and ?reason= are request-time data, so the form streams in. */}
      <Suspense fallback={<LoginFormSkeleton />}>
        <LoginFormFromParams searchParams={searchParams} />
      </Suspense>
    </AuthCard>
  );
}

async function LoginFormFromParams({ searchParams }: Pick<PageProps<"/admin/login">, "searchParams">) {
  const { next, reason } = await searchParams;
  return (
    <LoginForm
      action={adminLogin}
      next={typeof next === "string" ? next : undefined}
      reason={reason === "expired" ? "expired" : undefined}
    />
  );
}
