import "server-only";

import { revalidatePath } from "next/cache";
import { unstable_rethrow } from "next/navigation";

import { ApiError } from "@/lib/api";
import type { ActionResult } from "@/lib/types";

type ValidationIssue = { loc: (string | number)[]; msg: string };

/** Turns FastAPI's 422 detail list into { "config.model.temperature": "message" }. */
function fieldErrorsFrom(data: unknown): Record<string, string> {
  if (!Array.isArray(data)) return {};
  const errors: Record<string, string> = {};
  for (const issue of data as ValidationIssue[]) {
    const path = issue.loc.filter((part) => part !== "body").join(".");
    errors[path] ??= issue.msg.replace(/^Value error, /, "");
  }
  return errors;
}

/** Runs an API mutation and converts backend errors into an ActionResult for the UI. */
export async function runAction<T>(fn: () => Promise<T>): Promise<ActionResult<T>> {
  try {
    return { ok: true, data: await fn() };
  } catch (error) {
    unstable_rethrow(error); // let redirect() / notFound() through
    if (error instanceof ApiError) {
      if (error.status === 422 && Array.isArray(error.data)) {
        return { ok: false, error: "Please fix the highlighted fields.", fieldErrors: fieldErrorsFrom(error.data) };
      }
      return { ok: false, error: error.detail };
    }
    console.error("Action failed", error);
    return { ok: false, error: "Something went wrong. Please try again." };
  }
}

/** Refreshes both consoles after a change (the super admin and tenant users can see the same data). */
export function revalidateConsole() {
  revalidatePath("/admin", "layout");
  revalidatePath("/dashboard", "layout");
}
