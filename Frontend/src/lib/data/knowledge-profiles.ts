import "server-only";

import { adminFetch } from "@/lib/auth/dal";
import type { KnowledgeProfile } from "@/lib/types";

export function listKnowledgeProfiles() {
  return adminFetch<KnowledgeProfile[]>("/admin/knowledge-profiles");
}
