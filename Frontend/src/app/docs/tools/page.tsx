import type { Metadata } from "next";

import { CodeBlock, CodeTabs } from "@/components/docs/code";
import { A, C, Callout, Doc, DocHeader, H2, H3, P, Steps, Table, Ul } from "@/components/docs/prose";

export const metadata: Metadata = { title: "Tools (live data)" };

const NODE = `import express from "express";
import { createHmac, timingSafeEqual } from "node:crypto";

const app = express();
const SECRET = process.env.BOT_TOOL_SECRET; // whsec_…
const seen = new Set(); // use Redis with a 10-minute expiry in production

function verify(req) {
  const ts = Number(req.get("X-Bot-Timestamp"));
  const given = Buffer.from(req.get("X-Bot-Signature") ?? "");
  const expected = Buffer.from(
    "v1=" + createHmac("sha256", SECRET).update(\`\${ts}.\`).update(req.body).digest("hex"),
  );
  if (!ts || Math.abs(Date.now() / 1000 - ts) > 300) return false;          // too old
  if (given.length !== expected.length || !timingSafeEqual(given, expected)) return false;
  const id = req.get("X-Bot-Request-Id");
  if (seen.has(id)) return false;                                            // replayed
  seen.add(id);
  return true;
}

// express.raw: the signature covers the exact bytes, so verify BEFORE parsing JSON.
app.post("/bot-tools/order-status", express.raw({ type: "application/json" }), async (req, res) => {
  if (!verify(req)) return res.status(401).end();
  const { arguments: args, context } = JSON.parse(req.body);

  // Whose data: always context.user_id (set by BOT), never something from args.
  const order = await db.orders.findOne({ id: args.order_id, customerId: context.user_id });
  if (!order) return res.status(404).json({ error: "Order not found" });
  res.json({ status: order.status, eta: order.eta, model: order.model });
});

app.listen(4000);`;

const FASTAPI = `import hashlib, hmac, json, os, time
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

app = FastAPI()
SECRET = os.environ["BOT_TOOL_SECRET"].encode()  # whsec_…
seen: set[str] = set()  # use Redis with a 10-minute expiry in production


def verify(raw: bytes, headers) -> dict:
    ts, sig, request_id = (headers.get(h) for h in ("X-Bot-Timestamp", "X-Bot-Signature", "X-Bot-Request-Id"))
    if not ts or not ts.isdigit() or abs(time.time() - int(ts)) > 300:
        raise HTTPException(401)
    expected = "v1=" + hmac.new(SECRET, f"{ts}.".encode() + raw, hashlib.sha256).hexdigest()
    if not sig or not hmac.compare_digest(sig, expected) or request_id in seen:
        raise HTTPException(401)
    seen.add(request_id)
    return json.loads(raw)


@app.post("/bot-tools/order-status")
async def order_status(request: Request):
    payload = verify(await request.body(), request.headers)  # raw bytes, before parsing
    args, context = payload["arguments"], payload["context"]

    # Whose data: always context["user_id"] (set by BOT), never something from args.
    order = find_order(args["order_id"], customer_id=context["user_id"])
    if order is None:
        return JSONResponse({"error": "Order not found"}, status_code=404)
    return {"status": order.status, "eta": order.eta, "model": order.model}`;

const FLASK = `import hashlib, hmac, os, time
from flask import Flask, abort, jsonify, request

app = Flask(__name__)
SECRET = os.environ["BOT_TOOL_SECRET"].encode()  # whsec_…
seen: set[str] = set()  # use Redis with a 10-minute expiry in production


@app.post("/bot-tools/order-status")
def order_status():
    raw = request.get_data()  # raw bytes, before parsing
    ts = request.headers.get("X-Bot-Timestamp", "")
    sig = request.headers.get("X-Bot-Signature", "")
    request_id = request.headers.get("X-Bot-Request-Id", "")
    expected = "v1=" + hmac.new(SECRET, f"{ts}.".encode() + raw, hashlib.sha256).hexdigest()
    if (not ts.isdigit() or abs(time.time() - int(ts)) > 300
            or not hmac.compare_digest(sig, expected) or request_id in seen):
        abort(401)
    seen.add(request_id)

    payload = request.get_json()
    order = find_order(payload["arguments"]["order_id"], customer_id=payload["context"]["user_id"])
    if order is None:
        return jsonify(error="Order not found"), 404
    return jsonify(status=order.status, eta=order.eta, model=order.model)`;

