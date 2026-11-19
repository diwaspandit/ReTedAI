"use client";

import { authenticatedFetch } from "@/lib/authenticated-fetch";

import { useState } from "react";
import { useRouter } from "next/navigation";

type CaseEditFormProps = {
  caseId: string;
  initialTitle: string;
  initialDescription: string;
  initialPriority: string;
  initialStatus: string;
  onSaved?: () => void;
};

export function CaseEditForm({ caseId, initialTitle, initialDescription, initialPriority, initialStatus, onSaved }: CaseEditFormProps) {
  const router = useRouter();
  const [title, setTitle] = useState(initialTitle);
  const [description, setDescription] = useState(initialDescription);
  const [priority, setPriority] = useState(initialPriority);
  const [status, setStatus] = useState(initialStatus);
  const [message, setMessage] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (title.trim().length < 3 || description.trim().length < 10) {
      setMessage("Title must be at least 3 characters and description at least 10 characters.");
      return;
    }
    setIsSaving(true);
    setMessage("");
    try {
      const response = await authenticatedFetch(`/api/cases/${caseId}`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ title: title.trim(), description: description.trim(), priority, status }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        setMessage(body?.detail?.[0]?.msg ?? body?.detail ?? "Could not update the case. Check the entered values.");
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
    <details className="panel caseEditPanel">
      <summary>Edit case details</summary>
      <form onSubmit={save} noValidate>
        <label htmlFor="edit-title">Title<input id="edit-title" value={title} onChange={(event) => setTitle(event.target.value)} minLength={3} maxLength={160} required /></label>
        <label htmlFor="edit-description">Description<textarea id="edit-description" value={description} onChange={(event) => setDescription(event.target.value)} minLength={10} maxLength={5000} rows={5} required /></label>
        <div className="editFields"><label htmlFor="edit-priority">Priority<select id="edit-priority" value={priority} onChange={(event) => setPriority(event.target.value)}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="critical">Critical</option></select></label><label htmlFor="edit-status">Status<select id="edit-status" value={status} onChange={(event) => setStatus(event.target.value)}><option value="open">Open</option><option value="approved">Approved</option><option value="resolved">Resolved</option></select></label></div>
        <div className="editActions"><button type="submit" disabled={isSaving}>{isSaving ? "Saving..." : "Save changes"}</button>{message && <p className="muted" role="status">{message}</p>}</div>
      </form>
    </details>
  );
}