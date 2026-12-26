# Risks, fees and law

This is a list for the operator and their lawyer. It is no legal advice.

## What customers are told

Before the first use the bot shows the risks, and the customer has to accept them; the version accepted is stored. The dashboard has a page *Risks, fees and
permissions* that anybody can read. **Terms of use, privacy policy and imprint are not included**: they depend on your company and country. Have them written and
add them to `web/src/app/legal/`.

- Most new tokens lose nearly all their value. The whole amount can be lost, also with a stop-loss.
- Predictions are statistics, no advice and no promise. Their record, bad results included, is open to all customers.
- Fees: the subscription; Solana's network and priority fees; the fees of the pools inside the price; rent for token accounts. ReportIntel adds nothing to a
  trade and takes no share of a profit.
- Permissions: connecting shows the address. The authorisation allows trades with the trading wallet only, within signed limits and until a date. The own wallet
  is never touched without a confirmation in Phantom.

## To be clarified before customers trade

In each country where the product is sold:

1. **Holding keys for customers.** The trading wallets are controlled by the platform's signer. In the EU this may be custody of crypto-assets under MiCA
   (Regulation (EU) 2023/1114), and need an authorisation. The variant without custody, in which Phantom signs each trade, exists and can be offered alone:
   remove the feature `auto_trading` from all plans in Administration → Plans.
2. **Automatic trading for others** may be portfolio management or the execution of orders, and signals may be advice, each with its own licence duties.
3. **Money laundering rules**: identification of customers, sanctions lists.
4. **Consumer law**: right of withdrawal for digital services, renewal, prices with VAT (OSS in the EU), imprint.
5. **Data protection**: records of processing, contracts with Telegram, Stripe, hosting and RPC providers, deletion and storage periods.
6. **Advertising** for crypto-assets is limited or needs approval in several countries, the United Kingdom among them.
7. **Terms** of Telegram, Stripe (crypto services need approval there), Jupiter, DexScreener and GeckoTerminal for commercial use.
