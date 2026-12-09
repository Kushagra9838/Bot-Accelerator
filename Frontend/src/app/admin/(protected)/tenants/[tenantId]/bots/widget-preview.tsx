"use client";

import { MessageCircle, SendHorizontal, X } from "lucide-react";
import { useState } from "react";

import { cn } from "@/lib/utils";
import type { BotConfig } from "@/lib/types";

/** Picks black or white text for readable contrast on the given hex colour. */
function readableTextOn(hex: string) {
  const match = /^#([0-9a-f]{6})$/i.exec(hex);
  if (!match) return "#ffffff";
  const n = Number.parseInt(match[1], 16);
  const [r, g, b] = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  const luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return luminance > 0.45 ? "#111111" : "#ffffff";
}

/** A static mock of the embeddable chat widget, driven by the widget config. */
export function WidgetPreview({ botName, widget }: { botName: string; widget: BotConfig["widget"] }) {
  const color = /^#[0-9a-f]{6}$/i.test(widget.primary_color) ? widget.primary_color : "#2563eb";
  const onColor = readableTextOn(color);
  const name = widget.display_name?.trim() || botName.trim() || "Your bot";
  const left = widget.position === "bottom-left";
  const avatar = widget.avatar_url?.trim();
  const [failedAvatar, setFailedAvatar] = useState<string>();
  const showAvatar = !!avatar && /^https?:\/\/\S+$/i.test(avatar) && failedAvatar !== avatar;

  return (
    <div
      className="relative h-[520px] overflow-hidden rounded-xl border bg-[radial-gradient(circle_at_1px_1px,var(--color-border)_1px,transparent_0)] bg-muted/40 [background-size:16px_16px]"
      aria-label="Chat widget preview"
    >
      <div className={cn("absolute bottom-4 flex flex-col gap-3", left ? "left-4 items-start" : "right-4 items-end")}>
        <div className="flex w-72 flex-col overflow-hidden rounded-2xl border bg-background shadow-xl">
          <div className="flex items-center gap-3 px-4 py-3" style={{ backgroundColor: color, color: onColor }}>
            {showAvatar ? (
              // eslint-disable-next-line @next/next/no-img-element -- arbitrary admin-provided URL
              <img
                src={avatar}
                alt=""
                onError={() => setFailedAvatar(avatar)}
                className="size-8 rounded-full bg-white/20 object-cover"
              />
            ) : (
              <span className="flex size-8 items-center justify-center rounded-full bg-white/20 text-sm font-semibold">
                {name[0]?.toUpperCase()}
              </span>
            )}
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm font-semibold">{name}</div>
              <div className="text-xs opacity-80">Typically replies instantly</div>
            </div>
            <X className="size-4 opacity-80" aria-hidden />
          </div>
          <div className="flex h-56 flex-col gap-2 overflow-y-auto p-4">
            <div className="max-w-[85%] rounded-2xl rounded-tl-sm bg-muted px-3 py-2 text-sm whitespace-pre-wrap break-words">
              {widget.welcome_message || "…"}
            </div>
          </div>
          <div className="flex items-center gap-2 border-t px-3 py-2">
            <span className="flex-1 text-sm text-muted-foreground">Type a message…</span>
            <SendHorizontal className="size-4" style={{ color }} aria-hidden />
          </div>
        </div>
        <span
          className="flex size-12 items-center justify-center rounded-full shadow-lg"
          style={{ backgroundColor: color, color: onColor }}
        >
          <MessageCircle className="size-5" aria-hidden />
        </span>
      </div>
    </div>
  );
}
