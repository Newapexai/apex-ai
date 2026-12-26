# Security

## What is protected how

| Threat | Protection |
|---|---|
| Somebody steals the database | No signing keys in it. Activation keys as HMAC with a separate secret, session and login tokens as hashes, TOTP secrets encrypted |
| Somebody takes over the API, the bot or the worker | They cannot read keys. The signer accepts only swaps through Jupiter within the limits the customer signed, and withdrawals only to the customer's own address |
| A changed authorisation | The signer checks the customer's signature again before every trade; each one works once |
| A swap with hidden instructions | Every instruction is on a short list, accounts of the wallet cannot be hidden, and the result is simulated and compared with the agreed minimum |
| A wrong RPC node | The signer uses its own endpoint. Set another provider in `.env.signer` |
| Double execution | Idempotency keys, a lock per customer, the signed transaction is stored before it is sent |
| A customer sees another customer's data | Each query contains the customer id; foreign ids answer 404. Tested |
| Stolen or guessed logins | Links work once for five minutes, cookies are HttpOnly, SameSite and `__Host-`, limits per address and account, sessions can be ended |
| Administrator's Telegram stolen | A TOTP code is needed as well; admin sessions end after hours; every action is in the audit log |
| Forged payments | Stripe's signature is checked and the payment is fetched from Stripe again before a key is activated |
| Script injection | A policy with a nonce per page, no foreign scripts, token names are only text, token images are not loaded |
| Secrets in logs | A filter removes keys, tokens and signatures |

Customers never enter a recovery phrase, and nothing asks for one. A connection with Phantom is a signed text, not a transaction.

## Emergency

- Customer: `/stop` or the red button. Nothing is bought or sold automatically any more, **also no stop-loss**; the customer is told so and offered to sell
  everything. "End authorisation" makes every signature for trades impossible.
- Operator: Administration → Stop trading. It stops purchases **and the signer, so also every stop-loss**. Withdrawals always work.
- Signer stolen or suspicious: `docker compose stop signer`, then follow "Secrets" below.

## Secrets

| Secret | If it is lost | If it is stolen |
|---|---|---|
| `RI_SIGNER_MASTER_KEY` | **All trading wallets are lost for ever.** Keep an offline copy | With the signer's database: all trading wallets. Tell customers to withdraw at once |
| `RI_SIGNER_SECRET` | Make a new one in both files | Trades within the customers' limits. Replace in both files |
| `RI_KEY_PEPPER` | Unused activation keys stop working | Guessing remains hopeless (keys are random). Replace when possible |
| `RI_DATA_KEY` | Administrators set up their second factor again | Second factors readable, with the database |

## Review before this version

Done by the developer, not by an independent firm. Looked at: signer, authorisations, all API routes, sessions, webhooks, bot input, headers, containers.
Found and corrected, among others:

- A token whose essential checks failed to load was rated "lower risk". It is now high risk and never bought automatically.
- A suspended customer could not sign in and so not withdraw. Suspension now only ends the use of the service.
- The warning about an ending authorisation did not reach customers who only used a stop-loss.
- A signer started with an empty disk replaced the good backup of the trading wallets with an empty one. It now refuses to start and to overwrite.
- A wrong master key was noticed only at the first signature. The signer now refuses to start.

`pip-audit` and `npm audit` report no known vulnerability; the workflow in `.github/workflows/reportintel.yml` repeats both weekly.

## Remaining risks

- The operator's server holds the encrypted keys and the master key. Whoever controls the whole server controls the trading wallets. This is custody; keep
  amounts small, the server minimal, and move the signer to its own machine or a hardware module when amounts grow.
- Whoever takes over the platform (not the signer) could buy worthless tokens within the customers' daily limits. The signed limits bound the damage.
- Prices can move between simulation and execution; the slippage limit bounds it. Transactions can be front-run.
- Token programs can change behaviour after a purchase.
- **An independent audit of the signer is recommended before the platform holds larger amounts.**
