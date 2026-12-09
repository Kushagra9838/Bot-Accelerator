"use client";

import { Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { toast } from "sonner";

import { createTenant, updateTenant } from "@/app/admin/(protected)/tenants/actions";
import { FieldError } from "@/components/admin/field-error";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import type { Tenant, TenantStatus } from "@/lib/types";

const STATUS_ITEMS = { active: "Active", suspended: "Suspended" };

/** Create (no `tenant`) or edit a tenant in a modal. Controlled via `open`. */
export function TenantFormDialog({
  open,
  onOpenChange,
  tenant,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  tenant?: Tenant;
}) {
  const router = useRouter();
  const editing = Boolean(tenant);
  const [pending, startTransition] = useTransition();
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string>();

  function handleOpenChange(next: boolean) {
    if (pending) return;
    if (!next) {
      setErrors({});
      setFormError(undefined);
    }
    onOpenChange(next);
  }

  function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const slug = String(form.get("slug") ?? "").trim();
    const input = {
      name: String(form.get("name") ?? "").trim(),
      contact_email: String(form.get("contact_email") ?? "").trim() || null,
      status: String(form.get("status")) as TenantStatus,
      // When creating, an empty slug means "generate it from the name".
      ...(slug || editing ? { slug } : {}),
    };

    startTransition(async () => {
      const result = editing ? await updateTenant(tenant!.id, input) : await createTenant(input);
      if (!result.ok) {
        setErrors(result.fieldErrors ?? {});
        setFormError(result.fieldErrors && Object.keys(result.fieldErrors).length ? undefined : result.error);
        return;
      }
      toast.success(editing ? "Tenant updated" : `Tenant “${result.data.name}” created`);
      setErrors({});
      onOpenChange(false);
      if (!editing) router.push(`/admin/tenants/${result.data.id}`);
    });
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-md">
        <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
          <DialogHeader>
            <DialogTitle>{editing ? "Edit tenant" : "New tenant"}</DialogTitle>
            <DialogDescription>
              {editing ? "Update this tenant's details." : "A tenant is a customer account that owns bots."}
            </DialogDescription>
          </DialogHeader>

          <div className="flex flex-col gap-2">
            <Label htmlFor="tenant-name">Name</Label>
            <Input id="tenant-name" name="name" defaultValue={tenant?.name} required autoFocus aria-invalid={!!errors.name} />
            <FieldError message={errors.name} />
          </div>

          <div className="flex flex-col gap-2">
            <Label htmlFor="tenant-slug">Slug</Label>
            <Input
              id="tenant-slug"
              name="slug"
              defaultValue={tenant?.slug}
              placeholder={editing ? undefined : "Generated from the name"}
              required={editing}
              aria-invalid={!!errors.slug}
            />
            <p className="text-xs text-muted-foreground">Lowercase letters, numbers and hyphens. Must be unique.</p>
            <FieldError message={errors.slug} />
          </div>

          <div className="flex flex-col gap-2">
            <Label htmlFor="tenant-email">Contact email</Label>
            <Input
              id="tenant-email"
              name="contact_email"
              type="email"
              defaultValue={tenant?.contact_email ?? ""}
              placeholder="Optional"
              aria-invalid={!!errors.contact_email}
            />
            <FieldError message={errors.contact_email} />
          </div>

          <div className="flex flex-col gap-2">
            <Label>Status</Label>
            <Select name="status" items={STATUS_ITEMS} defaultValue={tenant?.status ?? "active"}>
              <SelectTrigger className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {Object.entries(STATUS_ITEMS).map(([value, label]) => (
                  <SelectItem key={value} value={value}>
                    {label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {formError && <p className="text-sm text-destructive">{formError}</p>}

          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => handleOpenChange(false)} disabled={pending}>
              Cancel
            </Button>
            <Button type="submit" disabled={pending}>
              {pending && <Loader2 className="animate-spin" />}
              {editing ? "Save changes" : "Create tenant"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
