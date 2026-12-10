import type { Metadata } from "next";

import { A, C, Callout, Doc, DocHeader, H2, OwnerOnly, P, Steps, Table, Ul } from "@/components/docs/prose";

export const metadata: Metadata = { title: "Provider keys" };

export default function ProviderKeysDocs() {
  return (
    <Doc href="/docs/provider-keys">
      <DocHeader
        title="Provider keys"
        lead="Your bots use your own AI provider accounts. Add a key for each provider your bots use; usage is billed by that provider to you."
      />

      <H2>Supported providers</H2>
      <Table
        head={["Provider", "Chat models", "Embeddings (knowledge base)"]}
        rows={[
          ["Anthropic", "✓", "—"],
          ["OpenAI", "✓", <>✓ <C>text-embedding-3-small</C></>],
          ["Google Gemini", "✓", <>✓ <C>gemini-embedding-2</C></>],
          ["xAI Grok", "✓", "—"],
        ]}
      />
      <Callout type="tip">
        A bot that uses documents needs an <strong>OpenAI or Gemini</strong> key for embeddings, even if it chats with
        Anthropic or xAI.
      </Callout>

      <H2>Add or replace a key</H2>
      <OwnerOnly />
      <Steps
        items={[
          <>Create an API key in your provider&apos;s dashboard.</>,
          <>Provider keys → <strong>Add key</strong> (or <strong>Replace</strong>) next to the provider.</>,
          <>Paste the key and save.</>,
        ]}
      />
      <Ul>
        <li>
          Keys are encrypted and never shown again. The page shows only the last 4 characters (e.g. <C>••••kwAA</C>).
        </li>
        <li>Replacing a key takes effect on the next message. Bots don&apos;t need to be re-saved.</li>
        <li>Members and platform support can see which providers have a key, never the key itself.</li>
      </Ul>

      <H2>Remove a key</H2>
      <OwnerOnly />
      <P>
        Click the trash icon. The key is deleted and every <strong>active</strong> bot using that provider is switched to{" "}
        <strong>inactive</strong>, so it stops answering. Add a key again and reactivate the bots under{" "}
        <A href="/docs/bots">General → Status</A>.
      </P>

      <H2>Common errors</H2>
      <Table
        head={["You see", "Fix"]}
        rows={[
          ["“No Anthropic API key for …” on a bot", "Add a key for the bot's provider, or switch the bot to a provider that has one."],
          ["“Anthropic rejected the bot's API key.” in chat", "The key is wrong or revoked at the provider. Replace it."],
          ["“… rate limit or quota reached”", "Your provider account is out of credit or over its limits. Check billing there."],
          ["Documents stay “Failed” with an embeddings error", "Add an OpenAI or Gemini key, then Reprocess the documents."],
        ]}
      />
    </Doc>
  );
}
