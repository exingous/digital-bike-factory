import type { RefObject } from "react";

/** Asks for a file of this computer. A button clicks on it: by itself nobody sees it. */
export function FileInput(props: {
  input: RefObject<HTMLInputElement | null>;
  accept: string;
  onOpen: (file: File) => void;
}) {
  const { input, accept, onOpen } = props;
  return (
    <input
      ref={input}
      type="file"
      accept={accept}
      hidden
      onChange={({ target }) => {
        const [chosen] = target.files ?? [];
        target.value = ""; // so that the same file can be chosen again
        if (chosen) onOpen(chosen);
      }}
    />
  );
}

/** Why the last file was not opened. */
export function Refused({ why }: { why?: string[] }) {
  if (why === undefined) return null;
  return (
    <div role="alert">
      <strong>This file was not opened. Your factory is as it was.</strong>
      <ul>
        {why.slice(0, 5).map((sentence) => (
          <li key={sentence}>{sentence}</li>
        ))}
      </ul>
      {why.length > 5 && <p>And {(why.length - 5).toLocaleString("en-US")} more.</p>}
    </div>
  );
}
