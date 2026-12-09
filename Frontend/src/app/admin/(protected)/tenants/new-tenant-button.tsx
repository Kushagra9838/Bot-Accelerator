"use client";

import { Plus } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";

import { TenantFormDialog } from "./tenant-form-dialog";

export function NewTenantButton() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button onClick={() => setOpen(true)}>
        <Plus />
        New tenant
      </Button>
      <TenantFormDialog open={open} onOpenChange={setOpen} />
    </>
  );
}
