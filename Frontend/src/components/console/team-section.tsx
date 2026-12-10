"use client";

import { Check, Copy, Link2, Loader2, MailPlus, MoreHorizontal, Users } from "lucide-react";
import { useState, useTransition } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/admin/confirm-dialog";
import { EmptyState } from "@/components/admin/empty-state";
import { FieldError } from "@/components/admin/field-error";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { initials } from "@/lib/format";
import type { CreatedInvite, Invite, TenantRole, TenantUser } from "@/lib/types";
import { cn } from "@/lib/utils";

import { createInvite, removeUser, revokeInvite, updateUser } from "./team-actions";

const ROLES: Record<TenantRole, string> = { owner: "Owner", member: "Member" };
const ROLE_HINTS: Record<TenantRole, string> = {
  owner: "Everything, including the team and provider keys.",
  member: "Bots, knowledge, tools and API keys.",
};

/** Dates are formatted on the server, so they can't differ between server and browser rendering. */
export type TeamUserRow = TenantUser & { lastSeenLabel: string };
export type InviteRow = Invite & { expiresLabel: string; expired: boolean };

export function TeamSection({
  tenantId,
  tenantName,
  users,
  invites,
  canManage,
  viewerId,
}: {
  tenantId: string;
  tenantName: string;
  users: TeamUserRow[];
  /** Null when the viewer can't see invites (members). */
  invites: InviteRow[] | null;
  /** The super admin and the tenant's owners manage the team. */
  canManage: boolean;
  /** The signed-in tenant user, marked "You" (null for the super admin). */
  viewerId: string | null;
}) {
  const [inviting, setInviting] = useState(false);
  const [removing, setRemoving] = useState<TeamUserRow | null>(null);
  const [, startTransition] = useTransition();

  function change(user: TeamUserRow, patch: { role?: TenantRole; is_active?: boolean }, done: string) {
    startTransition(async () => {
      const result = await updateUser(tenantId, user.id, patch);
      if (result.ok) toast.success(done);
      else toast.error(result.error);
    });
  }

  async function remove() {
    const result = await removeUser(tenantId, removing!.id);
    if (!result.ok) {
      toast.error(result.error);
      return false;
    }
    toast.success(`${removing!.name} removed from ${tenantName}`);
  }

  function revoke(invite: InviteRow) {
    startTransition(async () => {
      const result = await revokeInvite(tenantId, invite.id);
      if (result.ok) toast.success(`Invite for ${invite.email} revoked`);
      else toast.error(result.error);
    });
  }

  return (
    <div className="flex flex-col gap-6">
      <Card>
        <CardHeader className="border-b">
          <CardTitle>Members</CardTitle>
          <CardDescription>
            People who can sign in to manage {tenantName}&apos;s bots. Owners also manage the team and provider keys.
          </CardDescription>
          {canManage && (
            <CardAction>
              <Button onClick={() => setInviting(true)}>
                <MailPlus />
                Invite
              </Button>
            </CardAction>
          )}
        </CardHeader>
        <CardContent>
          {users.length === 0 ? (
            <EmptyState
              icon={Users}
              title="No one has joined yet"
              description={
                canManage
                  ? "Invite the tenant's first owner. They'll set their own password and can invite the rest of their team."
                  : "Nobody has accepted an invite yet."
              }
              action={
                canManage && (
                  <Button variant="outline" onClick={() => setInviting(true)}>
                    <MailPlus />
                    Invite an owner
                  </Button>
                )
              }
            />
          ) : (
            <ul className="divide-y" aria-label="Members">
              {users.map((user) => (
                <li key={user.id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                  <div className={cn("flex min-w-0 items-center gap-3", !user.is_active && "opacity-60")}>
                    <span className="flex size-9 shrink-0 items-center justify-center rounded-full border bg-muted text-xs font-semibold text-muted-foreground">
                      {initials(user.name)}
                    </span>
                    <div className="flex min-w-0 flex-col">
                      <span className="flex items-center gap-2 truncate text-sm font-medium">
                        {user.name}
                        {user.id === viewerId && <span className="text-xs font-normal text-muted-foreground">(you)</span>}
                      </span>
                      <span className="truncate text-xs text-muted-foreground">
                        {user.email} · {user.lastSeenLabel}
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {!user.is_active && <Badge variant="outline">Deactivated</Badge>}
                    <Badge variant={user.role === "owner" ? "default" : "secondary"}>{ROLES[user.role]}</Badge>
                    {canManage && (
                      <DropdownMenu>
                        <DropdownMenuTrigger
                          render={<Button variant="ghost" size="icon-sm" aria-label={`Actions for ${user.name}`} />}
                        >
                          <MoreHorizontal />
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end" className="min-w-44">
                          {user.role === "member" ? (
                            <DropdownMenuItem onClick={() => change(user, { role: "owner" }, `${user.name} is now an owner`)}>
                              Make owner
                            </DropdownMenuItem>
                          ) : (
                            <DropdownMenuItem onClick={() => change(user, { role: "member" }, `${user.name} is now a member`)}>
                              Make member
                            </DropdownMenuItem>
                          )}
                          {user.is_active ? (
                            <DropdownMenuItem
                              onClick={() => change(user, { is_active: false }, `${user.name} was deactivated and signed out`)}
                            >
                              Deactivate
                            </DropdownMenuItem>
                          ) : (
                            <DropdownMenuItem onClick={() => change(user, { is_active: true }, `${user.name} can sign in again`)}>
                              Reactivate
                            </DropdownMenuItem>
                          )}
                          <DropdownMenuSeparator />
                          <DropdownMenuItem variant="destructive" onClick={() => setRemoving(user)}>
                            Remove from team
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      {invites && invites.length > 0 && (
        <Card>
          <CardHeader className="border-b">
            <CardTitle>Pending invites</CardTitle>
            <CardDescription>
              Links can&apos;t be shown again. To send a new link, invite the same email again; the old one stops working.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="divide-y" aria-label="Pending invites">
              {invites.map((invite) => (
                <li key={invite.id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                  <div className="flex min-w-0 flex-col">
                    <span className="truncate text-sm font-medium">{invite.email}</span>
                    <span className={cn("text-xs", invite.expired ? "text-destructive" : "text-muted-foreground")}>
                      {ROLES[invite.role]} · {invite.expiresLabel}
                    </span>
                  </div>
                  {canManage && (
                    <Button variant="ghost" size="sm" onClick={() => revoke(invite)}>
                      Revoke
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      {canManage && (
        <InviteDialog
          open={inviting}
          onClose={() => setInviting(false)}
          tenantId={tenantId}
          tenantName={tenantName}
          defaultRole={users.length === 0 ? "owner" : "member"}
        />
      )}
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(open) => !open && setRemoving(null)}
        title={removing ? `Remove ${removing.name}?` : ""}
        description="They're signed out and lose access to this tenant. Their past changes stay in the activity log."
        confirmLabel="Remove"
        destructive
        onConfirm={remove}
      />
    </div>
  );
}

function CopyLinkButton({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      type="button"
      className="w-full"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(value);
          setCopied(true);
          setTimeout(() => setCopied(false), 2000);
        } catch {
          toast.error("Couldn't copy. Select the link and copy it manually.");
        }
      }}
    >
      {copied ? <Check /> : <Copy />}
      {copied ? "Copied" : "Copy invite link"}
    </Button>
  );
}

function InviteDialog({
  open,
  onClose,
  tenantId,
  tenantName,
  defaultRole,
}: {
  open: boolean;
  onClose: () => void;
  tenantId: string;
  tenantName: string;
  defaultRole: TenantRole;
}) {
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<TenantRole>(defaultRole);
  const [error, setError] = useState<string>();
  const [created, setCreated] = useState<CreatedInvite | null>(null);
  const [pending, startTransition] = useTransition();

  function close() {
    if (pending) return;
    setEmail("");
    setRole(defaultRole);
    setError(undefined);
    setCreated(null); // the link is only ever held here, while the dialog is open
    onClose();
  }

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!email.trim()) {
      setError("Enter their email address.");
      return;
    }
    startTransition(async () => {
      const result = await createInvite(tenantId, email.trim(), role);
      if (!result.ok) {
        setError(result.fieldErrors?.email ? "Enter a valid email address." : result.error);
        return;
      }
      setCreated(result.data);
    });
  }

  const link = created ? `${window.location.origin}/invite/${created.token}` : "";

  return (
    <Dialog open={open} onOpenChange={(next) => !next && close()}>
      <DialogContent className="sm:max-w-md">
        {created ? (
          <>
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <Check className="size-4" />
                Invite ready
              </DialogTitle>
              <DialogDescription>
                Send this link to <strong className="break-all text-foreground">{created.email}</strong>. It works once
                and expires in 7 days.
              </DialogDescription>
            </DialogHeader>
            {/* min-w-0: a long unbroken link must wrap inside the dialog, not widen it. */}
            <div className="flex min-w-0 flex-col gap-2">
              <div className="flex min-w-0 items-start gap-2.5 rounded-lg border bg-muted/40 p-3">
                <Link2 className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
                <code className="min-w-0 font-mono text-xs leading-relaxed break-all select-all">{link}</code>
              </div>
              <CopyLinkButton value={link} />
              <p className="text-xs text-muted-foreground">
                You won&apos;t be able to see this link again after closing. If it&apos;s lost, invite the same email again.
              </p>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={close}>
                Done
              </Button>
            </DialogFooter>
          </>
        ) : (
          <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
            <DialogHeader>
              <DialogTitle>Invite to {tenantName}</DialogTitle>
              <DialogDescription>
                You&apos;ll get a one-time link to send them. They choose their own password when they open it.
              </DialogDescription>
            </DialogHeader>
            <div className="flex flex-col gap-2">
              <Label htmlFor="invite-email">Email</Label>
              <Input
                id="invite-email"
                type="email"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  setError(undefined);
                }}
                placeholder="name@company.com"
                aria-invalid={Boolean(error)}
                autoFocus
              />
              <FieldError message={error} />
            </div>
            <div className="flex flex-col gap-2">
              <Label>Role</Label>
              <Select items={ROLES} value={role} onValueChange={(v) => v && setRole(v as TenantRole)}>
                <SelectTrigger className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {(Object.keys(ROLES) as TenantRole[]).map((value) => (
                    <SelectItem key={value} value={value}>
                      {ROLES[value]}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <p className="text-xs text-muted-foreground">{ROLE_HINTS[role]}</p>
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={close} disabled={pending}>
                Cancel
              </Button>
              <Button type="submit" disabled={pending}>
                {pending && <Loader2 className="animate-spin" />}
                Create invite link
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
