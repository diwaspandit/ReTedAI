"use client";

import { useEffect, useRef, useState } from "react";

import { authenticatedFetch } from "@/lib/authenticated-fetch";
import {
  hasKnowledgeResultDetail,
  KnowledgeResultCard,
  KnowledgeResultDetailView,
  type KnowledgeResultDetail,
  type KnowledgeSearchResult,
} from "./KnowledgeResult";

type CaseSearchResponse = {
  case_id: string;
  search_mode: "hybrid" | "keyword_fallback";
  results: KnowledgeSearchResult[];
};

function isKnowledgeSearchResult(value: unknown): value is KnowledgeSearchResult {
  return typeof value === "object"
    && value !== null
    && "id" in value
    && typeof value.id === "string"
    && "title" in value
    && typeof value.title === "string"
    && "content" in value
    && typeof value.content === "string"
    && "score" in value
    && typeof value.score === "number"
    && Number.isFinite(value.score)
    && (!("type" in value) || typeof value.type === "string")
    && (!("snippet" in value) || typeof value.snippet === "string")
    && (!("source_ref" in value) || value.source_ref === null || typeof value.source_ref === "string");
}

function isCaseSearchResponse(value: unknown, caseId: string): value is CaseSearchResponse {
  return typeof value === "object"
    && value !== null
    && "case_id" in value
    && value.case_id === caseId
    && "search_mode" in value
    && (value.search_mode === "hybrid" || value.search_mode === "keyword_fallback")
    && "results" in value
    && Array.isArray(value.results)
    && value.results.every(isKnowledgeSearchResult);
}

function searchErrorMessage(status: number): string {
  if (status === 401) return "Your session has expired. Sign in again to load related knowledge.";
  if (status === 403) return "You do not have permission to search related knowledge.";
  if (status === 404) return "This case could not be found while searching related knowledge.";
  return "Could not load related knowledge. Please try again.";
}

function detailErrorMessage(status: number): string {
  if (status === 404) return "This knowledge result is no longer available.";
  if (status === 401 || status === 403) return "You do not have permission to view this knowledge result.";
  return "Could not load this knowledge result. Please try again.";
}

