"use client";

import { Check, Copy } from "lucide-react";
import { createContext, type ReactNode, useContext, useEffect, useState } from "react";

import { cn } from "@/lib/utils";

function CopyCode({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      aria-label="Copy code"
      className="flex size-7 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-background hover:text-foreground"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(value);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        } catch {
          // Clipboard blocked: the code is still selectable.
        }
      }}
    >
      {copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
    </button>
  );
}

/** One code sample with a label and a copy button. */
export function CodeBlock({ code, label }: { code: string; label?: string }) {
  return (
    <div className="overflow-hidden rounded-lg border bg-muted/40">
      <div className="flex h-9 items-center justify-between border-b px-3">
        <span className="text-xs font-medium text-muted-foreground">{label}</span>
        <CopyCode value={code} />
      </div>
      <pre className="overflow-x-auto p-3 font-mono text-[12.5px] leading-relaxed">{code}</pre>
    </div>
  );
}

const STORAGE_KEY = "docs-language";
const LanguageContext = createContext<{ lang: string; setLang: (lang: string) => void } | null>(null);

/** Keeps every code-tab group on the page (and across pages) on the reader's chosen language. */
export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState("curl");
  useEffect(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      // Restoring a saved preference after hydration, so server and first client render match.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      if (saved) setLangState(saved);
    } catch {}
  }, []);
  const setLang = (next: string) => {
    setLangState(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {}
  };
  return <LanguageContext.Provider value={{ lang, setLang }}>{children}</LanguageContext.Provider>;
}

export type CodeTab = {
  /** Groups tabs across the page: "curl", "node" or "python". */
  lang: string;
  label: string;
  code: string;
};

/** The same example in several languages. */
export function CodeTabs({ tabs }: { tabs: CodeTab[] }) {
  const ctx = useContext(LanguageContext);
  const [local, setLocal] = useState(tabs[0].lang);
  const wanted = ctx?.lang ?? local;
  const active = tabs.find((t) => t.lang === wanted) ?? tabs[0];
  const choose = (lang: string) => (ctx ? ctx.setLang(lang) : setLocal(lang));

  return (
    <div className="overflow-hidden rounded-lg border bg-muted/40">
      <div className="flex h-9 items-center justify-between gap-2 border-b pr-3 pl-1">
        <div role="tablist" className="flex min-w-0 gap-0.5 overflow-x-auto">
          {tabs.map((tab) => (
            <button
              key={tab.lang}
              type="button"
              role="tab"
              aria-selected={tab === active}
              onClick={() => choose(tab.lang)}
              className={cn(
                "h-7 shrink-0 rounded-md px-2.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground",
                tab === active && "bg-background text-foreground shadow-xs ring-1 ring-foreground/10",
              )}
            >
              {tab.label}
            </button>
          ))}
        </div>
        <CopyCode value={active.code} />
      </div>
      <pre role="tabpanel" className="overflow-x-auto p-3 font-mono text-[12.5px] leading-relaxed">
        {active.code}
      </pre>
    </div>
  );
}
