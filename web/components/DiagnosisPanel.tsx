"use client";

import { authenticatedFetch } from "@/lib/authenticated-fetch";

import { useEffect, useState } from "react";

export function DiagnosisPanel({
  caseId,
  diagnosis,
  initialStatus,
}: {
  caseId: string;
  diagnosis?: string | null;
  initialStatus: string;
}) {
  const [status, setStatus] = useState(initialStatus);
  const [note, setNote] = useState("");
  const [isApproving, setIsApproving] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    setStatus(initialStatus);
  }, [initialStatus]);

  async function approve() {
    setIsApproving(true);
    setMessage("Approving…");
    try {
      const response = await authenticatedFetch(`/api/cases/${caseId}/approve`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        // The note is recorded in the case timeline. Left out when blank, so the case
        // service applies its own default rather than storing an empty note.
        body: JSON.stringify(note.trim().length > 0 ? { note: note.trim() } : {}),
      });
      if (!response.ok) {
        setMessage("Approval failed. Check the case service.");
        return;
      }
      setStatus("approved");
      setMessage("Case approved.");
    } catch {
      setMessage("Could not reach the case service. Please try again.");
    } finally {
      setIsApproving(false);
    }
  }

  // Approval approves a diagnosis, so with no diagnosis there is nothing to approve and
  // this was an empty box above a button whose meaning had no referent. An already
  // approved case still shows, so the state stays visible. Setting a case to approved
  // without a diagnosis is still possible from the status field in the edit form.
  if (!diagnosis && status !== "approved") return null;

  return (
    <section className="panel" aria-labelledby="case-diagnosis-heading">
      <div className="cardHeader">
        <h2 id="case-diagnosis-heading">Case diagnosis</h2>
        <span className={`status status-${status}`}>{status}</span>
      </div>
      <p>{diagnosis ?? "No diagnosis has been generated yet."}</p>
      <p className="muted">
        This action approves the case and records the approval. It does not approve or execute AI recommendations.
      </p>
      {status !== "approved" && (
        <label htmlFor="approval-note">
          Approval note
          <textarea
            id="approval-note"
            value={note}
            onChange={(event) => setNote(event.target.value)}
            maxLength={1000}
            rows={3}
            placeholder="What was checked, and anything the next engineer should know. Optional."
          />
        </label>
      )}
      <button onClick={approve} type="button" disabled={status === "approved" || isApproving}>
        {isApproving ? "Approving case…" : "Approve this case"}
      </button>
      {message && <p className="muted" role="status">{message}</p>}
    </section>
  );
}
