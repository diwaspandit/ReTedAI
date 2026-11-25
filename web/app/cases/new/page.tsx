"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useRef, useState } from "react";

import { createCase } from "@/lib/create-case";

export default function NewCasePage() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [descriptionLength, setDescriptionLength] = useState(0);

  const requestPending = useRef(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (requestPending.current) return;
    const form = new FormData(event.currentTarget);
    requestPending.current = true;
    setIsSubmitting(true);
    setError("");
    try {
      const created = await createCase({
        title: String(form.get("title") ?? ""),
        description: String(form.get("description") ?? ""),
        priority: String(form.get("priority") ?? ""),
      });
      router.push(`/cases/${encodeURIComponent(created.id)}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not create the case.");
      requestPending.current = false;
      setIsSubmitting(false);
    }
  }

  return (
    <section className="caseCreatePage">
      <div className="caseCreateIntro">
        <a className="backLink" href="/">Back to cases</a>
        <p className="eyebrow">New investigation</p>
        <h2>Bring an issue into focus.</h2>
        <p className="introCopy">Tell us what is happening and the support team will organize the next best step.</p>
        <ol className="progressSteps" aria-label="Case creation progress">
          <li className="active"><span>1</span><div><strong>Describe</strong><small>What needs attention?</small></div></li>
          <li><span>2</span><div><strong>Diagnose</strong><small>Review the AI findings</small></div></li>
          <li><span>3</span><div><strong>Resolve</strong><small>Approve the next action</small></div></li>
        </ol>
      </div>

      <div className="caseCreateLayout">
        <form className="caseForm" onSubmit={submit} aria-busy={isSubmitting}>
          <div className="formSection">
            <div className="sectionHeading"><span className="sectionNumber">01</span><div><h2>Start with the headline</h2><p>A short title helps everyone scan the queue.</p></div></div>
            <label htmlFor="title">Case title <span>Required</span></label>
            <input id="title" name="title" required minLength={3} maxLength={160} placeholder="e.g. Production API is returning 500 errors" autoFocus />
          </div>

          <div className="formSection">
            <div className="sectionHeading"><span className="sectionNumber">02</span><div><h2>Add the useful context</h2><p>Include symptoms, timing, and what you have already tried.</p></div></div>
            <label htmlFor="description">What is happening? <span>Required</span></label>
            <textarea id="description" name="description" required minLength={10} maxLength={5000} rows={8} placeholder="Describe the impact, when it started, and any clues that might help us investigate..." onChange={(event) => setDescriptionLength(event.target.value.length)} />
            <div className="fieldMeta"><span>Tip: mention the affected service, users, and any recent changes.</span><span>{descriptionLength}/5000</span></div>
          </div>

          <div className="formSection optionalSection">
            <div className="sectionHeading"><span className="sectionNumber">03</span><div><h2>Set the initial signal</h2><p>These details help frame the investigation.</p></div></div>
            <fieldset disabled>
              <legend>Issue type (coming soon)</legend>
              <div className="choiceGrid">
                <label className="choice"><input type="radio" name="issueType" value="incident" /><span>Incident<small>Something is broken</small></span></label>
                <label className="choice"><input type="radio" name="issueType" value="request" /><span>Request<small>Something is needed</small></span></label>
                <label className="choice"><input type="radio" name="issueType" value="question" /><span>Question<small>Something is unclear</small></span></label>
              </div>
            </fieldset>
            <fieldset>
              <legend>Priority</legend>
              <div className="impactChoices"><label><input type="radio" name="priority" value="low" defaultChecked /><span>Low</span></label><label><input type="radio" name="priority" value="medium" /><span>Medium</span></label><label><input type="radio" name="priority" value="high" /><span>High</span></label></div>
            </fieldset>
          </div>

          {error && <p className="error" role="alert">{error}</p>}
          <div className="formActions"><a className="button buttonQuiet" href="/">Cancel</a><button type="submit" disabled={isSubmitting}>{isSubmitting ? "Creating case..." : "Create case"}<span aria-hidden="true"> →</span></button></div>
        </form>

        <aside className="createAside">
          <div className="asideNote"><span className="asideIcon" aria-hidden="true">i</span><div><h2>Good cases move faster</h2><p>The more specific your first description, the more useful the diagnosis will be.</p></div></div>
          <div className="asideChecklist"><p className="eyebrow">A strong starting point</p><ul><li>What is the user seeing?</li><li>When did it begin?</li><li>Who or what is affected?</li></ul></div>
          <p className="privacyNote">You can add comments, evidence, and approvals after the case is created.</p>
        </aside>
      </div>
    </section>
  );
}
