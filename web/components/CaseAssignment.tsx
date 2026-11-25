"use client";

import { authenticatedFetch } from "@/lib/authenticated-fetch";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

type Engineer = { id: string; name: string; role: string; availability: string };

export function CaseAssignment({ caseId, assignedEngineer }: { caseId: string; assignedEngineer?: Engineer | null }) {
  const router = useRouter();
  const [engineers, setEngineers] = useState<Engineer[]>([]);
  const [selectedEngineer, setSelectedEngineer] = useState(assignedEngineer?.id ?? "");
  const [message, setMessage] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    async function loadEngineers() {
      try {
        const response = await authenticatedFetch("/api/engineers");
        if (!response.ok) throw new Error("engineer request failed");
        setEngineers(await response.json());
      } catch {
        setMessage("Could not load available engineers.");
      } finally {
        setIsLoading(false);
      }
    }
    void loadEngineers();
  }, []);

  async function assign() {
    if (!selectedEngineer || selectedEngineer === assignedEngineer?.id) return;
    setIsSaving(true);
    setMessage("");
    try {
      const response = await authenticatedFetch(`/api/cases/${caseId}/assign`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ assignee_id: selectedEngineer }),
      });
      if (!response.ok) throw new Error("assignment failed");
      setMessage("Assignment updated.");
      router.refresh();
    } catch {
      setMessage("Assignment failed. Check the case service and try again.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <section className="panel assignmentPanel" aria-labelledby="assignment-heading">
      <div className="cardHeader"><div><p className="eyebrow">Ownership</p><h2 id="assignment-heading">Case assignment</h2></div>{assignedEngineer && <span className="assignmentAvatar" aria-hidden="true">{assignedEngineer.name.split(" ").map((part) => part[0]).join("")}</span>}</div>
      {assignedEngineer ? <div className="currentAssignee"><div><strong>{assignedEngineer.name}</strong><span>{assignedEngineer.role}</span></div><span className="availableDot">Available</span></div> : <p className="muted">No engineer is assigned yet.</p>}
      <label htmlFor="engineer-select">Assign to</label>
      <div className="assignmentControls"><select id="engineer-select" value={selectedEngineer} onChange={(event) => setSelectedEngineer(event.target.value)} disabled={isLoading || isSaving}><option value="">Select an engineer</option>{engineers.map((engineer) => <option key={engineer.id} value={engineer.id}>{engineer.name} · {engineer.role}</option>)}</select><button type="button" onClick={assign} disabled={!selectedEngineer || selectedEngineer === assignedEngineer?.id || isLoading || isSaving}>{isSaving ? "Saving..." : assignedEngineer ? "Reassign" : "Assign"}</button></div>
      {message && <p className="muted" role="status">{message}</p>}
    </section>
  );
}