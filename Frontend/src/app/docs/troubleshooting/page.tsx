import type { Metadata } from "next";

import { A, C, Doc, DocHeader, H2, Table } from "@/components/docs/prose";

export const metadata: Metadata = { title: "Troubleshooting" };

export default function TroubleshootingDocs() {
  return (
    <Doc href="/docs/troubleshooting">
      <DocHeader title="Troubleshooting" lead="Find the symptom, apply the fix." />

      <H2>Account & team</H2>
      <Table
        head={["Symptom", "Fix"]}
        rows={[
          ["“Invalid email or password.”", "Check both. Forgot the password? An owner removes you and invites you again."],
          ["“Too many sign-in attempts…”", "Wait one minute."],
          ["“This account is suspended.”", "Your workspace is suspended. Contact support."],
          ["“This invite link is invalid or has expired”", "Links work once and expire after 7 days. Ask an owner to invite you again."],
          ["“Someone with this email already has an account”", "An email belongs to one workspace. Use another email or remove the old account."],
          ["Can't change provider keys or the team", <>Only owners can. See <A key="t" href="/docs/team">Team & roles</A>.</>],
        ]}
      />

      <H2>Bots & answers</H2>
      <Table
        head={["Symptom", "Fix"]}
        rows={[
          ["Can't set a bot to Active", "Add a provider key for the bot's provider (owners)."],
          ["“I don't have that information” for things in your documents", "Check the document is Ready and Use knowledge base is on. Use Test search; lower Minimum similarity or turn on Hybrid search."],
          ["Answers include unrelated text", "Raise Minimum similarity or lower Results to retrieve."],
          ["Answers stop mid-sentence", <>finish_reason is <C key="m">max_tokens</C>: raise Max tokens on the Model tab.</>],
          ["Bot ignores your instructions", "Put the most important rules first in the system prompt, as short bullet points. Lower the temperature."],
          ["“Sorry, I couldn't finish looking that up.”", "The bot needed more tool calls than allowed. Make tool descriptions more specific so it calls the right one first."],
        ]}
      />

      <H2>Documents</H2>
      <Table
        head={["Symptom", "Fix"]}
        rows={[
          ["“No text could be extracted…”", "The PDF is scanned images. Upload a PDF with selectable text, or a Word/text file."],
          ["“This PDF is password-protected…”", "Upload an unprotected copy."],
          ["“Couldn't read this text file…”", "Save it as UTF-8 and upload again."],
          ["Stuck on Failed with an embeddings/key error", "Add an OpenAI or Gemini key, then Reprocess."],
          ["“This file is already uploaded to this bot”", "The same file is already there. Delete it first to replace it."],
        ]}
      />

      <H2>Website widget</H2>
      <Table
        head={["Symptom", "Fix"]}
        rows={[
          ["No bubble; console says “This website isn't allowed…”", "Add the exact host (and port) to Embed → Allowed domains."],
          ["No bubble; console says “Unknown widget key”", "The public key was rotated or mistyped. Copy the install code again."],
          ["No bubble, no console message", "The bot is Inactive or the workspace is suspended."],
          ["“This chat has reached its limit for today.”", "Raise Embed → Daily message limit."],
          ["“Sorry, I can't reply right now…”", "Usually a provider key problem. Test the bot via the API to see the exact error."],
          ["Bot asks visitors to sign in for order questions", <>Expected: widget visitors are anonymous. Use the <A key="c" href="/docs/chat-api">Chat API</A> with <C key="u">user_id</C>.</>],
        ]}
      />

      <H2>Chat API & tools</H2>
      <Table
        head={["Symptom", "Fix"]}
        rows={[
          ["401 Invalid or revoked API key", "Use a current key from the bot's API tab, sent as Authorization: Bearer sk_…"],
          ["404 Conversation not found", "Send the same user_id the conversation started with, or start a new conversation."],
          ["429 Rate limit exceeded", "60 requests per minute per key. Wait Retry-After seconds; spread load over several keys/bots if needed."],
          ["Streamed reply arrives all at once", "A proxy is buffering. In nginx: proxy_buffering off; for the chat route."],
          ["The bot never calls your tool", "Check the tool is enabled, its description says when to use it, and (if Needs a user ID is on) the request has a user_id."],
          ["“The tool is unavailable right now.”", "Your endpoint timed out, returned 5xx or a redirect, or isn't publicly reachable over https. Use the tool's Test button."],
          ["Your endpoint returns 401 to BOT", "Wrong signing secret, or the signature is checked on parsed JSON instead of the raw body. Check the server clock (5-minute window)."],
        ]}
      />
    </Doc>
  );
}
