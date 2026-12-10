import type { Metadata } from "next";

import { CodeBlock, CodeTabs } from "@/components/docs/code";
import { A, C, Callout, Doc, DocHeader, H2, H3, P, Steps, Table, Ul } from "@/components/docs/prose";
import { PUBLIC_API_URL } from "@/lib/env";

export const metadata: Metadata = { title: "Website widget" };

const PK = "pk_YOUR_PUBLIC_KEY";

export default function WidgetDocs() {
  const tag = `<script src="${PUBLIC_API_URL}/widget.js" data-bot="${PK}" async></script>`;

  return (
    <Doc href="/docs/widget">
      <DocHeader
        title="Website widget"
        lead="A chat bubble for your website, added with one script tag. Visitors chat with your bot straight from their browser."
      />

      <H2>Install</H2>
      <Steps
        items={[
          <>
            Bot → <strong>Widget</strong>: set the display name, welcome message, colour, avatar and position. The preview
            updates as you type.
          </>,
          <>
            Bot → <strong>Embed</strong> → <strong>Allowed domains</strong>: add every site the widget will run on (rules
            below). Save.
          </>,
          <>
            Copy the <strong>Install code</strong> and paste it just before <C>&lt;/body&gt;</C> on every page that should
            show the chat.
          </>,
          <>Reload your site. The bubble appears in the corner you chose.</>,
        ]}
      />
      <CodeBlock label="HTML" code={tag} />
      <P>
        The install code on the Embed tab already contains your bot&apos;s public key. The look comes from the Widget tab at
        load time, so later changes need no code change.
      </P>

      <H2>Allowed domains</H2>
      <P>
        The widget only loads on sites in this list. An empty list turns the widget off. Enter host names only, without{" "}
        <C>https://</C> or paths.
      </P>
      <Table
        head={["Entry", "Allows", "Doesn't allow"]}
        rows={[
          [<C key="1">example.com</C>, <C key="2">https://example.com</C>, <><C>www.example.com</C>, <C>shop.example.com</C></>],
          [<C key="1">www.example.com</C>, <C key="2">https://www.example.com</C>, <C key="3">https://example.com</C>],
          [<C key="1">*.example.com</C>, <><C>shop.example.com</C>, <C>a.b.example.com</C></>, <C key="3">example.com</C>],
          [<C key="1">localhost:3000</C>, <C key="2">http://localhost:3000</C>, <><C>localhost:3001</C>, <C>localhost</C></>],
          [<C key="1">example.com:8443</C>, <C key="2">https://example.com:8443</C>, <C key="3">https://example.com</C>],
        ]}
      />
      <Callout type="tip">
        Most sites need two entries: <C>example.com</C> and <C>www.example.com</C>. Add <C>localhost:PORT</C> while testing
        locally, and remove it when you go live.
      </Callout>

      <H2>Open the chat from your own button</H2>
      <P>
        Add <C>data-bot-open</C> to any element. No JavaScript needed.
      </P>
      <CodeBlock
        label="HTML"
        code={`<button type="button" data-bot-open>Chat with us</button>

<a href="#" data-bot-open>Questions? Ask our assistant</a>`}
      />
      <P>
        From your own scripts, use <C>window.BotWidget</C> (available once the widget has loaded):
      </P>
      <CodeBlock
        label="JavaScript"
        code={`// Open or close the chat
window.BotWidget?.open();
window.BotWidget?.close();

// Open automatically after 20 seconds on the pricing page
if (location.pathname === "/pricing") {
  setTimeout(() => window.BotWidget?.open(), 20000);
}

// Open when the page URL has ?chat=1
if (new URLSearchParams(location.search).has("chat")) {
  window.addEventListener("load", () => window.BotWidget?.open());
}`}
      />

      <H2>Frameworks & site builders</H2>
      <CodeTabs
        tabs={[
          { lang: "html", label: "Plain HTML", code: `<!-- Before </body> on every page -->\n${tag}` },
          {
            lang: "nextjs",
            label: "Next.js",
            code: `// app/layout.tsx
import Script from "next/script";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        {children}
        <Script
          src="${PUBLIC_API_URL}/widget.js"
          data-bot="${PK}"
          strategy="afterInteractive"
        />
      </body>
    </html>
  );
}`,
          },
          {
            lang: "react",
            label: "React",
            code: `// Load once, e.g. in App.tsx
import { useEffect } from "react";

export function ChatWidget() {
  useEffect(() => {
    if (document.querySelector("script[data-bot]")) return;
    const s = document.createElement("script");
    s.src = "${PUBLIC_API_URL}/widget.js";
    s.dataset.bot = "${PK}";
    s.async = true;
    document.body.appendChild(s);
  }, []);
  return null;
}`,
          },
          {
            lang: "wordpress",
            label: "WordPress",
            code: `<?php
// In your (child) theme's functions.php, or paste the script tag into a
// "header & footer code" plugin's footer box instead.
add_action('wp_footer', function () { ?>
  ${tag}
<?php });`,
          },
        ]}
      />

      <H2>Limits</H2>
      <Table
        head={["Limit", "Value", "Visitor sees"]}
        rows={[
          ["Messages per visitor", "10 per minute", "“Too many messages. Please wait a moment and try again.”"],
          ["Messages per IP address", "20 per minute", "Same as above"],
          [
            "Daily message limit (Embed tab)",
            "1 – 100,000 per day (UTC), default 500",
            "“This chat has reached its limit for today. Please try again tomorrow.”",
          ],
          ["Message length", "4,000 characters", "—"],
        ]}
      />
      <P>
        The daily limit caps what anonymous visitors can spend from your provider account. Raise it as traffic grows.
      </P>

      <H2>What visitors get</H2>
      <Ul>
        <li>Replies stream in as they&apos;re written. On phones the chat opens full screen.</li>
        <li>
          The chat survives page reloads in the same browser. <C>↺</C> starts a new conversation; <C>Esc</C> closes it.
        </li>
        <li>
          Visitors are <strong>anonymous</strong>. Tools marked <em>Needs a user ID</em> are never offered; the bot asks
          them to sign in instead of guessing (e.g. for “where is my order?”). For signed-in features use the{" "}
          <A href="/docs/chat-api">Chat API</A>.
        </li>
        <li>If something fails, visitors see a short generic message. The real reason stays private.</li>
      </Ul>

      <H2>Public key</H2>
      <P>
        Embed → <strong>Public key</strong> identifies the bot in the install code. It&apos;s safe to publish.{" "}
        <strong>Rotate</strong> issues a new one: the old install code stops working until you update every site.
      </P>

      <H2>Widget not showing?</H2>
      <P>Open the browser&apos;s developer console on your site and look for a <C>[bot-widget]</C> message:</P>
      <Table
        head={["Console message / symptom", "Fix"]}
        rows={[
          ["This website isn't allowed to use this chat widget.", "Add the exact host (and port, if any) to Allowed domains and save."],
          ["Unknown widget key", "The public key is wrong or was rotated. Copy the install code again."],
          ["Missing data-bot attribute with the bot's public key.", <>The script tag lost its <C>data-bot</C> attribute.</>],
          ["No message, no bubble", "The bot is Inactive, or your workspace is suspended. Set Status to Active."],
        ]}
      />
      <H3>Testing locally</H3>
      <P>
        Serve your page over <C>http://localhost:PORT</C> (opening the file directly as <C>file://</C> won&apos;t work) and
        add <C>localhost:PORT</C> to Allowed domains.
      </P>
    </Doc>
  );
}
