"use client";

import { CirclePause, CirclePlay, Eye, MoreHorizontal, Pencil, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { deleteTenant, setTenantStatus } from "@/app/admin/(protected)/tenants/actions";
import { ConfirmDialog } from "@/components/admin/confirm-dialog";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { Tenant } from "@/lib/types";

import { TenantFormDialog } from "./tenant-form-dialog";

type Dialog = "edit" | "status" | "delete" | null;

/**
 * Edit / suspend / delete for one tenant.
 * `variant="menu"` renders a row "…" menu; `variant="buttons"` renders page-level buttons.
 */
export function TenantActions({ tenant, variant }: { tenant: Tenant; variant: "menu" | "buttons" }) {
  const [dialog, setDialog] = useState<Dialog>(null);
  const suspended = tenant.status === "suspended";
  const close = (open: boolean) => !open && setDialog(null);

  async function toggleStatus() {
    const result = await setTenantStatus(tenant.id, suspended ? "active" : "suspended");
    if (!result.ok) {
      toast.error(result.error);
      return false;
    }
    toast.success(suspended ? "Tenant reactivated" : "Tenant suspended");
  }

  async function remove() {
    // From the tenant's own page, go back to the list since this page will 404.
    const result = await deleteTenant(tenant.id, variant === "buttons" ? "/admin/tenants" : undefined);
    if (!result.ok) {
      toast.error(result.error);
      return false;
    }
    toast.success(`Tenant “${tenant.name}” deleted`);
  }

  return (
    <>
      {variant === "menu" ? (
        <DropdownMenu>
          <DropdownMenuTrigger render={<Button variant="ghost" size="icon-sm" aria-label={`Actions for ${tenant.name}`} />}>
            <MoreHorizontal />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem render={<Link href={`/admin/tenants/${tenant.id}`} />}>
              <Eye />
              Open
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => setDialog("edit")}>
              <Pencil />
              Edit
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => setDialog("status")}>
              {suspended ? <CirclePlay /> : <CirclePause />}
              {suspended ? "Reactivate" : "Suspend"}
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem variant="destructive" onClick={() => setDialog("delete")}>
              <Trash2 />
              Delete
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      ) : (
        <>
          <Button variant="outline" onClick={() => setDialog("edit")}>
            <Pencil />
            Edit
          </Button>
          <Button variant="outline" onClick={() => setDialog("status")}>
            {suspended ? <CirclePlay /> : <CirclePause />}
            {suspended ? "Reactivate" : "Suspend"}
          </Button>
          <Button variant="destructive" onClick={() => setDialog("delete")}>
            <Trash2 />
            Delete
          </Button>
        </>
      )}

      <TenantFormDialog open={dialog === "edit"} onOpenChange={close} tenant={tenant} />
      <ConfirmDialog
        open={dialog === "status"}
        onOpenChange={close}
        title={suspended ? `Reactivate ${tenant.name}?` : `Suspend ${tenant.name}?`}
        description={
          suspended
            ? "The tenant will be marked active again."
            : "The tenant will be marked suspended. Its bots and settings are kept."
        }
        confirmLabel={suspended ? "Reactivate" : "Suspend"}
        onConfirm={toggleStatus}
      />
      <ConfirmDialog
        open={dialog === "delete"}
        onOpenChange={close}
        title={`Delete ${tenant.name}?`}
        description="This removes the tenant and all of its bots from the admin console. Their embed keys stop working."
        confirmLabel="Delete tenant"
        destructive
        onConfirm={remove}
      />
    </>
  );
}
