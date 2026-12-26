# Security

## What is protected against

| Risk | Protection |
|---|---|
| Someone in your network opens the app | `start.bat` listens on this PC only. `start-iphone.bat` adds a second, encrypted entrance that answers paired devices only. |
| Guessing the pairing code | It is random, valid for ten minutes, usable once, and stops after five wrong tries. |
| Someone listens in the network | HTTPS only. There is no unencrypted way in from the network. |
| A website you visit talks to the app | Requests are refused when the host name or the origin is not the app's own (DNS rebinding, cross-site requests). |
| Hostile text in news or token names | It is shown as text, links are limited to https, and a strict content security policy blocks foreign scripts. In a prompt it is marked as data. |
| Stolen certificate key | The authority is limited to this PC's name and to home-network addresses. |
| API keys leak | They are read from `.env` on the PC, never sent to the browser, and removed from error messages. |
| Changed forecasts | The table refuses updates and deletions, and each entry contains the fingerprint of the one before. |

The app has no code for exchange accounts, wallets, seed phrases or orders with real money, and never asks for them.

## What is not protected

- Anyone who can use your Windows account can open the app and its files. Lock the PC, and use BitLocker or device encryption if it can be stolen.
- The database and the certificate key are not encrypted by the app.
- The fingerprints show that a forecast was changed; they cannot stop someone who rewrites the whole file.
- Data sources see your IP address and which assets you ask for.
- A paired device has the same rights as the PC, except that it cannot pair or remove other devices or download the full backup.

## Devices

A device keeps a random token in a cookie that scripts cannot read. The PC stores only its hash. Access ends at once when you remove the
device, or after 90 days. Behind a proxy such as Tailscale Serve, requests count as coming from a device, not from the PC.
