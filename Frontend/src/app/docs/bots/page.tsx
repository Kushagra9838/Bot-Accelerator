import type { Metadata } from "next";

import { CodeBlock } from "@/components/docs/code";
import { A, C, Callout, Doc, DocHeader, H2, H3, P, Steps, Table, Ul } from "@/components/docs/prose";

export const metadata: Metadata = { title: "Bots & models" };

const PROMPT_DEALER = `You are the virtual assistant for Lakeside Toyota, a car dealership at
1200 Lakeshore Drive, Springfield. Help visitors with models, pricing,
test drives, financing and service.

- Be friendly and concise. Use short paragraphs.
- Only state facts from the knowledge base or tool results. If you don't
  know, say so and offer the sales line (555) 010-2200.
- Never guess prices, availability or order status.
- Don't discuss other dealerships.`;

const PROMPT_SUPPORT = `You are the support assistant for Acme Cloud.
Answer questions about billing, accounts and the product using the
knowledge base. Reply in the customer's language.

If a question needs account access (refunds, cancellations, password
resets), explain the steps and link to https://acme.example/support.
Keep answers under 120 words unless the user asks for detail.`;

const PROMPT_STRICT = `You answer questions about Northwind's return policy only.
Use only the knowledge base. If the answer isn't there, reply exactly:
"I don't have that information. Please email returns@northwind.example."
Refuse any other topic politely in one sentence.`;

export default function BotsDocs() {
  return (
    <Doc href="/docs/bots">
      <DocHeader
        title="Bots & models"
        lead="A bot is one chatbot with its own model, instructions, knowledge and integrations. Settings are grouped in tabs on the bot's page."
      />

      <H2>Create a bot</H2>
      <Steps
        items={[
          <>Bots → <strong>New bot</strong>.</>,
          <>Fill in <strong>General</strong> and <strong>Model</strong> (below). Everything else can wait.</>,
          <>Click <strong>Create bot</strong>. You land on the bot&apos;s page with all tabs available.</>,
        ]}
      />
      <P>
        To change an existing bot, edit any tab: a bar appears at the bottom with <strong>Save changes</strong> and{" "}
        <strong>Discard</strong>. Changes apply to the next message.
      </P>

      <H2>General</H2>
      <Table
        head={["Field", "Notes"]}
        rows={[
          ["Name", "Up to 200 characters. Shown in the console and as the widget's default title."],
          ["Description", "Internal note, never shown to visitors. Up to 2,000 characters."],
          [
            "Status",
            <>
              <strong>Active</strong> answers messages. <strong>Inactive</strong> keeps settings but refuses chats and hides
              the widget. A bot can only be active if its provider has a key.
            </>,
          ],
        ]}
      />

      <H2>Model</H2>
      <Table
        head={["Field", "Range", "Notes"]}
        rows={[
          ["Provider", "Anthropic, OpenAI, Google Gemini, xAI", "Needs a provider key. Switching provider resets Model to that provider's default."],
          ["Model", "Any model ID the provider accepts", "Pick a suggestion or type an ID, e.g. claude-sonnet-5-5, gpt-6-luna, gemini-4-neon, grok-4.3."],
          ["System prompt", "Up to 20,000 characters", "The bot's instructions. See examples below."],
          ["Temperature", "0 – 1", "Lower = consistent and factual (0.2–0.4 for support). Higher = more varied wording."],
          ["Max tokens", "1 – 64,000", "Longest reply allowed. 1,024 fits most chats; replies cut off at the limit."],
        ]}
      />

      <H2>Writing the system prompt</H2>
      <P>Say who the bot is, what it helps with, how to answer, and what to do when it doesn&apos;t know.</P>
      <H3>Sales assistant</H3>
      <CodeBlock label="System prompt" code={PROMPT_DEALER} />
      <H3>Customer support</H3>
      <CodeBlock label="System prompt" code={PROMPT_SUPPORT} />
      <H3>Strict, single-topic</H3>
      <CodeBlock label="System prompt" code={PROMPT_STRICT} />
      <Callout type="tip">
        You don&apos;t need to explain the knowledge base or tools in the prompt. BOT adds those instructions
        automatically, including telling the bot to ask anonymous visitors to sign in instead of guessing account
        details.
      </Callout>

      <H2>Other tabs</H2>
      <Table
        head={["Tab", "What it's for", "Guide"]}
        rows={[
          ["Widget", "Name, colour, avatar and welcome message of the chat bubble", <A key="w" href="/docs/widget">Website widget</A>],
          ["Embed", "Install code, allowed websites, daily limit, public key", <A key="e" href="/docs/widget">Website widget</A>],
          ["Knowledge", "Documents and search settings", <A key="k" href="/docs/knowledge">Knowledge base</A>],
          ["Tools", "Endpoints the bot can call for live data", <A key="t" href="/docs/tools">Tools</A>],
          ["API", "Secret API keys and request examples", <A key="a" href="/docs/chat-api">Chat API</A>],
        ]}
      />

      <H2>Delete a bot</H2>
      <Ul>
        <li>
          Bot page → <strong>Delete</strong>. Its widget stops loading, its API keys stop working, and it disappears from
          the console.
        </li>
        <li>
          To pause a bot instead, set <strong>Status</strong> to <C>Inactive</C>.
        </li>
      </Ul>
    </Doc>
  );
}
