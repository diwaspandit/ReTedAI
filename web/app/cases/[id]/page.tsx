"use client";

import { AIAnalysisPanel } from "@/components/AIAnalysisPanel";
import { CaseAssignment } from "@/components/CaseAssignment";
import { CaseEditForm } from "@/components/CaseEditForm";
import { CaseKnowledgeResults } from "@/components/CaseKnowledgeResults";
import { DiagnosisPanel } from "@/components/DiagnosisPanel";
import { Timeline, type TimelineEvent } from "@/components/Timeline";
import {useEffect, useState} from "react";
import { authenticatedFetch } from "@/lib/authenticated-fetch";
import { useParams } from "next/navigation";

type Engineer = { id: string; name: string; role: string; availability: string };
type CaseDetail = { id: string; title: string; description: string; priority: string; status: string; diagnosis?: string | null; assigned_engineer?: Engineer | null; actions: TimelineEvent[] };

export default function CaseDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [item, setItem] = useState<CaseDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [caseRefresh, setCaseRefresh] = useState(0);

  useEffect(() => {
    let ignore = false;
    const controller = new AbortController();
    setItem((current) => current?.id === id ? current : null);
    setError(null);

    async function loadCase() {
      try {
        const response = await authenticatedFetch(`/api/cases/${encodeURIComponent(id)}`, {
          signal: controller.signal,
        });
        if (!response.ok) {
          throw new Error(response.status === 404 ? "Case not found." : "Could not load this case.");
        }
        const result: CaseDetail = await response.json();
        if (result.id !== id) {
          throw new Error("The case service returned a different case.");
        }
        if (!ignore) setItem(result);
      } catch (error) {
        if (!ignore && !controller.signal.aborted) {
          setError(error instanceof Error ? error.message : "Could not load this case.");
        }
      }
    }

    void loadCase();
    return () => {
      ignore = true;
      controller.abort();
    };
  }, [id, caseRefresh]);

  if (error) return <p role="alert">{error}</p>;
  if (!item || item.id !== id) return <p role="status">Loading case…</p>;

  return (
    <>
      <div className="pageHeading"><div><p className="eyebrow">Case {item.id.slice(0, 8)}</p><h2>{item.title}</h2><p>{item.description}</p><p>Priority: {item.priority}</p></div></div>
      <CaseEditForm
        caseId={item.id}
        initialTitle={item.title}
        initialDescription={item.description}
        initialPriority={item.priority}
        initialStatus={item.status}
        onSaved={() => setCaseRefresh((current) => current + 1)}
      />
      <div className="detailGrid"><div className="detailPrimary"><CaseKnowledgeResults caseId={item.id} title={item.title} description={item.description} /><AIAnalysisPanel key={item.id} caseId={item.id} /><CaseAssignment caseId={item.id} assignedEngineer={item.assigned_engineer} /><DiagnosisPanel caseId={item.id} diagnosis={item.diagnosis} initialStatus={item.status} /></div><Timeline events={item.actions ?? []} /></div>
    </>
  );
}
