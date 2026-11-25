"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import type { CaseSummary } from "@/components/CaseCard";

type StatusFilter = "all" | "open" | "approved" | "resolved";
type QueueFilter = "team" | "unassigned";
type PriorityFilter = "all" | "low" | "medium" | "high" | "critical";

const priorities: PriorityFilter[] = ["all", "low", "medium", "high", "critical"];
const statuses: StatusFilter[] = ["all", "open", "approved", "resolved"];
const CASES_PER_PAGE = 10;

function formatDate(value?: string) {
  if (!value || Number.isNaN(Date.parse(value))) return "Recently created";
  return new Intl.DateTimeFormat("en", { month: "short", day: "numeric", year: "numeric" }).format(new Date(value));
}

export function CaseList({ cases }: { cases: CaseSummary[] }) {
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [queueFilter, setQueueFilter] = useState<QueueFilter>("team");
  const [priorityFilter, setPriorityFilter] = useState<PriorityFilter>("all");
  const [sort, setSort] = useState("newest");
  const [selected, setSelected] = useState<string[]>([]);
  const [page, setPage] = useState(1);

  const visibleCases = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    return cases
      .filter((item) => statusFilter === "all" || item.status === statusFilter)
      .filter((item) => queueFilter === "team" || !item.assigned_engineer)
      .filter((item) => priorityFilter === "all" || item.priority === priorityFilter)
      .filter((item) => !normalizedQuery || `${item.title} ${item.description} ${item.id}`.toLowerCase().includes(normalizedQuery))
      .sort((first, second) => sort === "oldest"
        ? new Date(first.created_at ?? 0).getTime() - new Date(second.created_at ?? 0).getTime()
        : new Date(second.created_at ?? 0).getTime() - new Date(first.created_at ?? 0).getTime());
  }, [cases, priorityFilter, query, queueFilter, sort, statusFilter]);
  const totalPages = Math.ceil(visibleCases.length / CASES_PER_PAGE);
  const currentPage = Math.min(page, Math.max(totalPages, 1));
  const pageCases = visibleCases.slice((currentPage - 1) * CASES_PER_PAGE, currentPage * CASES_PER_PAGE);

  useEffect(() => {
    if (page > totalPages) setPage(Math.max(totalPages, 1));
  }, [page, totalPages]);

  const suggestedTitles = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    if (!normalizedQuery) return [];

    return [...new Set(cases
      .filter((item) => `${item.title} ${item.description} ${item.id}`.toLowerCase().includes(normalizedQuery))
      .map((item) => item.title))]
      .slice(0, 5);
  }, [cases, query]);

  const allVisibleSelected = pageCases.length > 0 && pageCases.every((item) => selected.includes(item.id));

  function toggleCase(id: string) {
    setSelected((current) => current.includes(id) ? current.filter((item) => item !== id) : [...current, id]);
  }

  function toggleVisibleCases() {
    setSelected((current) => allVisibleSelected
      ? current.filter((id) => !pageCases.some((item) => item.id === id))
      : [...new Set([...current, ...pageCases.map((item) => item.id)])]);
  }

  return (
    <section className="caseWorkspace" aria-label="Case workspace">
      <div className="caseToolbar">
        <div className="searchField">
          <span aria-hidden="true">⌕</span>
          <label htmlFor="case-search">Search cases</label>
          <input id="case-search" value={query} onChange={(event) => { setQuery(event.target.value); setPage(1); }} placeholder="Search by title, detail, or ID" list="case-suggestions" />
          <datalist id="case-suggestions">
            {suggestedTitles.map((title) => <option key={title} value={title} />)}
          </datalist>
          {query && <button className="clearSearch" type="button" onClick={() => { setQuery(""); setPage(1); }} aria-label="Clear search">×</button>}
        </div>
        <label className="sortField">Priority<select value={priorityFilter} onChange={(event) => { setPriorityFilter(event.target.value as PriorityFilter); setPage(1); }}>{priorities.map((item) => <option key={item} value={item}>{item === "all" ? "All priorities" : item}</option>)}</select></label>
        <label className="sortField">Sort by<select value={sort} onChange={(event) => { setSort(event.target.value); setPage(1); }}><option value="newest">Newest first</option><option value="oldest">Oldest first</option></select></label>
      </div>

      <div className="caseScopes" role="tablist" aria-label="Filter cases by queue">
        <button className="scopeTab unavailableScope" type="button" role="tab" aria-selected="false" aria-disabled="true" title="Sign-in is not connected to the web interface yet" disabled>
          My cases
        </button>
        <button className={queueFilter === "team" ? "scopeTab active" : "scopeTab"} type="button" role="tab" aria-selected={queueFilter === "team"} onClick={() => { setQueueFilter("team"); setPage(1); }}>
          Team queue <span>{cases.length}</span>
        </button>
        <button className={queueFilter === "unassigned" ? "scopeTab active" : "scopeTab"} type="button" role="tab" aria-selected={queueFilter === "unassigned"} onClick={() => { setQueueFilter("unassigned"); setPage(1); }}>
          Unassigned <span>{cases.filter((item) => !item.assigned_engineer).length}</span>
        </button>
      </div>

      <div className="caseFilters" role="tablist" aria-label="Filter cases by status">
        {statuses.map((item) => {
          const count = item === "all" ? cases.length : cases.filter((caseItem) => caseItem.status === item).length;
          return <button className={statusFilter === item ? "filterTab active" : "filterTab"} key={item} type="button" role="tab" aria-selected={statusFilter === item} onClick={() => { setStatusFilter(item); setPage(1); }}>{item === "all" ? "All" : item}<span>{count}</span></button>;
        })}
      </div>

      <div className="caseListHeader"><label className="selectAll"><input type="checkbox" checked={allVisibleSelected} onChange={toggleVisibleCases} aria-label="Select visible cases" /><span>{selected.length > 0 ? `${selected.length} selected` : `${visibleCases.length} ${visibleCases.length === 1 ? "case" : "cases"}`}</span></label>{selected.length > 0 && <button className="bulkAction" type="button" onClick={() => setSelected([])}>Clear selection</button>}</div>

      {visibleCases.length > 0 ? (
        <div className="caseTableViewport">
          <div className="caseTableHeader" aria-hidden="true">
            <span /><span>ID</span><span>Case</span><span>Assigned to</span><span>Priority</span><span>Status</span><span>Created</span><span />
          </div>
          <div className="caseList">{pageCases.map((item) => <article className={selected.includes(item.id) ? "caseRow selected" : "caseRow"} key={item.id}>
            <input className="caseCheckbox" type="checkbox" checked={selected.includes(item.id)} onChange={() => toggleCase(item.id)} aria-label={`Select ${item.title}`} />
            <span className="caseId">{item.id.slice(0, 8)}</span>
            <div className="caseRowMain"><h2><Link href={`/cases/${encodeURIComponent(item.id)}`}>{item.title}</Link></h2><p>{item.description}</p></div>
            <span className="caseAssignee">{item.assigned_engineer ? `Assigned to ${item.assigned_engineer.name}` : "Unassigned"}</span>
            <span className={item.priority ? `priority priority-${item.priority}` : "priority"}>{item.priority ?? "—"}</span>
            <span className={`status status-${item.status}`}>{item.status.replaceAll("_", " ")}</span>
            <span className="caseCreated">{formatDate(item.created_at)}</span>
            <Link className="caseOpen" href={`/cases/${encodeURIComponent(item.id)}`} aria-label={`Open ${item.title}`}>Open <span aria-hidden="true">→</span></Link>
          </article>)}</div>
        </div>
      ) : <div className="empty filteredEmpty"><h2>No matching cases</h2><p>Try a different search or queue filter.</p><button type="button" onClick={() => { setQuery(""); setStatusFilter("all"); setQueueFilter("team"); setPriorityFilter("all"); setPage(1); }}>Reset filters</button></div>}
      {totalPages > 1 && (
        <nav className="casePagination" aria-label="Case list pagination">
          <button type="button" onClick={() => setPage(currentPage - 1)} disabled={currentPage === 1}>Previous</button>
          <span aria-live="polite">Page {currentPage} of {totalPages}</span>
          <button type="button" onClick={() => setPage(currentPage + 1)} disabled={currentPage === totalPages}>Next</button>
        </nav>
      )}
    </section>
  );
}
