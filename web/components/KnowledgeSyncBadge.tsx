/**
 * Where a resolved case stands with the knowledge base (SCRUM-78).
 *
 * Deliberately quiet. A sync that has not finished is normal for a moment and retries
 * itself, and there is nothing an engineer can do about a knowledge base that is down,
 * so this is information rather than an error: a small static dot and a plain sentence,
 * never an alert and never blinking. Its real job is to make a stalled queue visible
 * somewhere other than a container log.
 */

export type KnowledgeSync = {
  operation: string; // "publish" or "withdraw"
  status: string; // "pending", "synced", "failed" or "superseded"
  attempts: number;
};

type Tone = "pending" | "synced";

function describe(sync: KnowledgeSync): { tone: Tone; label: string; hint: string } | null {
  // A withdrawal is housekeeping after a reopen: the engineer asked for the case to be
  // open again, and whether its old document is gone yet is not their concern.
  // "superseded" means a newer row replaced this one, so there is nothing outstanding.
  if (sync.operation !== "publish" || sync.status === "superseded") return null;

  if (sync.status === "synced") {
    return {
      tone: "synced",
      label: "In the knowledge base",
      hint: "This solution can be found by engineers investigating similar cases.",
    };
  }

  // attempts separates "queued a second ago" from "has been failing", which read very
  // differently to someone looking at the case.
  if (sync.attempts > 0) {
    return {
      tone: "pending",
      label: "Not published yet — retrying automatically",
      hint: `The knowledge base could not be reached. ${sync.attempts} attempt${sync.attempts === 1 ? "" : "s"} so far; the case stays resolved either way.`,
    };
  }

  return {
    tone: "pending",
    label: "Publishing to the knowledge base…",
    hint: "The case is resolved. Its solution is being added to the knowledge base.",
  };
}

export function KnowledgeSyncBadge({ sync }: { sync?: KnowledgeSync | null }) {
  if (!sync) return null;
  const described = describe(sync);
  if (described === null) return null;

  return (
    <p className="syncBadge" role="status" title={described.hint}>
      <span className={`syncDot syncDot--${described.tone}`} aria-hidden="true" />
      {described.label}
    </p>
  );
}
