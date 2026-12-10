import type { Metadata } from "next";

import { Doc, DocHeader, H2, P, Table, Ul } from "@/components/docs/prose";

export const metadata: Metadata = { title: "Activity log" };

export default function ActivityDocs() {
  return (
    <Doc href="/docs/activity">
      <DocHeader
        title="Activity log"
        lead="Every change made in the console, who made it and when. Everyone in the workspace can see it under Activity (latest 100 changes)."
      />

      <H2>{"What's recorded"}</H2>
      <Table
        head={["Area", "Changes"]}
        rows={[
          ["Bots", "Created, updated, deleted, public key rotated"],
          ["Knowledge", "Document uploaded, deleted, reprocessed"],
          ["Tools", "Added, updated, deleted, secret rotated, tested"],
          ["API keys", "Created, revoked"],
          ["Provider keys", "Set or removed (the key itself is never logged)"],
          ["Team", "Invite created or revoked, role or access changed, person removed"],
          ["Workspace", "Details or status changed by platform support"],
        ]}
      />

      <H2>Not recorded</H2>
      <Ul>
        <li>Viewing pages, test searches and sign-ins.</li>
        <li>Failed attempts (e.g. a save rejected for an invalid field).</li>
        <li>Conversations. Use the chat API&apos;s conversation endpoint to read those.</li>
      </Ul>

      <H2>{"Who's who"}</H2>
      <Table
        head={["Shown as", "Means"]}
        rows={[
          ["You", "Your own changes"],
          ["An email address", "Someone in your workspace (kept even after they're removed)"],
          ["Platform support", "The platform team, e.g. while helping you"],
        ]}
      />
      <P>Bot names in entries link to the bot. Deleted bots show as “a deleted bot”.</P>
    </Doc>
  );
}
