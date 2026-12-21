"use client";
import { WalkthroughButton } from "@/components/walkthrough";
import { walkthroughs } from "@/lib/walkthroughs";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Badge, Icon, Loading, Notice, PageHeading } from "@/components/lab-ui";
import {
  dateLabel,
  evaluationRequest,
  titleCase,
  type Review,
  type RunCard,
} from "@/lib/evaluations";

export function EvaluationGovernance() {
  const [reviews, setReviews] = useState<Review[]>([]);
  const [runs, setRuns] = useState<RunCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    evaluationRequest<{ runs: RunCard[] }>("/runs", {
      signal: controller.signal,
    })
      .then(async (list) => {
        const items = await Promise.all(
          list.runs
            .filter((r) => r.review_count > 0)
            .map((r) =>
              evaluationRequest<{ reviews: Review[] }>(
                `/runs/${r.run_id}/reviews`,
                { signal: controller.signal },
              ),
            ),
        );
        if (controller.signal.aborted) return;
        setRuns(list.runs);
        setReviews(
          items
            .flatMap((r) => r.reviews)
            .sort((a, b) => b.updated_at.localeCompare(a.updated_at)),
        );
        setLoading(false);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) {
          setError(cause.message);
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [refresh]);
  return (
    <>
      <PageHeading
        title="Governance & review"
        action={
          <>
            <WalkthroughButton tour={walkthroughs.governance} />
            <Link
              href="/evaluations"
              className="lab-button"
              data-walkthrough="governance-start"
            >
              Review an output
              <Icon name="arrow" size={15} />
            </Link>
          </>
        }
      />
      <section className="surface">
        <div className="section-heading" data-walkthrough="governance-summary">
          <div>
            <h2>Saved assessments</h2>
            <p>
              {reviews.length}{" "}
              {reviews.length === 1 ? "assessment" : "assessments"} across{" "}
              {runs.length} {runs.length === 1 ? "run" : "runs"}
            </p>
          </div>
          <button
            className="lab-button small"
            onClick={() => {
              setLoading(true);
              setError("");
              setRefresh((n) => n + 1);
            }}
          >
            Refresh
          </button>
        </div>
        {error ? (
          <Notice error>{error}</Notice>
        ) : loading ? (
          <Loading label="Loading saved assessments…" />
        ) : !reviews.length ? (
          <div className="empty-state">
            <h3>No assessments yet</h3>
            <p>Choose a case in the workbench to review its output.</p>
            <Link href="/evaluations" className="lab-button primary">
              Start reviewing
              <Icon name="arrow" size={15} />
            </Link>
          </div>
        ) : (
          <div
            className="review-table-wrap"
            data-walkthrough="governance-assessments"
          >
            <table className="review-table">
              <caption className="sr-only">
                Latest saved assessment for each run and case
              </caption>
              <thead>
                <tr>
                  <th>Case / prompt</th>
                  <th>Usefulness</th>
                  <th>Claim support</th>
                  <th>Concise</th>
                  <th>Review time</th>
                  <th>Notes</th>
                </tr>
              </thead>
              <tbody>
                {reviews.map((review) => (
                  <tr key={`${review.run_id}-${review.case_id}`}>
                    <td>
                      <Link
                        className="text-link"
                        href={`/evaluations?run=${encodeURIComponent(review.run_id)}&case=${review.case_id}`}
                      >
                        {review.case_id}
                      </Link>
                      <p>
                        {titleCase(
                          runs.find((r) => r.run_id === review.run_id)
                            ?.variant || "unknown",
                        )}
                      </p>
                      <p className="cost-note">
                        {dateLabel(review.updated_at)} · revision{" "}
                        {review.revision}
                      </p>
                    </td>
                    <td>{titleCase(review.usefulness)}</td>
                    <td>
                      <Badge
                        tone={
                          review.claim_support === "supported"
                            ? "good"
                            : "attention"
                        }
                      >
                        {titleCase(review.claim_support)}
                      </Badge>
                    </td>
                    <td>{review.concise ? "Yes" : "No"}</td>
                    <td>
                      {review.review_seconds == null
                        ? "Not recorded"
                        : `${review.review_seconds.toFixed(1)}s`}
                      <p className="cost-note">
                        {review.review_seconds == null ? "" : "Review timer"}
                      </p>
                    </td>
                    <td>{review.note || "No note"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
