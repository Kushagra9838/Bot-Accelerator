"use client";

import { AlertCircle, Loader2 } from "lucide-react";
import { useActionState } from "react";

import { FieldError } from "@/components/admin/field-error";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { acceptInvite, type InviteState } from "@/lib/auth/actions";

export function AcceptInviteForm({ token, email }: { token: string; email: string }) {
  const [state, formAction, pending] = useActionState<InviteState, FormData>(
    acceptInvite.bind(null, token),
    undefined,
  );
  const err = (field: string) => state?.fieldErrors?.[field];

  return (
    <form action={formAction} className="flex flex-col gap-4" noValidate>
      {state?.error && (
        <Alert variant="destructive">
          <AlertCircle />
          <AlertDescription>{state.error}</AlertDescription>
        </Alert>
      )}

      <div className="flex flex-col gap-2">
        <Label htmlFor="email">Email</Label>
        <Input id="email" value={email} readOnly disabled autoComplete="username" />
      </div>
      <div className="flex flex-col gap-2">
        <Label htmlFor="name">Your name</Label>
        <Input
          id="name"
          name="name"
          autoComplete="name"
          defaultValue={state?.name}
          aria-invalid={Boolean(err("name"))}
          required
          autoFocus
        />
        <FieldError message={err("name")} />
      </div>
      <div className="flex flex-col gap-2">
        <Label htmlFor="password">Password</Label>
        <Input
          id="password"
          name="password"
          type="password"
          autoComplete="new-password"
          minLength={8}
          aria-invalid={Boolean(err("password"))}
          required
        />
        {err("password") ? (
          <FieldError message={err("password")} />
        ) : (
          <p className="text-xs text-muted-foreground">At least 8 characters.</p>
        )}
      </div>
      <div className="flex flex-col gap-2">
        <Label htmlFor="confirm">Confirm password</Label>
        <Input
          id="confirm"
          name="confirm"
          type="password"
          autoComplete="new-password"
          aria-invalid={Boolean(err("confirm"))}
          required
        />
        <FieldError message={err("confirm")} />
      </div>

      <Button type="submit" size="lg" className="mt-2 w-full" disabled={pending}>
        {pending && <Loader2 className="animate-spin" />}
        {pending ? "Creating your account…" : "Create account"}
      </Button>
    </form>
  );
}
