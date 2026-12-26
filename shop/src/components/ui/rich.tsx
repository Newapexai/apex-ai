import { Fragment, type ReactNode } from "react";

/** Puts elements into a translated sentence: <Rich text="de la {price}" price={<Money …/>} />. */
export function Rich({ text, ...parts }: { text: string } & Record<string, ReactNode>) {
  return text.split(/(\{\w+\})/).map((piece, i) => {
    const key = /^\{(\w+)\}$/.exec(piece)?.[1];
    return <Fragment key={i}>{key && key in parts ? (parts as Record<string, ReactNode>)[key] : piece}</Fragment>;
  });
}