const CURL_TEST = `# Send a correctly signed request to your endpoint, like BOT would.
SECRET='whsec_YOUR_SIGNING_SECRET'
URL='https://api.example.com/bot-tools/order-status'
TS=$(date +%s)
BODY='{"tool":"get_order_status","arguments":{"order_id":"LT-1001"},"context":{"user_id":"cust-42","conversation_id":null,"request_id":"manual-1","test":true}}'
SIG=$(printf '%s.%s' "$TS" "$BODY" | openssl dgst -sha256 -hmac "$SECRET" | sed 's/^.* //')

curl "$URL" \\
  -H "Content-Type: application/json" \\
  -H "X-Bot-Timestamp: $TS" \\
  -H "X-Bot-Signature: v1=$SIG" \\
  -H "X-Bot-Request-Id: manual-1" \\
  -d "$BODY"`;

export default function ToolsDocs() {
  return (
    <Doc href="/docs/tools">
      <DocHeader
        title="Tools (live data)"
        lead="A tool is an endpoint on your backend the bot can call mid-conversation, e.g. to look up an order. The model decides when to call it; your endpoint decides what data to return."
      />

      <H2>How a call works</H2>
      <Steps
        items={[
          <>A user asks “Where is my order LT-1001?”.</>,
          <>
            The model picks your tool and fills in its arguments: <C>{`{"order_id": "LT-1001"}`}</C>. BOT checks them
            against your input schema.
          </>,
          <>
            BOT sends a <strong>signed POST</strong> to your endpoint, with the user&apos;s ID in <C>context</C>.
          </>,
          <>Your endpoint verifies the signature and returns JSON.</>,
          <>The model reads your JSON and answers the user.</>,
        ]}
      />

      <H2>Add a tool</H2>
      <P>
        Bot → <strong>Tools</strong> → <strong>Add tool</strong>.
      </P>
      <Table
        head={["Field", "Rules", "Example"]}
        rows={[
          ["Name", <>Lowercase letters, digits and <C>_</C>, starting with a letter, up to 64. Unique per bot.</>, <C key="n">get_order_status</C>],
          [
            "Description",
            "Up to 1,024 characters. Tells the model when to use it, so be specific.",
            "Look up the signed-in customer's orders. Omit order_id to list them.",
          ],
          [
            "Endpoint URL",
            "Public https:// URL. No localhost, private IPs, credentials or #fragments.",
            <C key="u">https://api.example.com/bot-tools/order-status</C>,
          ],
          ["Input schema", "JSON Schema for the arguments (below).", "—"],
          ["Timeout (seconds)", "1 – 30, default 10.", "10"],
          [
            "Needs a user ID",
            <>On (default): only offered when the chat has a <C>user_id</C>. Turn off for public data like opening hours.</>,
            "On",
          ],
        ]}
      />
      <P>
        After saving you get the <strong>signing secret</strong> (<C>whsec_…</C>), shown once. Store it on your server as{" "}
        <C>BOT_TOOL_SECRET</C>. Lost it? <strong>Rotate secret</strong> in the tool&apos;s menu, then update your server
        (calls signed with the new secret start immediately). Up to 20 tools per bot; switch a tool off with its toggle.
      </P>

      <H2>Input schema</H2>
      <P>
        A JSON Schema with <C>&quot;type&quot;: &quot;object&quot;</C> at the top. Add a <C>description</C> to each field;
        the model reads it.
      </P>
      <CodeTabs
        tabs={[
          {
            lang: "s-required",
            label: "One required field",
            code: `{
  "type": "object",
  "properties": {
    "order_id": { "type": "string", "description": "Order number, e.g. LT-1001", "maxLength": 20 }
  },
  "required": ["order_id"],
  "additionalProperties": false
}`,
          },
          { lang: "s-none", label: "No arguments", code: `{ "type": "object", "properties": {} }` },
          {
            lang: "s-enum",
            label: "Choice + optional",
            code: `{
  "type": "object",
  "properties": {
    "department": { "type": "string", "enum": ["sales", "service", "parts"] },
    "date": { "type": "string", "format": "date", "description": "YYYY-MM-DD; omit for today" }
  },
  "required": ["department"],
  "additionalProperties": false
}`,
          },
          {
            lang: "s-number",
            label: "Numbers & lists",
            code: `{
  "type": "object",
  "properties": {
    "max_price": { "type": "number", "minimum": 0, "description": "In USD" },
    "seats": { "type": "integer", "minimum": 2, "maximum": 8 },
    "features": {
      "type": "array",
      "items": { "type": "string", "enum": ["awd", "hybrid", "third_row"] },
      "maxItems": 3
    }
  },
  "additionalProperties": false
}`,
          },
        ]}
      />
      <Ul>
        <li>
          Allowed keywords: <C>type</C>, <C>title</C>, <C>description</C>, <C>properties</C>, <C>required</C>,{" "}
          <C>additionalProperties</C> (true/false), <C>items</C>, <C>enum</C>, <C>default</C>, <C>format</C>,{" "}
          <C>pattern</C>, <C>minLength</C>, <C>maxLength</C>, <C>minimum</C>, <C>maximum</C>, <C>exclusiveMinimum</C>,{" "}
          <C>exclusiveMaximum</C>, <C>minItems</C>, <C>maxItems</C>.
        </li>
        <li>No <C>$ref</C>; up to 6 levels deep and 16 KB.</li>
        <li>Arguments that don&apos;t match the schema never reach your endpoint; the model is told what was wrong.</li>
      </Ul>

      <H2>What your endpoint receives</H2>
      <CodeBlock
        label="Request"
        code={`POST /bot-tools/order-status
Content-Type: application/json
User-Agent: BotPlatform-Tools/1.0
X-Bot-Timestamp: 1765356000
X-Bot-Signature: v1=5b1c0e…            HMAC-SHA256(secret, "<timestamp>.<raw body>"), hex
X-Bot-Request-Id: 3d2f8a61-…           unique per call

{
  "tool": "get_order_status",
  "arguments": { "order_id": "LT-1001" },
  "context": {
    "tenant_id": "0a77…",
    "bot_id": "9c41…",
    "conversation_id": "5f0c…",
    "user_id": "cust-42",
    "request_id": "3d2f8a61-…"
  }
}`}
      />
      <Table
        head={["Part", "Set by", "Trust it?"]}
        rows={[
          [<C key="a">arguments</C>, "The model, from the user's words", "No. Validate and treat as user input."],
          [<C key="c">context.user_id</C>, <>Your backend (the chat API&apos;s <C>user_id</C>)</>, "Yes. Use it to choose whose data to return."],
          [<C key="t">context.test</C>, <>Only on the console&apos;s <strong>Test</strong> button (<C>true</C>)</>, "Lets you skip side effects."],
        ]}
      />

      <H2>Build the endpoint</H2>
      <P>Verify the signature on the raw body, reject old or repeated requests, then return only that user&apos;s data.</P>
      <CodeTabs
        tabs={[
          { lang: "node", label: "Node.js (Express)", code: NODE },
          { lang: "python", label: "Python (FastAPI)", code: FASTAPI },
          { lang: "flask", label: "Python (Flask)", code: FLASK },
          { lang: "curl", label: "cURL (signed test)", code: CURL_TEST },
        ]}
      />
      <Callout type="warning">
        Filter by <C>context.user_id</C>, never by IDs from <C>arguments</C> alone. Otherwise a user could ask for someone
        else&apos;s order number and get it.
      </Callout>

      <H2>What to return</H2>
      <Table
        head={["You return", "The model sees", "Use for"]}
        rows={[
          ["2xx with JSON", "Your JSON (first 16,000 characters)", "The result. Keep it small: only fields the answer needs."],
          ["4xx with a short message", <C key="m">The tool returned an error (HTTP 404): {`{"error":"Order not found"}`}</C>, "Expected problems the bot should explain."],
          ["5xx, timeout, redirect", "The tool is unavailable right now.", "—"],
          ["Body over 64 KB", "The tool's response was too large.", "—"],
        ]}
      />
      <Ul>
        <li>Don&apos;t return internal IDs, secrets or other customers&apos; data: anything you return may be quoted to the user.</li>
        <li>Redirects aren&apos;t followed. Respond from the exact URL you registered.</li>
      </Ul>

      <H2>Test from the console</H2>
      <P>
        Tools → the tool&apos;s <strong>Test</strong> → enter <strong>Arguments</strong> (JSON) and a{" "}
        <strong>User ID</strong> → <strong>Send test request</strong>. You see the status, timing and exactly what the
        model would read. Test calls carry <C>&quot;test&quot;: true</C> and <C>conversation_id: null</C>, and aren&apos;t
        recorded as tool calls.
      </P>
      <H3>Example: public data, no user needed</H3>
      <CodeBlock
        label="Tool: get_store_hours · Needs a user ID: off"
        code={`Description: Opening hours for the sales, service and parts departments.
Input schema:  { "type": "object", "properties": {
                   "department": { "type": "string", "enum": ["sales", "service", "parts"] } } }

Your endpoint returns:
{ "department": "service", "today": "07:30–18:00", "saturday": "08:00–14:00", "sunday": "closed" }`}
      />
      <P>
        Tools with <em>Needs a user ID</em> off also work in the <A href="/docs/widget">website widget</A>.
      </P>

      <H2>Limits</H2>
      <Table
        head={["Limit", "Value"]}
        rows={[
          ["Tools per bot", "20"],
          ["Calls per message", "Up to 5 rounds of up to 5 parallel calls, 45 seconds in total"],
          ["Calls per bot", "120 per minute"],
          ["Arguments size", "8 KB"],
          ["Response size", "64 KB (16,000 characters passed to the model)"],
          ["Timeout per call", "1 – 30 seconds (your setting)"],
        ]}
      />
    </Doc>
  );
}
