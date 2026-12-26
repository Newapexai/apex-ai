import { notFound } from "next/navigation";

/** Unknown addresses inside a language get the shop's own 404 page in that language. */
export default function Unknown() {
  notFound();
}
