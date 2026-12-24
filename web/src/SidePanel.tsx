import { type ReactNode, useEffect, useEffectEvent, useRef, useState } from "react";

/** In pixels. The 3D factory moves out of its way. */
export const PANEL_WIDTH = 372;

export const NotLoaded = () => (
  <p role="alert">This could not be loaded. Please try to reload the page.</p>
);

/** A place for more about something, next to the factory, which goes on. On a phone it is below it.
 * The page shows one at a time. */
export function SidePanel(props: { title: string; onClose: () => void; children: ReactNode }) {
  const { title, onClose, children } = props;
  const panel = useRef<HTMLElement>(null);
  const [opener] = useState(() => document.activeElement); // to go back there afterwards

  // biome-ignore lint/correctness/useExhaustiveDependencies: with a new title it is about something else
  useEffect(() => {
    const { current } = panel;
    current?.scrollIntoView({ block: "nearest" });
    current?.focus({ preventScroll: true });
    if (current) current.scrollTop = 0;
  }, [title]);
  useEffect(() => {
    return () => {
      const isLost = document.activeElement === document.body || document.activeElement === null;
      if (isLost && opener instanceof HTMLElement) opener.focus({ preventScroll: true });
    };
  }, [opener]);

  const press = useEffectEvent((event: KeyboardEvent) => {
    if (event.key === "Escape" && document.querySelector("dialog[open]") === null) onClose();
  });
  useEffect(() => {
    document.addEventListener("keydown", press);
    return () => document.removeEventListener("keydown", press);
  }, []);

  return (
    <aside
      ref={panel}
      className="side panel"
      style={{ "--width": `${PANEL_WIDTH}px` } as React.CSSProperties}
      aria-label={title}
      tabIndex={-1}
    >
      <div className="title">
        <h2>{title}</h2>
        <button type="button" className="icon" aria-label="Close" onClick={onClose}>
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path d="M4 4l8 8M12 4l-8 8" />
          </svg>
        </button>
      </div>
      {children}
    </aside>
  );
}
