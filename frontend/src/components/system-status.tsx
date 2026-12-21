import { connection } from "next/server";

import { StatusList } from "@/components/status-list";
import { getSystemStatus } from "@/lib/system-status";

export async function SystemStatus() {
  // Status must be read for each request, never while the page is being built.
  await connection();
  return <StatusList status={await getSystemStatus()} />;
}
