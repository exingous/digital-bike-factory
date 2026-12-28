// The orders of the factory: made up, so many a day, or those that a company really had, from a file.

import { useEffect, useRef, useState } from "react";
import { exampleOrders, type PastOrders } from "../../../rust/web/pkg/bikefactory_core.js";
import type { Factory } from "../simulator.ts";
import { FileInput, Refused } from "./FileInput.tsx";
import type { FactoryFile, Mistake } from "./file.ts";
import { readOrders, saveFile } from "./keep.ts";
import { Count, Why } from "./Table.tsx";

const MOST_BIKES = 5000; // so that a slip of the keyboard doesn't stop the page

export function Orders(props: {
  file: FactoryFile;
  factory: Factory;
  past?: PastOrders | string[]; // or why they don't fit this factory
  mistakes: Mistake[];
  onChange: (file: FactoryFile) => void;
  onOrders: (text?: string) => void;
}) {
  const { file, factory, past, mistakes, onChange, onOrders } = props;
  const [isOpening, setOpening] = useState(false);
  if (past)
    return (
      <>
        <div className="orders">
          <span>My past orders</span>
          <button type="button" onClick={() => onOrders()}>
            Take away
          </button>
        </div>
        {Array.isArray(past) ? (
          <Why
            mistakes={[{ place: "orders", sentence: `they don’t fit this factory. ${past[0]}` }]}
          />
        ) : (
          <p className="about">
            {past.inWords()}. {past.leftOut() && `${past.leftOut()}.`}
          </p>
        )}
      </>
    );
  return (
    <>
      <div className="orders">
        <span>Bikes ordered a day</span>
        <Count
          name="Bikes ordered a day"
          value={file.bikes_per_day}
          least={1}
          most={MOST_BIKES}
          step={10}
          onChange={(bikes) => onChange({ ...file, bikes_per_day: bikes })}
        />
      </div>
      <Why mistakes={mistakes.filter(({ place }) => place === "bikes_per_day")} />
      <p className="about">
        Made-up orders.{" "}
        <button type="button" className="ask" onClick={() => setOpening(true)}>
          Use my past orders
        </button>
      </p>
      {isOpening && (
        <OpenOrders {...{ file, factory }} onOpen={onOrders} onClose={() => setOpening(false)} />
      )}
    </>
  );
}

function OpenOrders(props: {
  file: FactoryFile;
  factory: Factory;
  onOpen: (text: string) => void;
  onClose: () => void;
}) {
  const { file, factory, onOpen, onClose } = props;
  const dialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [refused, setRefused] = useState<string[]>();
  const [example] = useState(() => exampleOrders(file, factory.luck));
  useEffect(() => dialog.current?.showModal(), []);
  const [names, ...rows] = example.split("\n", 4).map((line) => line.split(","));
  const open = async (chosen: File) => {
    const text = await chosen.text();
    const read = readOrders(text, file);
    if (Array.isArray(read)) setRefused(read);
    else onOpen(text);
  };
  return (
    <dialog ref={dialog} className="panel start" closedby="any" onClose={onClose}>
      <h2>Your past orders, as a table</h2>
      <div className="example">
        <table>
          <thead>
            <tr>
              {names.map((name) => (
                <th key={name} scope="col">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((cells) => (
              <tr key={cells.join()}>
                {cells.map((cell, column) => (
                  <td key={names[column]}>{cell}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="buttons">
        <button type="button" className="main" onClick={() => input.current?.click()}>
          Open a file (.csv)
        </button>
        <button type="button" onClick={() => saveFile("example-orders.csv", example)}>
          Get an example
        </button>
        <FileInput {...{ input }} accept=".csv,text/csv" onOpen={open} />
      </p>
      <p className="about">Your orders stay on this device.</p>
      <Refused why={refused} />
    </dialog>
  );
}
