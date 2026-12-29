// The places of the website: the small factory, the mega factory, and the one that a visitor makes (create/).

import { lazy, Suspense, useRef, useState } from "react";
import todayFile from "../../data/factory.json?url";
import offersFile from "../../data/factory-with-machines-to-buy.json?url";
import type { PastOrders } from "../../rust/web/pkg/bikefactory_core.js";
import type { FactoryFile } from "./create/file.ts";
import { open, readFactory, type Shown, type Size } from "./factories.ts";
import { Page } from "./Page.tsx";
import { NotLoaded } from "./SidePanel.tsx";
import type { Factory, Method } from "./simulator.ts";
import type { Coming } from "./useHall.tsx";
import { read, Weeks } from "./weeks.ts";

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
  file: FactoryFile, // the whole of it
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

/** `all`: who can run the small factory. */
export function App(props: { first: Shown; all: Method[]; hall?: Coming }) {
  const { all, hall } = props;
  const { today, site } = useSite(props.first, all);
  const [isMaking, setMaking] = useState(false);
  const [mine, setMine] = useState<Omit<Shown, "size">>();
  if (isMaking) {
    const watch: Watch = async (factory, past, isWanted, file) => {
      // A network or a genetic algorithm only knows the factory that it learned in (D-056).
      const methods = all.filter(({ name }) => name === "expert");
      const weeks = new Weeks(factory, methods, past);
      const first = await weeks.play({ week: 1, who: "expert" }, isWanted);
      if (first === undefined) return;
      setMine({ factory, methods, weeks, first, file: async () => file });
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
      key={mine ? "mine" : today.size}
      {...(mine ?? today)}
      {...{ hall, site }}
      mine={{ isShown: mine !== undefined, button, open: () => setMaking(true) }}
    />
  );
}

/** One of the two factories. After a choice the old one stays until the other one is played. */
function useSite(first: Shown, all: Method[]) {
  const [today, setToday] = useState(first);
  const [comes, setComes] = useState<Size>();
  const [problem, setProblem] = useState<string>();
  const newest = useRef<Size>(undefined);
  async function goTo(size: Size, week: number) {
    newest.current = size === today.size ? undefined : size;
    setComes(newest.current);
    setProblem(undefined);
    if (newest.current === undefined) return; // back before the other one was there
    const isWanted = () => newest.current === size;
    try {
      const next = await open(size, await readFactory(size), all, { week }, isWanted);
      if (next === undefined || !isWanted()) return;
      setToday(next);
    } catch (error) {
      console.error(error);
      if (!isWanted()) return;
      setProblem("The other factory could not be loaded. Please try it again.");
    }
    newest.current = undefined;
    setComes(undefined);
  }
  return {
    today,
    site: { size: comes ?? today.size, isComing: comes !== undefined, problem, goTo },
  };
}
