import type { Metadata } from "next";

import { C, Callout, Doc, DocHeader, H2, OwnerOnly, P, Steps, Table, Ul } from "@/components/docs/prose";

export const metadata: Metadata = { title: "Team & roles" };

const Y = "✓";
const N = "—";

export default function TeamDocs() {
  return (
    <Doc href="/docs/team">
      <DocHeader title="Team & roles" lead="Invite people to your workspace and control what they can change." />

      <H2>Roles</H2>
      <Table
        head={["Can…", "Owner", "Member"]}
        rows={[
          ["Create, edit and delete bots", Y, Y],
          ["Upload documents, add tools, create API keys", Y, Y],
          ["See which provider keys are set", Y, Y],
          ["Add, replace or remove provider keys", Y, N],
          ["Invite people, change roles, deactivate or remove people", Y, N],
          ["See the team and the activity log", Y, Y],
        ]}
      />
      <P>
        The platform&apos;s support team can also open your workspace to help you. Their changes show as{" "}
        <strong>Platform support</strong> in the activity log, and they can never see or change your provider keys.
      </P>

      <H2>Invite someone</H2>
      <OwnerOnly />
      <Steps
        items={[
          <>Team → <strong>Invite</strong>.</>,
          <>Enter their email and choose <strong>Member</strong> or <strong>Owner</strong>.</>,
          <>Click <strong>Create invite link</strong>, then <strong>Copy invite link</strong> and send it to them (email, chat…).</>,
          <>They open the link, enter their name and a password (8+ characters), and land in the console.</>,
        ]}
      />
      <Callout type="warning">
        The link is shown once, works once and expires after 7 days. Lost it? Invite the same email again: a new link is
        created and the old one stops working.
      </Callout>
      <Ul>
        <li>An email can belong to one workspace only. Inviting an email that already has an account fails.</li>
        <li>
          Pending invites are listed under the team. <strong>Revoke</strong> cancels one.
        </li>
      </Ul>

      <H2>Change roles, deactivate, remove</H2>
      <OwnerOnly />
      <P>Team → the <C>⋯</C> menu next to a person:</P>
      <Table
        head={["Action", "Effect"]}
        rows={[
          ["Make owner / Make member", "Applies immediately, no new sign-in needed."],
          ["Deactivate", "Signs them out everywhere and blocks sign-in. Reactivate to undo."],
          ["Remove from team", "Deletes their account. Their past changes stay in the activity log."],
        ]}
      />
      <Callout>
        A workspace always keeps at least one active owner. To step down as the only owner, make someone else an owner
        first.
      </Callout>

      <H2>Your account</H2>
      <Ul>
        <li>
          Sign in at <C>/login</C>. After 10 sign-in attempts in a minute, wait a minute before trying again.
        </li>
        <li>
          Change your password in <strong>Account</strong>. Other devices are signed out; this one stays signed in.
        </li>
        <li>Forgot your password? Ask an owner to remove you and invite you again.</li>
        <li>If your workspace is suspended, nobody in it can sign in. Contact support.</li>
      </Ul>
    </Doc>
  );
}
