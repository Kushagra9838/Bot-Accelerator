import type { Metadata } from "next";

import { CodeBlock, CodeTabs } from "@/components/docs/code";
import { A, C, Callout, Doc, DocHeader, H2, P, Steps, Table, Ul } from "@/components/docs/prose";
import { PUBLIC_API_URL } from "@/lib/env";

export const metadata: Metadata = { title: "Chat API" };

export default function ChatApiDocs() {
  const api = PUBLIC_API_URL;
  const url = `${api}/api/v1/chat`;

  return (
    <Doc href="/docs/chat-api">
      <DocHeader
        title="Chat API"
        lead="Call your bot from your own backend: your design, your users, and tools that read their account data."
      />

      <H2>Before you start</H2>
      <Steps
        items={[
          <>
            Bot → <strong>API</strong> → <strong>Create key</strong>. Name it after where it&apos;s used (e.g. “Website
            backend”).
          </>,
          <>
            Copy the key (<C>sk_…</C>). It&apos;s shown <strong>once</strong>.
          </>,
          <>
            Store it as a secret on your server, e.g. <C>BOT_API_KEY</C>. Each key works for that bot only.
          </>,
        ]}
      />
      <Callout type="warning">
        Never put the API key in a web page or mobile app. Anyone could read it and use your provider credits. Browsers
        call <em>your</em> backend, which calls BOT. To chat from the browser without a backend, use the{" "}
        <A href="/docs/widget">widget</A>.
      </Callout>
      <P>
        Lost or leaked key? <strong>Revoke</strong> it on the API tab (requests with it fail with 401 immediately) and create
        a new one.
      </P>

      <H2>Send a message</H2>
      <CodeTabs
        tabs={[
          {
            lang: "curl",
            label: "cURL",
            code: `curl ${url} \\
  -H "Authorization: Bearer $BOT_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"message": "Do you have the RAV4 in blue?", "user_id": "cust-42"}'`,
          },
          {
            lang: "node",
            label: "Node.js",
            code: `const res = await fetch("${url}", {
  method: "POST",
  headers: {
    Authorization: \`Bearer \${process.env.BOT_API_KEY}\`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({ message: "Do you have the RAV4 in blue?", user_id: "cust-42" }),
});
const data = await res.json();
if (!res.ok) throw new Error(data.detail);
console.log(data.answer, data.conversation_id);`,
          },
          {
            lang: "python",
            label: "Python",
            code: `import os, requests

res = requests.post(
    "${url}",
    headers={"Authorization": f"Bearer {os.environ['BOT_API_KEY']}"},
    json={"message": "Do you have the RAV4 in blue?", "user_id": "cust-42"},
    timeout=60,
)
data = res.json()
if not res.ok:
    raise RuntimeError(data["detail"])
print(data["answer"], data["conversation_id"])`,
          },
        ]}
      />
      <Table
        head={["Field", "Type", "Notes"]}
        rows={[
          [<C key="m">message</C>, "string, required", "The user's message, 1 – 4,000 characters."],
          [<C key="c">conversation_id</C>, "string", "Omit to start a conversation; send it back to continue one."],
          [<C key="u">user_id</C>, "string", "Your ID for the user, up to 255 characters. See Identify users."],
          [<C key="s">stream</C>, "boolean", <>Default <C>false</C>. <C>true</C> streams the reply (below).</>],
        ]}
      />
      <CodeBlock
        label="Response · 200"
        code={`{
  "conversation_id": "5f0c2a6e-8a1b-4b0e-9a57-2c1d7b3e9f10",
  "message_id": "b1e4d2c0-3f5a-4c8e-9d71-0a6f2e8c4b93",
  "answer": "Yes! The 2026 RAV4 Hybrid comes in Blueprint and Cavalry Blue…",
  "sources": [
    {
      "document_id": "0d6a…",
      "filename": "RAV4 brochure.pdf",
      "section": "Colours",
      "page": 4,
      "similarity": 0.6123,
      "exact_match": false
    }
  ],
  "finish_reason": "stop",
  "usage": { "input_tokens": 1834, "output_tokens": 96 }
}`}
      />
      <Table
        head={["finish_reason", "Meaning"]}
        rows={[
          [<C key="1">stop</C>, "Complete answer."],
          [<C key="2">max_tokens</C>, "Cut off at the bot's Max tokens. Raise it on the Model tab."],
          [<C key="3">refusal</C>, "The model declined. answer is a polite refusal."],
          [<C key="4">other</C>, "Ended for another reason, e.g. it needed more tool calls than allowed."],
        ]}
      />

      <H2>Continue a conversation</H2>
      <P>
        Send the <C>conversation_id</C> from the first response with the <strong>same</strong> <C>user_id</C>. The bot sees
        the last 20 messages of the conversation.
      </P>
      <CodeTabs
        tabs={[
          {
            lang: "curl",
            label: "cURL",
            code: `curl ${url} \\
  -H "Authorization: Bearer $BOT_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"message": "And the price?", "conversation_id": "5f0c2a6e-8a1b-4b0e-9a57-2c1d7b3e9f10", "user_id": "cust-42"}'`,
          },
          {
            lang: "node",
            label: "Node.js",
            code: `body: JSON.stringify({
  message: "And the price?",
  conversation_id: data.conversation_id, // from the previous response
  user_id: "cust-42",                    // must match the first message
}),`,
          },
          {
            lang: "python",
            label: "Python",
            code: `json={
    "message": "And the price?",
    "conversation_id": data["conversation_id"],  # from the previous response
    "user_id": "cust-42",                        # must match the first message
},`,
          },
        ]}
      />

      <H2>Identify users</H2>
      <Ul>
        <li>
          <C>user_id</C> is <strong>your</strong> identifier (database ID, customer number). BOT never shows it to the
          model; it passes it to your <A href="/docs/tools">tools</A> as <C>context.user_id</C> so they return only that
          user&apos;s data.
        </li>
        <li>
          Always take it from your own login session on the server, never from the browser&apos;s request body.
        </li>
        <li>
          A conversation can only be continued with the <C>user_id</C> it started with (otherwise 404). Omit it for
          anonymous chats; tools marked <em>Needs a user ID</em> are then not offered.
        </li>
      </Ul>

      <H2>Stream the reply</H2>
      <P>
        With <C>&quot;stream&quot;: true</C> the response is <C>text/event-stream</C>. Each event is an{" "}
        <C>event:</C> line and a JSON <C>data:</C> line, separated by a blank line:
      </P>
      <CodeBlock
        label="Response · 200 (text/event-stream)"
        code={`event: start
data: {"conversation_id": "5f0c2a6e-8a1b-4b0e-9a57-2c1d7b3e9f10"}

event: sources
data: {"sources": [{"filename": "RAV4 brochure.pdf", "section": "Colours", "page": 4, ...}]}

event: delta
data: {"text": "Yes! The 2026 "}

event: delta
data: {"text": "RAV4 Hybrid comes in…"}

event: done
data: {"message_id": "b1e4d2c0-…", "finish_reason": "stop", "usage": {"input_tokens": 1834, "output_tokens": 96}}`}
      />
      <Table
        head={["Event", "Data", "When"]}
        rows={[
          [<C key="1">start</C>, <C key="d">{"{conversation_id}"}</C>, "First. Save the ID."],
          [<C key="1">sources</C>, <C key="d">{"{sources: [...]}"}</C>, "Knowledge passages used (may be empty)."],
          [<C key="1">delta</C>, <C key="d">{"{text}"}</C>, "Append to the answer, in order."],
          [<C key="1">tool_call</C>, <C key="d">{"{name}"}</C>, "A tool started. Show “Looking that up…”."],
          [<C key="1">tool_result</C>, <C key="d">{"{name, ok}"}</C>, "That tool finished."],
          [<C key="1">done</C>, <C key="d">{"{message_id, finish_reason, usage}"}</C>, "Last event on success."],
          [<C key="1">error</C>, <C key="d">{"{error}"}</C>, "Last event on failure; show the message."],
        ]}
      />
      <CodeTabs
        tabs={[
          {
            lang: "curl",
            label: "cURL",
            code: `curl -N ${url} \\
  -H "Authorization: Bearer $BOT_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"message": "Compare the RAV4 and the Highlander", "stream": true}'`,
          },
          {
            lang: "node",
            label: "Node.js",
            code: `const res = await fetch("${url}", {
  method: "POST",
  headers: { Authorization: \`Bearer \${process.env.BOT_API_KEY}\`, "Content-Type": "application/json" },
  body: JSON.stringify({ message: "Compare the RAV4 and the Highlander", stream: true }),
});
if (!res.ok) throw new Error((await res.json()).detail);

const decoder = new TextDecoder();
let buffer = "";
for await (const chunk of res.body) {
  buffer += decoder.decode(chunk, { stream: true });
  let end;
  while ((end = buffer.indexOf("\\n\\n")) !== -1) {
    const block = buffer.slice(0, end);
    buffer = buffer.slice(end + 2);
    const event = block.match(/^event: (.*)$/m)?.[1];
    const data = JSON.parse(block.match(/^data: (.*)$/m)?.[1] ?? "{}");
    if (event === "delta") process.stdout.write(data.text);
    if (event === "error") throw new Error(data.error);
  }
}`,
          },
          {
            lang: "python",
            label: "Python",
            code: `import json, os, requests

with requests.post(
    "${url}",
    headers={"Authorization": f"Bearer {os.environ['BOT_API_KEY']}"},
    json={"message": "Compare the RAV4 and the Highlander", "stream": True},
    stream=True,
    timeout=60,
) as res:
    if not res.ok:
        raise RuntimeError(res.json()["detail"])
    event = None
    for line in res.iter_lines(decode_unicode=True):
        if line.startswith("event: "):
            event = line[7:]
        elif line.startswith("data: "):
            data = json.loads(line[6:])
            if event == "delta":
                print(data["text"], end="", flush=True)
            elif event == "error":
                raise RuntimeError(data["error"])`,
          },
        ]}
      />

      <H2>Relay to your frontend</H2>
      <P>
        Your browser code calls your backend; your backend adds the API key and the signed-in user, and passes the stream
        through unchanged.
      </P>
      <CodeTabs
        tabs={[
          {
            lang: "node",
            label: "Node.js (Express)",
            code: `app.post("/api/chat", express.json(), async (req, res) => {
  const upstream = await fetch("${url}", {
    method: "POST",
    headers: { Authorization: \`Bearer \${process.env.BOT_API_KEY}\`, "Content-Type": "application/json" },
    body: JSON.stringify({
      message: req.body.message,
      conversation_id: req.body.conversation_id,
      user_id: req.user?.id, // from YOUR session, not the request body
      stream: true,
    }),
  });
  if (!upstream.ok) return res.status(upstream.status).json(await upstream.json());

  res.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-cache" });
  for await (const chunk of upstream.body) res.write(chunk);
  res.end();
});`,
          },
          {
            lang: "python",
            label: "Python (FastAPI)",
            code: `import os, httpx
from fastapi import Depends, FastAPI
from fastapi.responses import StreamingResponse

app = FastAPI()

@app.post("/api/chat")
async def chat(body: dict, user=Depends(current_user)):  # your auth dependency
    payload = {
        "message": body["message"],
        "conversation_id": body.get("conversation_id"),
        "user_id": str(user.id),  # from YOUR session, not the request body
        "stream": True,
    }

    async def relay():
        async with httpx.AsyncClient(timeout=60) as client:
            async with client.stream(
                "POST",
                "${url}",
                headers={"Authorization": f"Bearer {os.environ['BOT_API_KEY']}"},
                json=payload,
            ) as upstream:
                async for chunk in upstream.aiter_raw():
                    yield chunk

    return StreamingResponse(relay(), media_type="text/event-stream")`,
          },
        ]}
      />
      <Callout type="tip">
        Behind nginx, disable buffering for this route (<C>proxy_buffering off;</C>) or replies arrive all at once.
      </Callout>

      <H2>Read a conversation</H2>
      <P>
        Returns the latest messages, oldest first. <C>limit</C> is 1 – 200 (default 50). Any conversation of this bot can be
        read with its API key, so call it from your backend only.
      </P>
      <CodeTabs
        tabs={[
          {
            lang: "curl",
            label: "cURL",
            code: `curl "${url}/conversations/5f0c2a6e-8a1b-4b0e-9a57-2c1d7b3e9f10/messages?limit=50" \\
  -H "Authorization: Bearer $BOT_API_KEY"`,
          },
          {
            lang: "node",
            label: "Node.js",
            code: `const res = await fetch(\`${url}/conversations/\${conversationId}/messages?limit=50\`, {
  headers: { Authorization: \`Bearer \${process.env.BOT_API_KEY}\` },
});
const messages = await res.json(); // [{ id, role, content, sources, created_at }]`,
          },
          {
            lang: "python",
            label: "Python",
            code: `res = requests.get(
    f"${url}/conversations/{conversation_id}/messages",
    params={"limit": 50},
    headers={"Authorization": f"Bearer {os.environ['BOT_API_KEY']}"},
    timeout=30,
)
messages = res.json()  # [{"id", "role", "content", "sources", "created_at"}]`,
          },
        ]}
      />
      <CodeBlock
        label="Response · 200"
        code={`[
  { "id": "…", "role": "user", "content": "Do you have the RAV4 in blue?", "sources": null, "created_at": "2026-12-10T09:31:02Z" },
  { "id": "…", "role": "assistant", "content": "Yes! The 2026 RAV4 Hybrid…", "sources": [...], "created_at": "2026-12-10T09:31:05Z" }
]`}
      />

      <H2>Match the widget settings</H2>
      <P>Building your own chat UI? Read the bot&apos;s Widget tab settings:</P>
      <CodeBlock
        label="cURL"
        code={`curl ${url}/config -H "Authorization: Bearer $BOT_API_KEY"

{
  "bot_name": "Sales",
  "display_name": "Lakeside Toyota",
  "welcome_message": "Hi! How can I help you today?",
  "primary_color": "#eb2424",
  "avatar_url": "https://…/avatar.png",
  "position": "bottom-right",
  "active": true
}`}
      />
      <P>
        When <C>active</C> is <C>false</C> (bot inactive or workspace suspended), hide your chat UI.
      </P>

      <H2>Errors</H2>
      <P>
        Errors return JSON with a <C>detail</C> message, e.g. <C>{`{"detail": "This bot is not active."}`}</C>. In streams,
        failures after the start arrive as an <C>error</C> event instead.
      </P>
      <Table
        head={["Status", "detail (examples)", "What to do"]}
        rows={[
          ["401", "Invalid or revoked API key", "Check BOT_API_KEY; create a new key if it was revoked."],
          ["403", "This bot is not active. / This account is suspended.", "Activate the bot (General → Status) or contact support."],
          ["404", "Conversation not found", "Wrong conversation_id, or a different user_id than the one it started with."],
          ["409", "This bot has no Anthropic API key configured.", "An owner adds the provider key."],
          ["422", "A list of field errors", "Fix the request body (e.g. empty message, over 4,000 characters)."],
          ["429", "Rate limit exceeded for this API key", <>Wait the seconds in the <C>Retry-After</C> header, then retry.</>],
          ["502", "Anthropic rejected the bot's API key.", "The provider key is invalid; an owner replaces it."],
          ["503", "… rate limit or quota reached. Try again shortly.", "Provider is busy or out of credit. Retry with backoff; check provider billing."],
        ]}
      />

      <H2>Limits</H2>
      <Table
        head={["Limit", "Value"]}
        rows={[
          ["Requests per API key", "60 per minute"],
          ["Message length", "4,000 characters"],
          ["Conversation history sent to the model", "Last 20 messages"],
          ["Tool calls per message", "Up to 5 rounds, 5 calls per round, 45 seconds in total"],
        ]}
      />
    </Doc>
  );
}
