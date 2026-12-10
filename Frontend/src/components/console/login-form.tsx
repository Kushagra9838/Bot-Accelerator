"use client";

import { AlertCircle, Loader2 } from "lucide-react";
import { useActionState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { LoginState } from "@/lib/auth/actions";

type LoginFormProps = {
  action: (state: LoginState, formData: FormData) => Promise<LoginState>;
  /** Where to go after signing in (validated again on the server). */
  next?: string;
  /** Why the previous session ended, if it did. */
  reason?: "expired" | "suspended";
  placeholder?: string;
};

const REASONS = {
  expired: "Your session has expired. Please sign in again.",
  suspended: "This account is suspended. Please contact support.",
};

export function LoginForm({ action, next = "", reason, placeholder = "you@company.com" }: LoginFormProps) {
  const [state, formAction, pending] = useActionState<LoginState, FormData>(action, undefined);

  const message = state?.error ?? (reason ? REASONS[reason] : undefined);

  return (
    <form action={formAction} className="flex flex-col gap-4" noValidate>
      <input type="hidden" name="next" value={next} />

      {message && (
        <Alert variant={state?.error || reason === "suspended" ? "destructive" : "default"}>
          <AlertCircle />
          <AlertDescription>{message}</AlertDescription>
        </Alert>
      )}

      <div className="flex flex-col gap-2">
        <Label htmlFor="email">Email</Label>
        <Input
          id="email"
          name="email"
          type="email"
          autoComplete="username"
          placeholder={placeholder}
          defaultValue={state?.email}
          aria-invalid={Boolean(state?.error)}
          required
          autoFocus
        />
      </div>

      <div className="flex flex-col gap-2">
        <Label htmlFor="password">Password</Label>
        <Input
          id="password"
          name="password"
          type="password"
          autoComplete="current-password"
          aria-invalid={Boolean(state?.error)}
          required
        />
      </div>

      <Button type="submit" size="lg" className="mt-2 w-full" disabled={pending}>
        {pending && <Loader2 className="animate-spin" />}
        {pending ? "Signing in…" : "Sign in"}
      </Button>
    </form>
  );
}

export function LoginFormSkeleton() {
  return (
    <div className="flex flex-col gap-4" aria-hidden>
      <div className="h-[3.25rem] animate-pulse rounded-lg bg-muted" />
      <div className="h-[3.25rem] animate-pulse rounded-lg bg-muted" />
      <div className="mt-2 h-9 animate-pulse rounded-lg bg-muted" />
    </div>
  );
}
