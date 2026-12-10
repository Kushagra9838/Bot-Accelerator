import { redirect } from "next/navigation";

import { TENANT_HOME_PATH } from "@/lib/auth/constants";

export default function Home() {
  redirect(TENANT_HOME_PATH);
}
