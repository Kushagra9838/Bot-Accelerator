/** The docs' pages, in reading order. Shown in the docs sidebar and as previous/next links. */
export const DOCS_NAV = [
  {
    group: "Get started",
    items: [
      { href: "/docs", title: "Overview & quick start" },
      { href: "/docs/team", title: "Team & roles" },
      { href: "/docs/provider-keys", title: "Provider keys" },
    ],
  },
  {
    group: "Build your bot",
    items: [
      { href: "/docs/bots", title: "Bots & models" },
      { href: "/docs/knowledge", title: "Knowledge base" },
      { href: "/docs/activity", title: "Activity log" },
    ],
  },
  {
    group: "Go live",
    items: [
      { href: "/docs/widget", title: "Website widget" },
      { href: "/docs/chat-api", title: "Chat API" },
      { href: "/docs/tools", title: "Tools (live data)" },
    ],
  },
  {
    group: "Help",
    items: [{ href: "/docs/troubleshooting", title: "Troubleshooting" }],
  },
] as const;

export type DocPage = { href: string; title: string };

export const DOCS_PAGES: DocPage[] = DOCS_NAV.flatMap((g): DocPage[] => [...g.items]);
