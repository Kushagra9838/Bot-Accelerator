import "server-only";

import { consoleFetch } from "@/lib/auth/dal";
import type { KnowledgeProfile } from "@/lib/types";

export function listKnowledgeProfiles() {
  return consoleFetch<KnowledgeProfile[]>("/admin/knowledge-profiles");
}
