// The orders beside the factory (E18-S07).

import type { Change } from "../break/changes.ts";
import { useFile } from "../break/useFile.ts";
import type { FactoryFile } from "../create/file.ts";
import type { Factory } from "../simulator.ts";
import type { Game } from "../weeks.ts";
import { AnswerCard } from "./AnswerCard.tsx";
import { NewOrderForm } from "./NewOrder.tsx";
import "./live.css";

export function OrdersPanel(props: {
  factory: Factory;
  game: Game;
  now: number;
  changes: Change[];
  isPlaying: boolean;
  read: () => Promise<FactoryFile>;
  onAdd: (orders: Change[], file: FactoryFile) => void;
  onAsk: (thing: string) => void;
}) {
  const { factory, game, now, changes, isPlaying, read, onAdd, onAsk } = props;
  const file = useFile(read);
  return (
    <>
      {isPlaying ? (
        <p role="status">Working it out…</p>
      ) : (
        <AnswerCard {...{ factory, game, onAsk }} />
      )}
      {file && (
        <NewOrderForm
          {...{ factory, now, file, changes, isPlaying }}
          week={game.week}
          onAdd={(orders) => onAdd(orders, file)}
        />
      )}
    </>
  );
}
