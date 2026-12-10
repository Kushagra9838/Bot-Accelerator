import { getViewer } from "@/lib/auth/dal";
import { listInvites, listUsers } from "@/lib/data/team";
import { getTenant } from "@/lib/data/tenants";
import { formatDateTime, isPast } from "@/lib/format";

import { TeamSection } from "./team-section";

/** A tenant's members and invites, for the super admin and the tenant's own users. */
export async function TeamPanel({ tenantId }: { tenantId: string }) {
  const viewer = await getViewer();
  const canManage = viewer.kind === "admin" || viewer.role === "owner";
  const [tenant, users, invites] = await Promise.all([
    getTenant(tenantId),
    listUsers(tenantId),
    canManage ? listInvites(tenantId) : Promise.resolve(null),
  ]);
  return (
    <TeamSection
      tenantId={tenantId}
      tenantName={tenant.name}
      canManage={canManage}
      viewerId={viewer.kind === "tenant_user" ? viewer.id : null}
      users={users.map((user) => ({
        ...user,
        lastSeenLabel: user.last_login_at ? `last signed in ${formatDateTime(user.last_login_at)}` : "never signed in",
      }))}
      invites={
        invites?.map((invite) => {
          const expired = isPast(invite.expires_at);
          return {
            ...invite,
            expired,
            expiresLabel: `${expired ? "expired" : "expires"} ${formatDateTime(invite.expires_at)}`,
          };
        }) ?? null
      }
    />
  );
}