export function CaseKnowledgeResults({
  caseId,
  title,
  description,
}: {
  caseId: string;
  title: string;
  description: string;
}) {
  const [response, setResponse] = useState<CaseSearchResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const [selectedResult, setSelectedResult] = useState<KnowledgeSearchResult | null>(null);
  const [selectedDetail, setSelectedDetail] = useState<KnowledgeResultDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const detailRequestController = useRef<AbortController | null>(null);
  const detailHeadingRef = useRef<HTMLHeadingElement>(null);
  const resultButtonsRef = useRef(new Map<string, HTMLButtonElement>());
  const pendingFocusResultIdRef = useRef<string | null>(null);

  useEffect(() => {
    if (selectedResult) {
      detailHeadingRef.current?.focus();
    } else if (pendingFocusResultIdRef.current) {
      resultButtonsRef.current.get(pendingFocusResultIdRef.current)?.focus();
      pendingFocusResultIdRef.current = null;
    }
  }, [selectedResult]);

  useEffect(() => {
    const controller = new AbortController();
    detailRequestController.current?.abort();
    detailRequestController.current = null;
    pendingFocusResultIdRef.current = null;
    setResponse(null);
    setError("");
    setSelectedResult(null);
    setSelectedDetail(null);
    setDetailLoading(false);
    setDetailError("");
    setLoading(true);

    async function loadResults() {
      try {
        const searchResponse = await authenticatedFetch(
          `/api/knowledge/cases/${encodeURIComponent(caseId)}/search`,
          { signal: controller.signal },
        );
        if (!searchResponse.ok) {
          throw new Error(searchErrorMessage(searchResponse.status));
        }

        const payload: unknown = await searchResponse.json();
        if (!isCaseSearchResponse(payload, caseId)) {
          throw new Error("The knowledge service returned invalid case-search results.");
        }
        if (!controller.signal.aborted) setResponse(payload);
      } catch (caught) {
        if (!controller.signal.aborted) {
          setError(caught instanceof Error ? caught.message : "Could not load related knowledge. Please try again.");
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    void loadResults();
    return () => {
      controller.abort();
      detailRequestController.current?.abort();
      detailRequestController.current = null;
    };
  }, [caseId, title, description, retry]);

  useEffect(() => () => detailRequestController.current?.abort(), []);

  async function openResult(result: KnowledgeSearchResult) {
    detailRequestController.current?.abort();
    const controller = new AbortController();
    detailRequestController.current = controller;
    pendingFocusResultIdRef.current = result.id;
    setSelectedResult(result);
    setSelectedDetail(null);
    setDetailError("");
    setDetailLoading(true);

    try {
      const detailResponse = await authenticatedFetch(
        `/api/knowledge/documents/${encodeURIComponent(result.id)}`,
        { signal: controller.signal },
      );
      if (controller.signal.aborted) return;
      if (!detailResponse.ok) {
        setDetailError(detailErrorMessage(detailResponse.status));
        return;
      }

      const payload: unknown = await detailResponse.json();
      if (!hasKnowledgeResultDetail(payload) || payload.id !== result.id) {
        throw new Error("The knowledge service returned invalid result details.");
      }
      if (!controller.signal.aborted) setSelectedDetail(payload);
    } catch (caught) {
      if (!controller.signal.aborted) {
        setDetailError(caught instanceof Error
          ? caught.message
          : "Could not load this knowledge result. Please try again.");
      }
    } finally {
      if (!controller.signal.aborted) setDetailLoading(false);
    }
  }

  function returnToResults() {
    detailRequestController.current?.abort();
    detailRequestController.current = null;
    setSelectedResult(null);
    setSelectedDetail(null);
    setDetailLoading(false);
    setDetailError("");
  }

  const results = response?.results.slice(0, 5) ?? [];

  return (
    <section className="panel caseKnowledgePanel" aria-labelledby="related-knowledge-heading" aria-busy={loading}>
      <div className="cardHeader">
        <div>
          <p className="eyebrow">Existing solutions and guidance</p>
          <h2 id="related-knowledge-heading">Related knowledge</h2>
        </div>
      </div>

      {response?.search_mode === "hybrid" && (
        <p className="muted" aria-live="polite">Hybrid search</p>
      )}
      {response?.search_mode === "keyword_fallback" && (
        <p className="muted" aria-live="polite">
          Keyword-only fallback — results are based on matching words.
        </p>
      )}
      {loading && <p className="knowledgeMessage" role="status">Searching related knowledge…</p>}
      {error && (
        <div>
          <p className="knowledgeMessage knowledgeError" role="alert">{error}</p>
          <button type="button" className="knowledgeBackButton" onClick={() => setRetry((value) => value + 1)}>
            Retry knowledge search
          </button>
        </div>
      )}
      {!loading && !error && response && results.length === 0 && (
        <div className="knowledgeMessage knowledgeEmpty">
          <h3>No related knowledge found.</h3>
          <p>There are no relevant runbooks, documents, or previous cases for this case yet.</p>
        </div>
      )}
      {selectedResult ? (
        <KnowledgeResultDetailView
          result={selectedResult}
          detail={selectedDetail}
          loading={detailLoading}
          error={detailError}
          onBack={returnToResults}
          backLabel="Back to related results"
          headingRef={detailHeadingRef}
        />
      ) : results.length > 0 && (
        <section className="knowledgeResults" aria-label="Related knowledge results">
          {results.map((result) => (
            <KnowledgeResultCard
              key={result.id}
              result={result}
                openButtonRef={(button) => {
                  if (button) resultButtonsRef.current.set(result.id, button);
                  else resultButtonsRef.current.delete(result.id);
                }}
              onOpen={() => void openResult(result)}
              openLabel="Open source"
            />
          ))}
        </section>
      )}
    </section>
  );
}
