"use client";

import { SolanaSignAndSendTransaction, type SolanaSignAndSendTransactionFeature, SolanaSignMessage, type SolanaSignMessageFeature } from "@solana/wallet-standard-features";
import { getWallets } from "@wallet-standard/app";
import { useEffect, useState } from "react";

type Found = ReturnType<ReturnType<typeof getWallets>["get"]>[number];
type Connect = { "standard:connect": { connect: (o?: { silent?: boolean }) => Promise<{ accounts: Found["accounts"] }> } };

/** Wallets register themselves through the Wallet Standard. Phantom comes first, others that can sign Solana messages work too. */
export function useWallets() {
  const [list, setList] = useState<readonly Found[] | null>(null);
  useEffect(() => {
    const w = getWallets();
    const read = () => setList(w.get().filter((x) => SolanaSignMessage in x.features && "standard:connect" in x.features)
      .sort((a, b) => Number(b.name === "Phantom") - Number(a.name === "Phantom")));
    read();
    const off = [w.on("register", read), w.on("unregister", read)];
    return () => off.forEach((f) => f());
  }, []);
  return list;
}

const ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
export function base58(bytes: Uint8Array) {
  let n = 0n, out = "";
  for (const b of bytes) n = n * 256n + BigInt(b);
  for (; n > 0n; n /= 58n) out = ALPHABET[Number(n % 58n)] + out;
  for (const b of bytes) { if (b) break; out = "1" + out; }
  return out;
}

export async function connect(w: Found, address?: string) {
  const { accounts } = await (w.features as unknown as Connect)["standard:connect"].connect();
  const found = address ? accounts.find((a) => a.address === address) : accounts[0];
  if (!found) throw new Error(address ? `Please switch ${w.name} to the account ${address.slice(0, 4)}…${address.slice(-4)}.` : `${w.name} did not share an account.`);
  return found;
}

export async function signText(w: Found, text: string, address: string) {
  const account = await connect(w, address), message = new TextEncoder().encode(text);
  const [r] = await (w.features as unknown as SolanaSignMessageFeature)[SolanaSignMessage].signMessage({ account, message });
  if (base58(r.signedMessage) !== base58(message)) throw new Error(`${w.name} signed a different text.`);
  return base58(r.signature);
}

export async function sendTransaction(w: Found, transaction: string, address: string) {
  const account = await connect(w, address), feature = (w.features as unknown as Partial<SolanaSignAndSendTransactionFeature>)[SolanaSignAndSendTransaction];
  if (!feature) throw new Error(`${w.name} cannot send transactions from here.`);
  const [r] = await feature.signAndSendTransaction({ account, chain: "solana:mainnet", transaction: Uint8Array.from(atob(transaction), (c) => c.charCodeAt(0)) });
  return base58(r.signature);
}
export type { Found as Wallet };
