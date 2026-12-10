const dateFormat = new Intl.DateTimeFormat("en", { dateStyle: "medium" });
const dateTimeFormat = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" });

export const formatDate = (iso: string) => dateFormat.format(new Date(iso));
export const formatDateTime = (iso: string) => dateTimeFormat.format(new Date(iso));

export function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// Dates without a time (YYYY-MM-DD) are UTC days; format them in UTC so they don't shift.
const dayFormat = new Intl.DateTimeFormat("en", { month: "short", day: "numeric", timeZone: "UTC" });
export const formatDay = (isoDate: string) => dayFormat.format(new Date(isoDate));

const compactFormat = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });
export const formatCompact = (n: number) => compactFormat.format(n);

/** Two-letter monogram for avatars: first letters of the first and last word ("Demo Company" → "DC"). */
export function initials(name: string) {
  // Letters and digits only, so "Acme (temp)" gives "AT", not "A(".
  const words = name.match(/[\p{L}\p{N}]+/gu) ?? [];
  const second = words.length > 1 ? words[words.length - 1][0] : (words[0]?.[1] ?? "");
  return ((words[0]?.[0] ?? "") + second).toUpperCase();
}

/** Whether an ISO timestamp is already in the past. */
export const isPast = (iso: string) => new Date(iso).getTime() <= Date.now();
