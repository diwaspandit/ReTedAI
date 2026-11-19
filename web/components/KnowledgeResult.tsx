import type { ReactNode, Ref } from "react";

export type KnowledgeSearchResult = {
  id: string;
  title: string;
  content: string;
  score: number;
  source_ref?: string | null;
  type?: string;
  snippet?: string;
  relevanceScore?: number;
};

export type KnowledgeResultDetail = {
  id: string;
  title: string;
  content: string;
  type?: string;
  source_ref?: string | null;
};

export function sourceLabel(type: string | undefined): string {
  switch (type) {
    case "past_case":
      return "Previous case";
    case "runbook":
      return "Runbook";
    case "doc":
      return "Document";
    default:
      return "Knowledge result";
  }
}

export function hasKnowledgeResultDetail(value: unknown): value is KnowledgeResultDetail {
  return (
    typeof value === "object" &&
    value !== null &&
    "id" in value &&
    typeof value.id === "string" &&
    "title" in value &&
    typeof value.title === "string" &&
    "content" in value &&
    typeof value.content === "string" &&
    value.content.trim().length > 0 &&
    (!("type" in value) || typeof value.type === "string") &&
    (!("source_ref" in value) || value.source_ref === null || typeof value.source_ref === "string")
  );
}

function renderSnippet(snippet: string): ReactNode[] {
  const parts = snippet.split(/(<mark>|<\/mark>)/g);
  let highlighted = false;

  return parts.map((part, index) => {
    if (part === "<mark>") {
      highlighted = true;
      return null;
    }
    if (part === "</mark>") {
      highlighted = false;
      return null;
    }

    const text = part.replace(/&(lt|gt|quot|#x27|amp);/g, (entity) => {
      switch (entity) {
        case "&lt;": return "<";
        case "&gt;": return ">";
        case "&quot;": return '"';
        case "&#x27;": return "'";
        default: return "&";
      }
    });

    return highlighted ? <mark key={index}>{text}</mark> : text;
  });
}

export function KnowledgeResultCard({
  result,
  onOpen,
  openButtonRef,
  openLabel = "Open result",
}: {
  result: KnowledgeSearchResult;
  onOpen?: () => void;
  openButtonRef?: Ref<HTMLButtonElement>;
  openLabel?: string;
}) {
  return (
    <article className="knowledgeResult">
      <div className="knowledgeResultMeta">
        <span className="knowledgeType">{sourceLabel(result.type)}</span>
        <span className="knowledgeRelevance">
          Relevance {(result.relevanceScore ?? result.score).toFixed(2)}
        </span>
      </div>
      <h3>{result.title}</h3>
      <p>{result.snippet !== undefined ? renderSnippet(result.snippet) : result.content}</p>
      <span className="knowledgeResultId">ID: {result.id}</span>
      {result.source_ref && (
        <span className="knowledgeSourceReference">Source reference: {result.source_ref}</span>
      )}
      {onOpen && typeof result.content === "string" && result.content.trim() && (
        <button
          className="knowledgeOpenButton"
          type="button"
          ref={openButtonRef}
          onClick={onOpen}
        >
          {openLabel}
        </button>
      )}
    </article>
  );
}

export function KnowledgeResultDetailView({
  result,
  detail,
  loading,
  error,
  onBack,
  backLabel,
  headingRef,
}: {
  result: KnowledgeSearchResult;
  detail: KnowledgeResultDetail | null;
  loading: boolean;
  error: string;
  onBack: () => void;
  backLabel: string;
  headingRef?: Ref<HTMLHeadingElement>;
}) {
  return (
    <section className="knowledgeResult knowledgeResultDetail" aria-labelledby="knowledge-detail-heading">
      <div className="knowledgeResultMeta">
        <span className="knowledgeType">{sourceLabel(result.type)}</span>
        <span className="knowledgeRelevance">
          Relevance {(result.relevanceScore ?? result.score).toFixed(2)}
        </span>
      </div>
      <h3 id="knowledge-detail-heading" ref={headingRef} tabIndex={-1}>
        {detail?.title ?? result.title}
      </h3>
      {loading && <p className="knowledgeMessage" role="status">Loading result details…</p>}
      {error && <p className="knowledgeMessage knowledgeError" role="alert">{error}</p>}
      {detail && <p className="knowledgeDetailContent">{detail.content}</p>}
      <span className="knowledgeResultId">ID: {detail?.id ?? result.id}</span>
      {(detail?.source_ref ?? result.source_ref) && (
        <span className="knowledgeSourceReference">
          Source reference: {detail?.source_ref ?? result.source_ref}
        </span>
      )}
      <button className="knowledgeBackButton" type="button" onClick={onBack}>
        {backLabel}
      </button>
    </section>
  );
}
