// A short tour of four things to try. It waits until somebody asks for it, stands beside the real
// buttons and never comes back once it was closed.

import { useEffect, useEffectEvent, useId, useState } from "react";
import { createPortal } from "react-dom";
import "./tour.css";

/** `at`: the button that the sentence stands beside, by its `data-tour`. Another one, if that is not on
 * the page now. */
type Choice = { at: string; words: string };
const STEPS: Choice[][] = [
  [{ at: "who", words: "Let the expert rule run it, and compare what both earn." }],
  [{ at: "break", words: "Break a machine: click one in the hall, then choose how badly." }],
  [
    { at: "learned", words: "See how it learned, starting from pure luck." },
    { at: "who", words: "Give the factory back to the neural network to see how it learned." },
  ],
  [{ at: "mine", words: "Put in your own machines, people and orders." }],
];

const SEEN = "tour-closed";
function wasClosed(): boolean {
  try {
    return localStorage.getItem(SEEN) !== null;
  } catch {
    return false; // this browser forbids it: then it is offered at each visit
  }
}
function remember(): void {
  try {
    localStorage.setItem(SEEN, "yes");
  } catch {
    // see wasClosed
  }
}

const find = (name: string) => document.querySelector<HTMLElement>(`[data-tour="${name}"]`);

/** The offer, and then one step after the other. */
export function Tour() {
  const [isClosed, setClosed] = useState(wasClosed);
  const [step, setStep] = useState<number>();
  const start = () => {
    remember();
    setStep(0);
  };
  const end = () => {
    remember();
    setClosed(true);
    setStep(undefined);
  };
  if (step !== undefined) {
    const isLast = step === STEPS.length - 1;
    return (
      <Card
        key={step}
        choices={STEPS[step]}
        number={step + 1}
        onNext={isLast ? undefined : () => setStep(step + 1)}
        onEnd={end}
      />
    );
  }
  if (isClosed) return null;
  const refuse = () => {
    end();
    find("mine")?.focus({ preventScroll: true }); // the keyboard stays where the offer was
  };
  return (
    <span className="offer">
      <button type="button" className="ask" onClick={start}>
        New here? Four things to try
      </button>
      <button type="button" className="icon" aria-label="No tour, thanks" onClick={refuse}>
        <svg viewBox="0 0 16 16" aria-hidden="true">
          <path d="M4 4l8 8M12 4l-8 8" />
        </svg>
      </button>
    </span>
  );
}

const GAP = 12; // pixels between the card and its button, and to the border of the screen

/** One sentence beside one button. Without `onNext` it is the last one. */
function Card(props: {
  choices: Choice[];
  number: number;
  onNext?: () => void;
  onEnd: () => void;
}) {
  const { choices, number, onNext, onEnd } = props;
  const [words, setWords] = useState(choices[0].words);
  const titleId = useId();
  const wordsId = useId();
  // Above everything, also above a footer that would cut it off: a popover.
  const [card] = useState(() => {
    const element = document.createElement("div");
    element.popover = "manual";
    element.className = "tour panel";
    element.setAttribute("role", "dialog");
    element.setAttribute("aria-labelledby", titleId);
    element.setAttribute("aria-describedby", wordsId);
    return element;
  });

  /** Ends the tour, and the keyboard is on the button of this step. */
  const leave = () => {
    const at = choices.map((choice) => find(choice.at)).find(Boolean);
    onEnd();
    at?.focus({ preventScroll: true });
  };
  const press = useEffectEvent((event: KeyboardEvent) => {
    if (event.key !== "Escape" || document.querySelector("dialog[open]") !== null) return;
    if (card.style.visibility === "hidden") return; // the card is not there, so it is for the panel
    event.stopPropagation(); // a panel at the side stays open
    leave();
  });

  useEffect(() => {
    let target: HTMLElement | undefined;
    let isNew = true;
    let frame = requestAnimationFrame(function follow() {
      frame = requestAnimationFrame(follow);
      const found = choices.find((choice) => find(choice.at));
      const next = found && find(found.at);
      if (!found || !next) return;
      if (next !== target || !card.isConnected) {
        target?.removeAttribute("data-pointed");
        target = next;
        target.setAttribute("data-pointed", "");
        setWords(found.words);
        // Just after its button in the page too, so the Tab key and a screen reader find it there.
        (target.closest("h1, p") ?? target).after(card);
        card.showPopover();
        target.scrollIntoView({ block: "nearest" });
        if (isNew) card.querySelector<HTMLElement>("[data-next]")?.focus({ preventScroll: true });
        isNew = false;
      }
      const at = target.getBoundingClientRect();
      const { offsetWidth: width, offsetHeight: height } = card;
      const isBelow = at.bottom + GAP + height <= window.innerHeight - GAP;
      const top = isBelow ? at.bottom + GAP : at.top - GAP - height;
      let left = Math.max(GAP, Math.min(at.left, window.innerWidth - width - GAP));
      // Never on a panel: beside it, and where there is no room for that, the card waits.
      const panel = document.querySelector(".side")?.getBoundingClientRect();
      if (panel && panel.left >= width + 2 * GAP) left = Math.min(left, panel.left - GAP - width);
      const isOnPanel =
        panel !== undefined &&
        left < panel.right &&
        left + width > panel.left &&
        top < panel.bottom &&
        top + height > panel.top;
      card.style.visibility = isOnPanel ? "hidden" : "";
      card.style.top = `${Math.round(top)}px`;
      card.style.left = `${Math.round(left)}px`;
    });
    window.addEventListener("keydown", press, true);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("keydown", press, true);
      target?.removeAttribute("data-pointed");
      card.remove();
    };
  }, [card, choices]);

  return createPortal(
    <>
      <span id={titleId} className="number">
        {number} of {STEPS.length}
      </span>
      <span id={wordsId} className="words">
        {words}
      </span>
      <span className="buttons">
        <button type="button" data-next className="next" onClick={onNext ?? leave}>
          {onNext ? "Next" : "Done"}
        </button>
        {onNext && (
          <button type="button" onClick={leave}>
            End the tour
          </button>
        )}
      </span>
    </>,
    card,
  );
}
