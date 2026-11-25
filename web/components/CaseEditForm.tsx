"use client";

import { authenticatedFetch } from "@/lib/authenticated-fetch";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

export type ResolutionSuggestion = {
  text: string;
  /** Changes on every click, so taking the same suggestion twice still applies it. */
  nonce: number;
};

type CaseEditFormProps = {
  caseId: string;
  initialTitle: string;
  initialDescription: string;
  initialPriority: string;
  initialStatus: string;
  initialResolution?: string | null;
  /** An AI recommendation the engineer chose to start from (SCRUM-78). */
  suggestion?: ResolutionSuggestion | null;
  onSaved?: () => void;
};

export function CaseEditForm({ caseId, initialTitle, initialDescription, initialPriority, initialStatus, initialResolution, suggestion, onSaved }: CaseEditFormProps) {
  const router = useRouter();
  const [title, setTitle] = useState(initialTitle);
  const [description, setDescription] = useState(initialDescription);
  const [priority, setPriority] = useState(initialPriority);
  const [status, setStatus] = useState(initialStatus);
  const [resolution, setResolution] = useState(initialResolution ?? "");
  const [message, setMessage] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [isOpen, setIsOpen] = useState(false);

  // Taking an AI suggestion fills the field and opens the form, but confirms nothing:
  // the text is editable and nothing is saved until the engineer presses Save.
  useEffect(() => {
    if (!suggestion) return;
    setResolution(suggestion.text);
    setIsOpen(true);
    setMessage("Suggestion copied in. Edit it, then save to confirm it as the resolution.");
  }, [suggestion?.nonce, suggestion?.text]);

  // Shown whenever the case is being resolved, and kept on screen while a draft exists
  // so a suggestion taken before choosing Resolved does not vanish.
  const showResolution = status === "resolved" || resolution.trim().length > 0;
  const resolutionMissing = status === "resolved" && resolution.trim().length === 0;

  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (title.trim().length < 3 || description.trim().length < 10) {
      setMessage("Title must be at least 3 characters and description at least 10 characters.");
      return;
    }
    if (resolutionMissing) {
      setMessage("Add the final resolution before resolving this case.");
      return;
    }
    setIsSaving(true);
    setMessage("");
    try {
      const body: Record<string, string> = { title: title.trim(), description: description.trim(), priority, status };
      // Omitted rather than sent blank: the case service rejects an empty resolution,
      // and leaving it out keeps whatever is already stored.
      if (resolution.trim().length > 0) body.resolution = resolution.trim();
      const response = await authenticatedFetch(`/api/cases/${caseId}`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!response.ok) {
        const errorBody = await response.json().catch(() => null);
        // The typed text stays in the field: a rejected save must not cost the
        // engineer the resolution they just wrote.
        setMessage(errorBody?.detail?.[0]?.msg ?? errorBody?.detail ?? "Could not update the case. Check the entered values.");
        return;
      }
      setMessage("Case updated.");
      onSaved?.();
      router.refresh();
    } catch {
      setMessage("The case service is unavailable. Try again shortly.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <details className="panel caseEditPanel" open={isOpen} onToggle={(event) => setIsOpen(event.currentTarget.open)}>
      <summary>Edit case details</summary>
      <form onSubmit={save} noValidate>
        <label htmlFor="edit-title">Title<input id="edit-title" value={title} onChange={(event) => setTitle(event.target.value)} minLength={3} maxLength={160} required /></label>
        <label htmlFor="edit-description">Description<textarea id="edit-description" value={description} onChange={(event) => setDescription(event.target.value)} minLength={10} maxLength={5000} rows={5} required /></label>
        <div className="editFields"><label htmlFor="edit-priority">Priority<select id="edit-priority" value={priority} onChange={(event) => setPriority(event.target.value)}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label><label htmlFor="edit-status">Status<select id="edit-status" value={status} onChange={(event) => setStatus(event.target.value)}><option value="open">Open</option><option value="approved">Approved</option><option value="resolved">Resolved</option></select></label></div>
        {showResolution && (
          <label className="resolutionField" htmlFor="edit-resolution">
            Final resolution / What fixed the issue?
            <textarea
              id="edit-resolution"
              value={resolution}
              onChange={(event) => setResolution(event.target.value)}
              maxLength={10000}
              rows={5}
              required={status === "resolved"}
              aria-required={status === "resolved"}
              aria-describedby="edit-resolution-hint"
            />
            <span className="muted" id="edit-resolution-hint">
              Required to resolve the case. Saved with the case and added to the knowledge base, where engineers can find it when investigating similar cases.
            </span>
          </label>
        )}
        <div className="editActions"><button type="submit" disabled={isSaving}>{isSaving ? "Saving..." : "Save changes"}</button>{message && <p className="muted" role="status">{message}</p>}</div>
      </form>
    </details>
  );
}
