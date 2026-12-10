import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { AuthCard } from "@/components/console/auth-card";
import { LoginFormSkeleton } from "@/components/console/login-form";
import { ApiError, apiFetch } from "@/lib/api";
import type { InvitePreview } from "@/lib/types";

import { AcceptInviteForm } from "./accept-invite-form";

export const metadata: Metadata = {
  title: "Join your team · BOT",
  referrer: "no-referrer", // the token is in the URL; don't leak it to other sites
};

export default function InvitePage({ params }: PageProps<"/invite/[token]">) {
  return (
    <Suspense
      fallback={
        <AuthCard area="tenant" title="Join your team" subtitle="Checking your invite…">
          <LoginFormSkeleton />
        </AuthCard>
      }
    >
      <Invite params={params} />
    </Suspense>
  );
}

async function Invite({ params }: Pick<PageProps<"/invite/[token]">, "params">) {
  const { token } = await params;
  let invite: InvitePreview;
  try {
    invite = await apiFetch<InvitePreview>(`/invites/${encodeURIComponent(token)}`);
  } catch (error) {
    const detail =
      error instanceof ApiError && error.status !== 500 ? error.detail : "Couldn't check this invite. Please try again.";
    return (
      <AuthCard
        area="tenant"
        title="Invite unavailable"
        subtitle={detail}
        footer={
          <Link href="/login" className="font-medium text-foreground underline-offset-4 hover:underline">
            Go to sign in
          </Link>
        }
      >
        <p className="text-sm text-muted-foreground">
          Invite links work once and expire after 7 days. Ask your team&apos;s owner to send a new one.
        </p>
      </AuthCard>
    );
  }

  return (
    <AuthCard
      area="tenant"
      title={`Join ${invite.tenant_name}`}
      subtitle={
        <>
          You&apos;re invited as {invite.role === "owner" ? "an owner" : "a member"}. Set up your account to manage
          its bots.
        </>
      }
      footer={
        <>
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-foreground underline-offset-4 hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <AcceptInviteForm token={token} email={invite.email} />
    </AuthCard>
  );
}
