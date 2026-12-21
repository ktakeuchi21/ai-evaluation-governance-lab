"use client";

import { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import "./walkthrough.css";

export type WalkthroughTour = {
  title: string;
  steps: readonly {
    target: string;
    title: string;
    description: string;
  }[];
};

type Step = WalkthroughTour["steps"][number];
type Rectangle = { top: number; left: number; width: number; height: number };

function findTarget(step: Step) {
  return document.querySelector<HTMLElement>(
    `[data-walkthrough="${CSS.escape(step.target)}"]`,
  );
}

function Tour({
  tour,
  steps,
  onClose,
}: {
  tour: WalkthroughTour;
  steps: Step[];
  onClose: () => void;
}) {
  const [index, setIndex] = useState(0);
  const [highlight, setHighlight] = useState<Rectangle | null>(null);
  const [position, setPosition] = useState<{
    top: number;
    left: number;
  } | null>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const cardRef = useRef<HTMLDivElement>(null);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const id = useId();
  const step = steps[index];

  useEffect(() => {
    const dialog = dialogRef.current;
    const scroll = { x: window.scrollX, y: window.scrollY };
    dialog?.showModal();
    return () => {
      dialog?.close();
      window.scrollTo({ left: scroll.x, top: scroll.y, behavior: "instant" });
    };
  }, []);

  useEffect(() => {
    const target = step && findTarget(step);
    const card = cardRef.current;
    if (!card) return;
    card.scrollTop = 0;

    // Move the section into view without making motion a prerequisite for reading.
    target?.scrollIntoView({ block: "start", behavior: "instant" });
    if (target) window.scrollBy({ top: -24, behavior: "instant" });
    titleRef.current?.focus({ preventScroll: true });

    let frame = 0;
    const measure = () => {
      const viewport = window.visualViewport;
      const width = viewport?.width ?? window.innerWidth;
      const height = viewport?.height ?? window.innerHeight;
      const offsetTop = viewport?.offsetTop ?? 0;
      const offsetLeft = viewport?.offsetLeft ?? 0;
      const gap = 16;
      card.style.maxWidth = `${Math.max(0, width - gap * 2)}px`;
      card.style.maxHeight = `${Math.max(0, height - gap * 2)}px`;
      const cardHeight = card.offsetHeight;
      const cardWidth = card.offsetWidth;
      const rect = target?.isConnected ? target.getBoundingClientRect() : null;
      const left = Math.max(
        offsetLeft + gap,
        Math.min(
          rect?.left ?? (width - cardWidth) / 2,
          offsetLeft + width - cardWidth - gap,
        ),
      );
      let top = offsetTop + height - cardHeight - gap;
      let cardLeft = left;

      if (rect && width >= 760) {
        if (rect.right + cardWidth + gap * 2 <= offsetLeft + width) {
          cardLeft = rect.right + gap;
          top = Math.max(offsetTop + gap, Math.min(rect.top, top));
        } else if (rect.left >= offsetLeft + cardWidth + gap * 2) {
          cardLeft = rect.left - cardWidth - gap;
          top = Math.max(offsetTop + gap, Math.min(rect.top, top));
        } else if (rect.bottom + cardHeight + gap * 2 <= offsetTop + height) {
          top = rect.bottom + gap;
        } else if (rect.top - cardHeight - gap >= offsetTop + gap) {
          top = rect.top - cardHeight - gap;
        }
      }

      setPosition({ top: Math.max(offsetTop + gap, top), left: cardLeft });
      if (rect && rect.width > 0 && rect.height > 0) {
        const highlightTop = Math.max(offsetTop + 8, rect.top - 6);
        const highlightLeft = Math.max(offsetLeft + 8, rect.left - 6);
        const highlightRight = Math.min(offsetLeft + width - 8, rect.right + 6);
        const highlightBottom = Math.min(
          offsetTop + height - 8,
          rect.bottom + 6,
        );
        setHighlight({
          top: highlightTop,
          left: highlightLeft,
          width: Math.max(0, highlightRight - highlightLeft),
          height: Math.max(0, highlightBottom - highlightTop),
        });
      } else {
        setHighlight(null);
      }
    };
    const scheduleMeasure = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(measure);
    };
    scheduleMeasure();
    const observer = new ResizeObserver(scheduleMeasure);
    observer.observe(card);
    if (target) observer.observe(target);
    window.addEventListener("resize", scheduleMeasure);
    window.addEventListener("scroll", scheduleMeasure, true);
    window.visualViewport?.addEventListener("resize", scheduleMeasure);
    window.visualViewport?.addEventListener("scroll", scheduleMeasure);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      window.removeEventListener("resize", scheduleMeasure);
      window.removeEventListener("scroll", scheduleMeasure, true);
      window.visualViewport?.removeEventListener("resize", scheduleMeasure);
      window.visualViewport?.removeEventListener("scroll", scheduleMeasure);
    };
  }, [step]);

  return createPortal(
    <dialog
      ref={dialogRef}
      className="walkthrough-dialog"
      aria-labelledby={`${id}-title`}
      aria-describedby={`${id}-description`}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onKeyDown={(event) => {
        if (event.key !== "Tab") return;
        const buttons = event.currentTarget.querySelectorAll<HTMLButtonElement>(
          "button:not(:disabled)",
        );
        const first = buttons[0];
        const last = buttons[buttons.length - 1];
        const active = document.activeElement;
        if (
          event.shiftKey &&
          (active === first || active === titleRef.current)
        ) {
          event.preventDefault();
          last?.focus();
        } else if (!event.shiftKey && active === last) {
          event.preventDefault();
          first?.focus();
        }
      }}
    >
      {highlight && highlight.height > 0 && highlight.width > 0 ? (
        <div
          className="walkthrough-spotlight"
          style={highlight}
          aria-hidden="true"
        />
      ) : (
        <div className="walkthrough-shade" aria-hidden="true" />
      )}
      <div
        ref={cardRef}
        className="walkthrough-card"
        style={position ?? undefined}
      >
        <div className="walkthrough-topline">
          <span>{tour.title} walkthrough</span>
          <button
            type="button"
            className="walkthrough-close"
            aria-label="Close walkthrough"
            onClick={onClose}
          >
            <svg
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.6"
              aria-hidden="true"
            >
              <path d="m6 6 12 12M6 18 18 6" />
            </svg>
          </button>
        </div>
        <div key={index} className="walkthrough-copy">
          <h2 id={`${id}-title`} ref={titleRef} tabIndex={-1}>
            {step?.title ?? "Nothing to walk through yet"}
          </h2>
          <p id={`${id}-description`}>
            {step?.description ??
              "Close this guide and try again once the page has loaded."}
          </p>
        </div>
        <div className="walkthrough-footer">
          <span
            className="walkthrough-count"
            aria-label={
              step ? `Step ${index + 1} of ${steps.length}` : undefined
            }
          >
            {step ? `${index + 1} / ${steps.length}` : ""}
          </span>
          <div className="walkthrough-controls">
            {index > 0 && (
              <button
                type="button"
                className="lab-button"
                onClick={() => setIndex(index - 1)}
              >
                Back
              </button>
            )}
            <button
              type="button"
              className="lab-button primary"
              onClick={() =>
                index + 1 < steps.length ? setIndex(index + 1) : onClose()
              }
            >
              {index + 1 < steps.length ? "Next" : "Done"}
            </button>
          </div>
        </div>
      </div>
    </dialog>,
    document.body,
  );
}

export function WalkthroughButton({ tour }: { tour: WalkthroughTour }) {
  const [steps, setSteps] = useState<Step[] | null>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  function close() {
    setSteps(null);
    requestAnimationFrame(() =>
      buttonRef.current?.focus({ preventScroll: true }),
    );
  }

  return (
    <>
      <button
        ref={buttonRef}
        type="button"
        className="lab-button walkthrough-trigger"
        aria-haspopup="dialog"
        onClick={() =>
          setSteps(
            tour.steps.filter((step) => {
              const target = findTarget(step);
              return target && target.getClientRects().length > 0;
            }),
          )
        }
      >
        <svg
          width="18"
          height="18"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="9" />
          <path d="m10 8 6 4-6 4V8Z" />
        </svg>
        Walkthrough
      </button>
      {steps && <Tour tour={tour} steps={steps} onClose={close} />}
    </>
  );
}
