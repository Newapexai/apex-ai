import type { Metadata } from "next";
import Link from "next/link";
import { Mark } from "@/components/shell";

export const metadata: Metadata = { title: "Risks, fees and permissions" };
const S = ({ title, children }: { title: string; children: React.ReactNode }) => <section className="space-y-2"><h2 className="text-lg">{title}</h2>{children}</section>;

export default function Legal() {
  return (
    <main className="mx-auto max-w-[46rem] space-y-8 p-6 py-12 text-[15px] [&_li]:text-dim [&_p]:text-dim [&_ul]:list-disc [&_ul]:space-y-1.5 [&_ul]:pl-5">
      <Link href="/"><Mark /></Link>
      <h1 className="text-2xl">Risks, fees and permissions</h1>
      <S title="What you can lose"><p>Everything in your trading wallet. New Solana tokens often lose nearly their whole value within hours. Creators can withdraw liquidity, and holders with large shares can sell at any time. Security checks reduce some of these risks and remove none of them.</p></S>
      <S title="What scores and probabilities mean"><p>They are estimates from market and blockchain data for the next 60 minutes. Every prediction is stored when it is made and cannot be changed afterwards, so you can see on the prediction page how often they were right. They are no promise and no financial advice.</p></S>
      <S title="What it costs"><ul>
        <li>Your subscription. It is a one-time payment for a period and does not renew by itself.</li>
        <li>Solana network fees, including the priority fee up to the limit you set.</li>
        <li>Fees of the pools through which Jupiter routes a trade, and price impact. Both are contained in the quoted amount.</li>
        <li>A small deposit in SOL for each token account. It returns when the account is closed.</li></ul>
        <p>ReportIntel adds no fee to trades and takes no share of profits.</p></S>
      <S title="What ReportIntel can do with your wallets"><ul>
        <li><strong className="text-text">Your own wallet (Phantom):</strong> read its public balance. Every transaction from it needs your confirmation in the wallet.</li>
        <li><strong className="text-text">Your trading wallet:</strong> a separate wallet whose key is held by our signing service. The key is encrypted and cannot be exported. The service signs only swaps through Jupiter within the authorisation you signed: maximum per purchase, maximum in 24 hours, slippage and an end date.</li>
        <li>Withdrawals from the trading wallet go only to the wallet with which you created it. That address cannot be changed.</li>
        <li>You can end the authorisation at any time. Withdrawals keep working afterwards, and also after your subscription has ended.</li></ul>
        <p>Holding the key means that you trust the operator of this service with the money in the trading wallet. Keep only what you want to trade there.</p></S>
      <S title="When something fails"><p>If the network, a data provider or our service is down, a stop-loss may trigger late or not at all. The emergency stop ends all automatic trading, including automatic exits.</p></S>
    </main>
  );
}
