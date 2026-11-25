"use client";

import { authenticatedFetch } from "@/lib/authenticated-fetch";

import { useState, useEffect, useRef } from "react";
import { AnalysisError } from "./AnalysisError";

type AnalysisResponse = {
  case_id: string;
  causes: string[];
  recommendations: { step: number; text: string }[];
  source_model: string;
  generated_at: string;
};

function isAnalysisResponse(value: unknown): value is AnalysisResponse {
  if (typeof value !== "object" || value === null || !("case_id" in value) || !("causes" in value) || !("recommendations" in value) || !("source_model" in value) || !("generated_at" in value)) {
    return false;
  }

  return typeof value.case_id === "string"
    && Array.isArray(value.causes)
    && value.causes.every((cause: unknown) => typeof cause === "string")
    && Array.isArray(value.recommendations)
    && value.recommendations.every((recommendation: unknown) =>
      typeof recommendation === "object"
      && recommendation !== null
      && "step" in recommendation
      && typeof recommendation.step === "number"
      && "text" in recommendation
      && typeof recommendation.text === "string",
    )
    && typeof value.source_model === "string"
    && typeof value.generated_at === "string"
    && !Number.isNaN(Date.parse(value.generated_at));
}

async function readErrorMessage(response: Response): Promise<string> {
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return `Analysis failed (HTTP ${response.status}). Please try again.`;
  }

  if (typeof body === "object" && body !== null && "detail" in body && typeof body.detail === "string") {
    return body.detail;
  }

  return `Analysis failed (HTTP ${response.status}). Please try again.`;
}

/**
 * The recommended steps as a starting point for a resolution (SCRUM-78). Numbered the
 * way they are displayed, so what lands in the field is what the engineer just read.
 */
function asResolutionDraft(analysis: AnalysisResponse): string {
  return analysis.recommendations.map((recommendation) => `${recommendation.step}. ${recommendation.text}`).join("\n");
}

type AIAnalysisPanelProps = {
  caseId: string;
  /**
   * Offered only when the page can receive a draft. An AI recommendation is never a
   * confirmed solution: this hands editable text to the resolution field and the
   * engineer still has to confirm it by saving.
   */
  onUseSuggestion?: (text: string) => void;
};

