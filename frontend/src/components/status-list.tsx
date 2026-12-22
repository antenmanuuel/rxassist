import type {
  CacheStatus,
  DatabaseStatus,
  SystemStatus,
} from "@/lib/system-status";

type Row = { name: string; state: string; ok: boolean; help?: string };

const databaseRows: Record<DatabaseStatus, Omit<Row, "name">> = {
  ok: { state: "Connected", ok: true },
  unreachable: {
    state: "Not reachable",
    ok: false,
    help: "Start it with docker compose up -d, then check again.",
  },
  not_migrated: {
    state: "Needs setup",
    ok: false,
    help: "Run the database migrations, then check again.",
  },
};

function toRows(status: SystemStatus): Row[] {
  if (status.api === "unavailable") {
    return [
      {
        name: "API",
        state: "Not responding",
        ok: false,
        help: "Start the API service, then check again.",
      },
      { name: "Database", state: "Unknown until the API responds", ok: false },
    ];
  }
  return [
    { name: "API", state: "Running", ok: true },
    { name: "Database", ...databaseRows[status.database] },
    status.wordSearch
      ? { name: "OpenSearch", state: "Connected", ok: true }
      : {
          name: "OpenSearch",
          state: "Not ready",
          ok: false,
          help: "Search still works, but may miss matches. Start it with docker compose up -d and run rxassist-index.",
        },
    cacheRow(status.cache),
  ];
}

function cacheRow(cache: CacheStatus): Row {
  if (!cache) {
    return {
      name: "Redis",
      state: "Not connected",
      ok: false,
      help: "Everything still works, but repeated searches are slower. Start it with docker compose up -d.",
    };
  }
  const total = cache.hits + cache.misses;
  return {
    name: "Redis",
    state: "Connected",
    ok: true,
    help: total
      ? `${cache.hits.toLocaleString("en-US")} of ${total.toLocaleString("en-US")} searches were already known and answered from the cache.`
      : undefined,
  };
}

export function StatusList({ status }: { status: SystemStatus }) {
  return (
    <dl className="divide-y divide-line">
      {toRows(status).map((row) => (
        <div key={row.name} className="grid grid-cols-[7rem_1fr] py-2.5">
          <dt className="text-muted">{row.name}</dt>
          <dd>
            <span
              className={row.ok ? "font-medium" : "font-medium text-problem"}
            >
              {row.state}
            </span>
            {row.help && (
              <p className="mt-0.5 text-sm text-muted">{row.help}</p>
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function StatusListLoading() {
  return (
    <p role="status" className="min-h-[5.625rem] py-2.5 text-muted">
      Checking the API and database…
    </p>
  );
}
