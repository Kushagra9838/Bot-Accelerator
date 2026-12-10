import type { Metadata } from "next";

import { A, C, Callout, Doc, DocHeader, H2, OwnerOnly, P, Steps, Table } from "@/components/docs/prose";

export const metadata: Metadata = { title: "Overview & quick start" };

export default function DocsHome() {
  return (
    <Doc href="/docs">
      <DocHeader
        title="Overview & quick start"
        lead="BOT runs AI chatbots for your website and apps. You choose the AI model, teach the bot from your documents, and put it on your site with one line of code or call it from your own backend."
      />

      <H2>Key terms</H2>
      <Table
        head={["Term", "Meaning"]}
        rows={[
          ["Workspace", "Your company's account on BOT. Everything below belongs to one workspace."],
          ["Bot", "One chatbot: its AI model, instructions, knowledge, look and integrations. You can have many."],
          ["Provider key", "Your API key for an AI provider (Anthropic, OpenAI, Google Gemini or xAI). Bots use it to answer; usage is billed to your provider account."],
          ["Knowledge base", "Documents a bot answers from (PDF, Word, text, Markdown)."],
          ["Widget", "The chat bubble you add to your website with a script tag."],
          ["API key", <>A secret key (<C>sk_…</C>) your backend uses to call the chat API for one bot.</>],
          ["Tool", "An endpoint on your backend the bot can call for live data, such as order status."],
        ]}
      />

      <H2>Quick start</H2>
      <Steps
        items={[
          <>
            <strong>Add a provider key</strong> <OwnerOnly /> · <A href="/docs/provider-keys">Provider keys</A>. Bots can&apos;t
            answer until there&apos;s a key for their provider.
          </>,
          <>
            <strong>Create a bot</strong> · Bots → New bot. Pick a provider and model, write the system prompt, save.{" "}
            <A href="/docs/bots">Bots & models</A>
          </>,
          <>
            <strong>Add knowledge</strong> · open the bot → Knowledge → Upload document, then turn on{" "}
            <em>Use knowledge base</em>. <A href="/docs/knowledge">Knowledge base</A>
          </>,
          <>
            <strong>Go live</strong> · either paste the widget code on your site (<A href="/docs/widget">Website widget</A>) or
            call the chat API from your backend (<A href="/docs/chat-api">Chat API</A>).
          </>,
          <>
            <strong>Invite your team</strong> <OwnerOnly /> · Team → Invite. <A href="/docs/team">Team & roles</A>
          </>,
        ]}
      />

      <H2>Widget or API?</H2>
      <Table
        head={["", "Website widget", "Chat API"]}
        rows={[
          ["Setup", "Paste one script tag", "Call an HTTP endpoint from your server"],
          ["Who's chatting", "Anonymous website visitors", "Your users, identified by your own user ID"],
          ["Account-specific tools (orders, bookings)", "No", "Yes"],
          ["Your own chat UI", "No (ready-made bubble)", "Yes"],
          ["Key used", "Public key (safe in web pages)", "Secret API key (server only)"],
        ]}
      />
      <Callout type="tip">
        Start with the widget to try your bot on a real page in minutes. Move to the API when you need signed-in
        features or your own design.
      </Callout>

      <H2>Who can do what</H2>
      <P>
        Workspaces have <strong>owners</strong> and <strong>members</strong>. Members build bots; owners also manage the
        team and provider keys. Full table in <A href="/docs/team">Team & roles</A>.
      </P>
    </Doc>
  );
}
