import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { AuthCard } from "@/components/console/auth-card";
import { LoginForm, LoginFormSkeleton } from "@/components/console/login-form";
import { adminLogin } from "@/lib/auth/actions";

export const metadata: Metadata = {
  title: "Admin sign in · BOT",
};

export default function AdminLoginPage({ searchParams }: PageProps<"/admin/login">) {
  return (
    <AuthCard
      area="admin"
      title="Platform admin"
      subtitle="Sign in to manage tenants on BOT."
      footer={
        <>
          Managing your company&apos;s bots?{" "}
          <Link href="/login" className="font-medium text-foreground underline-offset-4 hover:underline">
            Sign in here
          </Link>
        </>
      }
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
      placeholder="admin@example.com"
      next={typeof next === "string" ? next : undefined}
      reason={reason === "expired" ? "expired" : undefined}
    />
  );
}
