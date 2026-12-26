# Current state

As of 26 December 2026.

## Checked against the real services

`python -m reportintel check` and a run of the whole product with live data. Nothing was signed with real money.

| | Result |
|---|---|
| Solana mainnet | Balances, mint accounts, real transactions, simulation: work. The free public endpoint refuses the list of holders (`getTokenLargestAccounts`); the rating then uses Jupiter's figure. **Use an endpoint of your own** |
| Jupiter | New and trending tokens, prices, quotes, swap transactions: work, also without a key |
| Purchases | Built for 17 trending tokens (old and new token standard; Raydium, Orca, Meteora, Pump.fun and others), accepted by the signer's rules, simulated on mainnet: 17 of 18. The 18th met a bug in the signer's own RPC client, which is fixed and has a test |
| Sale | The same for one real holding, whole balance: works |
| DexScreener, GeckoTerminal | Work. GeckoTerminal sometimes refuses requests from shared cloud addresses; the scan goes on without it |
| Scanner, rating, predictions | 190 tokens per scan; 31 predictions settled with real prices |
| Telegram | A real person started `@ReportIntelbot`, accepted the risks and activated a key. Trading from the chat needs the dashboard, so it was not tried |
| Two RPC endpoints | `publicnode.com` refuses two requests; they go to the second endpoint |
| Empty trading wallet | The purchase is refused with the reason |

What the live run changed: Solana's transaction version 1 can be read; Jupiter's window is respected and a rate limit no longer pauses a provider; age counts
in the rating; no token is rated below 10.

## Checked with imitated services only

- **A real trade with real money**: signing, sending, confirmation, booking, exits, withdrawal. Needs a funded wallet. Do it first with 0.05 SOL
  ([docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), "First start", step 3).
- **Phantom**: the browser test uses an imitated Phantom that signs for real. The extension and the phone app were not tried.
- **Stripe**: needs your account. Try it in test mode.
- **Birdeye** and text by Ollama: optional.

## Tests

- `pytest`: 79 tests.
- Browser test: 17 steps, from the first message to a withdrawal.
- `LOCAL=1 deploy/test.sh`: the installation for one's own computer (`http://localhost`). Not yet tried on a real Windows PC.
- `deploy/test.sh`: the same against the built images behind https, then a restore of all data on an empty server.
- `pip-audit`, `npm audit`: no known vulnerabilities. Repeated weekly by the workflow.

## Open

1. The checks above that need your accounts or money.
2. Terms, privacy policy, imprint, and legal review ([docs/LEGAL.md](docs/LEGAL.md)).
3. An independent audit of the signer before it holds larger amounts.
4. The prediction model is a published formula until 600 predictions are settled. **No profitable strategy has been shown.** Watch *Prediction History* for some
   weeks before you advertise it or trade on it.
5. Jupiter's free limit bounds the number of customers who trade automatically ([docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), "Capacity").
