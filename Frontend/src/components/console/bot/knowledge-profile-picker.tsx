"use client";

import { Check } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { BotConfig, KnowledgeProfile, KnowledgeProfileSettings } from "@/lib/types";
import { cn } from "@/lib/utils";

const SETTING_KEYS: (keyof KnowledgeProfileSettings)[] = [
  "chunk_size",
  "chunk_overlap",
  "top_k",
  "min_similarity",
  "hybrid_search",
  "context_window",
];

export function isCustomised(rag: BotConfig["rag"], profile: KnowledgeProfile | undefined) {
  return !!profile && SETTING_KEYS.some((key) => rag[key] !== profile.settings[key]);
}

/** Pick what the bot is for; the choice fills in its retrieval settings. */
export function KnowledgeProfilePicker({
  profiles,
  rag,
  onSelect,
}: {
  profiles: KnowledgeProfile[];
  rag: BotConfig["rag"];
  onSelect: (profile: KnowledgeProfile) => void;
}) {
  const current = profiles.find((p) => p.id === rag.profile);
  const customised = isCustomised(rag, current);

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-2">
        <span className="text-sm font-medium">What is this bot&apos;s knowledge for?</span>
        {customised && <Badge variant="outline">Customised</Badge>}
      </div>
      <p className="text-xs text-muted-foreground">
        Choosing a profile tunes how documents are split and searched. You can still adjust each setting below.
      </p>
      <div className="grid gap-2 sm:grid-cols-2" role="radiogroup" aria-label="Knowledge profile">
        {profiles.map((profile) => {
          const selected = profile.id === rag.profile;
          return (
            <button
              key={profile.id}
              type="button"
              role="radio"
              aria-checked={selected}
              onClick={() => onSelect(profile)}
              className={cn(
                "flex flex-col gap-1 rounded-lg border p-3 text-left transition-colors outline-none hover:bg-muted/50 focus-visible:ring-3 focus-visible:ring-ring/50",
                selected && "border-primary bg-muted/40",
              )}
            >
              <span className="flex items-center justify-between gap-2 text-sm font-medium">
                {profile.label}
                {selected && <Check className="size-4" aria-hidden />}
              </span>
              <span className="text-xs text-muted-foreground">{profile.description}</span>
              <span className="text-xs text-muted-foreground/80">Best for: {profile.best_for}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
