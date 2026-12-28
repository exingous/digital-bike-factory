// The two places of the website: the factory of today, and the one that a visitor makes (create/).

import { lazy, Suspense, useState } from "react";
import todayFile from "../../data/factory.json?url";
import offersFile from "../../data/factory-with-machines-to-buy.json?url";
import type { PastOrders } from "../../rust/web/pkg/bikefactory_core.js";
import type { FactoryFile } from "./create/file.ts";
import { Page } from "./Page.tsx";
import { NotLoaded } from "./SidePanel.tsx";
import type { Factory, Method } from "./simulator.ts";
import type { Coming } from "./useHall.tsx";
import { type Game, read, Weeks } from "./weeks.ts";

// Only for those who make one.
const Create = lazy(async () => {
  try {
    const [page, file, { money_to_invest, machines_to_buy }] = await Promise.all([
      import("./create/Create.tsx"),
      read<FactoryFile>(todayFile),
      read<FactoryFile>(offersFile),
    ]);
    const { Create } = page;
    const today = { ...file, money_to_invest, machines_to_buy };
    return { default: (props: Leave) => <Create {...props} today={today} /> };
  } catch {
    return { default: () => <NotLoaded /> };
  }
});
export type Watch = (
  factory: Factory,
  past: PastOrders | undefined,
  isWanted: () => boolean,
) => Promise<void>;
type Leave = {
  hall?: Coming;
  /** Plays the first week of this factory and shows it, if it is still wanted then. */
  onWatch: Watch;
  onBack: () => void;
};

/** Whether there is one on this device: create/keep.ts. */
function isKept(): boolean {
  try {
    return localStorage.getItem("my-factory") !== null;
  } catch {
    return false; // this browser forbids it
  }
}

type Shown = { factory: Factory; methods: Method[]; weeks: Weeks; first: Game };

export function App(props: Shown & { hall?: Coming }) {
  const { hall, ...today } = props;
  const [isMaking, setMaking] = useState(false);
  const [mine, setMine] = useState<Shown>();
  if (isMaking) {
    const watch: Watch = async (factory, past, isWanted) => {
      // A network or a genetic algorithm only knows the factory that it learned in (D-056).
      const methods = today.methods.filter(({ name }) => name === "expert");
      const weeks = new Weeks(factory, methods, past);
      const first = await weeks.play({ week: 1, who: "expert" }, isWanted);
      if (first === undefined) return;
      setMine({ factory, methods, weeks, first });
      setMaking(false);
    };
    const back = () => {
      setMine(undefined);
      setMaking(false);
    };
    return (
      <Suspense fallback={<main />}>
        <Create {...{ hall }} onWatch={watch} onBack={back} />
      </Suspense>
    );
  }
  const button = mine ? "Change my factory" : isKept() ? "My factory" : "Create my factory";
  return (
    <Page
      key={mine ? "mine" : "today"}
      {...(mine ?? today)}
      {...{ hall }}
      mine={{ isShown: mine !== undefined, button, open: () => setMaking(true) }}
    />
  );
}
