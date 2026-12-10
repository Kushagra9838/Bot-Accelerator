"use client";

import { Loader2 } from "lucide-react";
import { useActionState, useEffect, useRef } from "react";
import { toast } from "sonner";

import { FieldError } from "@/components/admin/field-error";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { changePassword, type PasswordState } from "@/lib/auth/actions";

export function PasswordForm() {
  const [state, formAction, pending] = useActionState<PasswordState, FormData>(changePassword, undefined);
  const form = useRef<HTMLFormElement>(null);
  const err = (field: string) => state?.fieldErrors?.[field];

  useEffect(() => {
    if (state?.done) {
      toast.success("Password changed");
      form.current?.reset();
    } else if (state?.error) {
      toast.error(state.error);
    }
  }, [state]);

  const fields = [
    { name: "current", label: "Current password", autoComplete: "current-password" },
    { name: "next", label: "New password", autoComplete: "new-password", hint: "At least 8 characters." },
    { name: "confirm", label: "Confirm new password", autoComplete: "new-password" },
  ];

  return (
    <form ref={form} action={formAction} className="flex flex-col gap-4" noValidate>
      {fields.map(({ name, label, autoComplete, hint }) => (
        <div key={name} className="flex flex-col gap-2">
          <Label htmlFor={`pw-${name}`}>{label}</Label>
          <Input
            id={`pw-${name}`}
            name={name}
            type="password"
            autoComplete={autoComplete}
            aria-invalid={Boolean(err(name))}
            required
          />
          {err(name) ? <FieldError message={err(name)} /> : hint && <p className="text-xs text-muted-foreground">{hint}</p>}
        </div>
      ))}
      <div>
        <Button type="submit" disabled={pending}>
          {pending && <Loader2 className="animate-spin" />}
          Change password
        </Button>
      </div>
    </form>
  );
}
