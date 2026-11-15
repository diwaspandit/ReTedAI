"use client";

import { authenticatedFetch } from "@/lib/authenticated-fetch";

import { type FormEvent, type ReactNode, useEffect, useRef, useState } from "react";

const SEARCH_PAGE_SIZE = 10;

type SearchResult = {
  id: string;
  title: string;
  content: string;
  score: number;
  source_ref?: string | null;
  type?: string;
  snippet?: string;
  relevanceScore?: number;
};

type KnowledgeResultDetail = {
  id: string;
  title: string;
  content: string;
  type?: string;
  source_ref?: string | null;
};

function sourceLabel(type: string | undefined): string {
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

function hasKnowledgeResultDetail(value: unknown): value is KnowledgeResultDetail {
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

function resultDetailError(status: number): string {
  if (status === 404) return "This knowledge result is no longer available.";
  if (status === 401 || status === 403) return "You do not have permission to view this knowledge result.";
  return "Could not load this knowledge result. Please try again.";
}

function hasTitle(value: unknown): value is { title: string } {
  return typeof value === "object" && value !== null && "title" in value && typeof value.title === "string";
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

export default function KnowledgePage() {
  const [query, setQuery] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [suggestionsUnavailable, setSuggestionsUnavailable] = useState(false);
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selectedResult, setSelectedResult] = useState<SearchResult | null>(null);
  const [selectedResultDetail, setSelectedResultDetail] = useState<KnowledgeResultDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const detailHeadingRef = useRef<HTMLHeadingElement>(null);
  const resultButtonsRef = useRef(new Map<string, HTMLButtonElement>());
  const pendingFocusResultIdRef = useRef<string | null>(null);
  const detailRequestControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (selectedResult) {
      detailHeadingRef.current?.focus();
    } else if (pendingFocusResultIdRef.current) {
      resultButtonsRef.current.get(pendingFocusResultIdRef.current)?.focus();
      pendingFocusResultIdRef.current = null;
    }
  }, [selectedResult]);

  useEffect(() => () => detailRequestControllerRef.current?.abort(), []);

  useEffect(() => {
    const trimmedQuery = query.trim();
    setSuggestions([]);
    setSuggestionsUnavailable(false);

    if (trimmedQuery.length < 2) return;

    const controller = new AbortController();
    const timeout = window.setTimeout(async () => {
      try {
        const response = await authenticatedFetch(
          `/api/knowledge/search?q=${encodeURIComponent(trimmedQuery)}`,
          { signal: controller.signal },
        );
        if (!response.ok) throw new Error("Suggestions are temporarily unavailable.");

        const payload: unknown = await response.json();
        if (!Array.isArray(payload) || !payload.every(hasTitle)) {
          throw new Error("Suggestions are temporarily unavailable.");
        }
        if (!controller.signal.aborted) {
          setSuggestions([...new Set(payload.map(({ title }) => title))].slice(0, 5));
        }
      } catch {
        if (!controller.signal.aborted) setSuggestionsUnavailable(true);
      }
    }, 300);

    return () => {
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [query]);

  async function openResult(result: SearchResult) {
    detailRequestControllerRef.current?.abort();
    const controller = new AbortController();
    detailRequestControllerRef.current = controller;
    pendingFocusResultIdRef.current = result.id;
    setSelectedResult(result);
    setSelectedResultDetail(null);
    setDetailError("");
    setDetailLoading(true);

    try {
      const response = await authenticatedFetch(
        `/api/knowledge/documents/${encodeURIComponent(result.id)}`,
        { signal: controller.signal },
      );
      if (!response.ok) {
        setDetailError(resultDetailError(response.status));
        return;
      }

      const payload: unknown = await response.json();
      if (!hasKnowledgeResultDetail(payload) || payload.id !== result.id) {
        throw new Error("The knowledge service returned invalid result details.");
      }
      setSelectedResultDetail(payload);
    } catch {
      if (!controller.signal.aborted) {
        setDetailError("Could not load this knowledge result. Please try again.");
      }
    } finally {
      if (!controller.signal.aborted) setDetailLoading(false);
    }
  }

  function returnToSearchResults() {
    detailRequestControllerRef.current?.abort();
    detailRequestControllerRef.current = null;
    setSelectedResult(null);
    setSelectedResultDetail(null);
    setDetailLoading(false);
    setDetailError("");
  }

  async function loadResults(searchQuery: string, nextOffset: number, preserveCurrentPageOnError = false) {
    setLoading(true);
    setError("");
    try {
      const response = await authenticatedFetch(
        `/api/knowledge/search?q=${encodeURIComponent(searchQuery)}&offset=${nextOffset}`,
      );
      if (!response.ok) {
        throw new Error("Search is temporarily unavailable. Please try again.");
      }
      setResults(await response.json());
      setOffset(nextOffset);
      setHasMore(response.headers.get("X-Has-More") === "true");
      setSearched(true);
    } catch {
      if (!preserveCurrentPageOnError) {
        setResults([]);
        setHasMore(false);
        setSearched(true);
      }
      setError("Search is temporarily unavailable. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmedQuery = query.trim();
    if (!trimmedQuery) return;

    detailRequestControllerRef.current?.abort();
    detailRequestControllerRef.current = null;
    pendingFocusResultIdRef.current = null;
    setSelectedResult(null);
    setSelectedResultDetail(null);
    setDetailLoading(false);
    setDetailError("");
    setSubmittedQuery(trimmedQuery);
    setOffset(0);
    await loadResults(trimmedQuery, 0);
  }

  async function changePage(nextOffset: number) {
    if (!submittedQuery || loading) return;
    await loadResults(submittedQuery, nextOffset, true);
  }

  return (
    <section className="knowledgePage" aria-labelledby="knowledge-search-heading">
      <div className="knowledgeIntro">
        <p className="eyebrow">Search workspace</p>
        <h2 id="knowledge-search-heading">Find helpful support guidance</h2>
        <p>Search runbooks and previous support cases. Results match any word in your query.</p>
      </div>

      <form className="knowledgeSearch" onSubmit={search}>
        <label className="knowledgeQuery" htmlFor="knowledge-query">
          <span>Keywords</span>
          <input
            id="knowledge-query"
            name="q"
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="For example, VPN connection timeout"
            list="knowledge-suggestions"
            required
          />
          <datalist id="knowledge-suggestions">
            {suggestions.map((title) => <option key={title} value={title} />)}
          </datalist>
          <small>
            {suggestionsUnavailable
              ? "Suggestions are temporarily unavailable."
              : "Enter one or more words. Suggestions appear after two characters."}
          </small>
        </label>
        <label className="knowledgeSourceFilter" htmlFor="knowledge-source">
          <span>Source type</span>
          <select id="knowledge-source" disabled defaultValue="all">
            <option value="all">All sources</option>
            <option value="runbook">Runbooks</option>
            <option value="case">Previous cases</option>
          </select>
          <small>Source filtering will be available when the search API supports it.</small>
        </label>
        <button className="knowledgeSearchButton" type="submit" disabled={loading}>
          {loading ? "Searching…" : "Search"}
        </button>
      </form>

      <div className="knowledgeResultsHeader" aria-live="polite">
        <h2>Search results</h2>
        {searched && !error && (
          <span>{results.length} {results.length === 1 ? "result" : "results"}</span>
        )}
      </div>

      {error && <p className="knowledgeMessage knowledgeError" role="alert">{error}</p>}
      {loading && <p className="knowledgeMessage" role="status">Searching the knowledge base…</p>}
      {searched && !loading && !error && results.length === 0 && (
        <div className="knowledgeMessage knowledgeEmpty">
          <h3>No matching guidance found</h3>
          <p>Try different keywords or a broader description of the issue.</p>
        </div>
      )}
      {selectedResult ? (
        <section className="knowledgeResult knowledgeResultDetail" aria-labelledby="knowledge-detail-heading">
          <div className="knowledgeResultMeta">
            <span className="knowledgeType">{sourceLabel(selectedResult.type)}</span>
            <span className="knowledgeRelevance">
              Relevance {(selectedResult.relevanceScore ?? selectedResult.score).toFixed(2)}
            </span>
          </div>
          <h3 id="knowledge-detail-heading" ref={detailHeadingRef} tabIndex={-1}>
            {selectedResultDetail?.title ?? selectedResult.title}
          </h3>
          {detailLoading && <p className="knowledgeMessage" role="status">Loading result details…</p>}
          {detailError && <p className="knowledgeMessage knowledgeError" role="alert">{detailError}</p>}
          {selectedResultDetail && (
            <p className="knowledgeDetailContent">{selectedResultDetail.content}</p>
          )}
          <span className="knowledgeResultId">ID: {selectedResultDetail?.id ?? selectedResult.id}</span>
          {(selectedResultDetail?.source_ref ?? selectedResult.source_ref) && (
            <span className="knowledgeSourceReference">
              Source reference: {selectedResultDetail?.source_ref ?? selectedResult.source_ref}
            </span>
          )}
          <button
            className="knowledgeBackButton"
            type="button"
            onClick={returnToSearchResults}
          >
            Back to search results
          </button>
        </section>
      ) : results.length > 0 && (
        <section className="knowledgeResults" aria-label="Knowledge search results">
          {results.map((result) => (
            <article className="knowledgeResult" key={result.id}>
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
                <span className="knowledgeSourceReference">
                  Source reference: {result.source_ref}
                </span>
              )}
              {typeof result.content === "string" && result.content.trim() && (
                <button
                  className="knowledgeOpenButton"
                  type="button"
                  ref={(button) => {
                    if (button) {
                      resultButtonsRef.current.set(result.id, button);
                    } else {
                      resultButtonsRef.current.delete(result.id);
                    }
                  }}
                  onClick={() => openResult(result)}
                >
                  Open result
                </button>
              )}
            </article>
          ))}
        </section>
      )}
      {!selectedResult && (results.length > 0 || offset > 0) && (
        <nav className="knowledgePagination" aria-label="Search result pages">
          <button
            className="knowledgeBackButton"
            type="button"
            disabled={loading || offset === 0}
            onClick={() => changePage(Math.max(0, offset - SEARCH_PAGE_SIZE))}
          >
            Previous
          </button>
          <button
            className="knowledgeOpenButton"
            type="button"
            disabled={loading || !hasMore}
            onClick={() => changePage(offset + SEARCH_PAGE_SIZE)}
          >
            Next
          </button>
        </nav>
      )}
    </section>
  );
}