export function AIAnalysisPanel({ caseId, onUseSuggestion }: AIAnalysisPanelProps) {
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [isLoadingSaved, setIsLoadingSaved] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [generationError, setGenerationError] = useState<string | null>(null);
  const [savedAnalysisRetry, setSavedAnalysisRetry] = useState(0);
  const generationController = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    async function displayMostRecentAnalysis() {
      setIsLoadingSaved(true);
      setLoadError(null);

      try {
        const response = await authenticatedFetch(`/api/ai/cases/${encodeURIComponent(caseId)}/analysis`, {
          cache: "no-store",
          signal: controller.signal,
        });
        if (controller.signal.aborted) return;

        let result: unknown;
        try {
          result = await response.json();
        } catch {
          if (!controller.signal.aborted) {
            setLoadError("The saved-analysis service returned an invalid response. Please try again.");
          }
          return;
        }
        if (controller.signal.aborted) return;

        if (!response.ok) {
          if (response.status === 404 && typeof result === "object" && result !== null
            && "detail" in result && result.detail === "No analysis yet") {
            setAnalysis(null);
            return;
          }
          if (response.status === 401) {
            setLoadError("Your session has expired or is not authenticated. Sign in again to load saved analysis.");
          } else if (response.status === 403) {
            setLoadError("You do not have permission to view this case's saved analysis.");
          } else if (response.status === 404) {
            setLoadError("This case could not be found.");
          } else if (response.status >= 500) {
            setLoadError("The saved-analysis service is unavailable. Please try again.");
          } else {
            setLoadError("Could not load saved analysis. Please try again.");
          }
          return;
        }

        if (!isAnalysisResponse(result) || result.case_id !== caseId) {
          setLoadError("The saved-analysis service returned an invalid response. Please try again.");
          return;
        }

        setAnalysis(result);
      } catch {
        if (!controller.signal.aborted) {
          setLoadError("Could not reach the saved-analysis service. Please try again.");
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoadingSaved(false);
        }
      }
    }

    void displayMostRecentAnalysis();
    return () => {
      controller.abort();
    };
  }, [caseId, savedAnalysisRetry]);

  async function analyzeCase() {
    const controller = new AbortController();
    generationController.current?.abort();
    generationController.current = controller;
    setIsGenerating(true);
    setGenerationError(null);

    try {
      const response = await authenticatedFetch(`/api/ai/cases/${encodeURIComponent(caseId)}/analyze`, {
        method: "POST",
        signal: controller.signal,
      });

      if (controller.signal.aborted) return;
      if (!response.ok) {
        const message = await readErrorMessage(response);
        if (!controller.signal.aborted) setGenerationError(message);
        return;
      }

      let result: unknown;
      try {
        result = await response.json();
      } catch {
        if (!controller.signal.aborted) {
          setGenerationError("The analysis service returned an invalid response. Please try again.");
        }
        return;
      }

      if (controller.signal.aborted) return;
      if (!isAnalysisResponse(result) || result.case_id !== caseId) {
        setGenerationError("The analysis service returned an invalid response. Please try again.");
        return;
      }

      setAnalysis(result);
      setLoadError(null);
    } catch {
      if (!controller.signal.aborted) {
        setGenerationError("Could not generate a new analysis. Please try again.");
      }
    } finally {
      if (generationController.current === controller) {
        generationController.current = null;
        if (!controller.signal.aborted) setIsGenerating(false);
      }
    }
  }

  useEffect(() => () => generationController.current?.abort(), []);

  const isBusy = isLoadingSaved || isGenerating;

  return (
    <section className="panel aiAnalysisPanel" aria-labelledby="ai-analysis-heading" aria-busy={isBusy}>
      <div className="cardHeader">
        <div>
          <p className="eyebrow">Recommendations for review</p>
          <h2 id="ai-analysis-heading">AI analysis</h2>
        </div>
      </div>
      <p className="muted">
        Suggestions for engineer review only; they are not confirmed solutions. Viewing them does not approve the case diagnosis or execute troubleshooting steps.
      </p>
      <div className="analysisActions">
        <button type="button" onClick={analyzeCase} disabled={isBusy}>
          {isGenerating ? "Generating analysis…" : analysis ? "Re-analyze" : "Analyze with AI"}
        </button>
        {isLoadingSaved && (
          <span className="analysisLoading" role="status">
            <span className="analysisSpinner" aria-hidden="true" />
            Loading saved analysis…
          </span>
        )}
        {isGenerating && (
          <span className="analysisLoading" role="status">
            <span className="analysisSpinner" aria-hidden="true" />
            Generating analysis…
          </span>
        )}
        {loadError && !isLoadingSaved && (
          <button type="button" onClick={() => setSavedAnalysisRetry((retry) => retry + 1)}>
            Retry loading saved analysis
          </button>
        )}
      </div>

      <AnalysisError message={loadError} />
      <AnalysisError message={generationError} />

      {!isLoadingSaved && !analysis && !loadError && (
        <p className="muted">No analysis yet. Select Analyze with AI to create one.</p>
      )}

      {analysis && (
        <div className="analysisResults" aria-live="polite">
          <p className="muted">
            {analysis.source_model === "local"
              ? "Generic local guidance — not AI generated"
              : "AI-generated recommendations — unverified"}
          </p>
          <p className="muted">
            Last analyzed:{" "}
            <time dateTime={analysis.generated_at}>
              {new Date(analysis.generated_at).toLocaleString()}
            </time>
          </p>
          <div>
            <h3>Possible causes</h3>
            <ul>
              {analysis.causes.map((cause, index) => <li key={`${index}-${cause}`}>{cause}</li>)}
            </ul>
          </div>
          <div>
            <h3>Recommended troubleshooting steps</h3>
            <ol>
              {analysis.recommendations.map((recommendation) => (
                <li key={recommendation.step} value={recommendation.step}>{recommendation.text}</li>
              ))}
            </ol>
            {onUseSuggestion && analysis.recommendations.length > 0 && (
              <div className="analysisActions">
                <button type="button" onClick={() => onUseSuggestion(asResolutionDraft(analysis))}>
                  Use as draft resolution
                </button>
                <span className="muted">
                  Copies these steps into the resolution field to edit. Nothing is confirmed until you save the case.
                </span>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
