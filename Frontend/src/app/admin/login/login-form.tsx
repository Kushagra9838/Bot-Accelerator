"use client";

import { AlertCircle, Loader2 } from "lucide-react";
import { useActionState } from "react";

import { login, type LoginState } from "@/app/admin/actions";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

type LoginFormProps = {
  /** Where to go after signing in (validated again on the server). */
  next?: string;
  /** Set when the previous session was rejected by the API. */
  expired?: boolean;
};

export function LoginForm({ next = "", expired = false }: LoginFormProps) {
  const [state, formAction, pending] = useActionState<LoginState, FormData>(login, undefined);

  const message = state?.error ?? (expired ? "Your session has expired. Please sign in again." : undefined);

  return (
    <form action={formAction} className="flex flex-col gap-4" noValidate>
      <input type="hidden" name="next" value={next} />

      {message && (
        <Alert variant={state?.error ? "destructive" : "default"}>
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
          placeholder="admin@example.com"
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
