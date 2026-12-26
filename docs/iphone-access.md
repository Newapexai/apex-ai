# Use APEX AI on the iPhone

This page is about the iPhone together with your PC. An app that needs no PC is described in [iphone-app.md](iphone-app.md).

The iPhone opens the app that runs on your PC. The PC must be on, and both must be in the same home network.

## Connect at home

**On the PC**

1. Start **`start-iphone.bat`**. If Windows Firewall asks, allow access for **private networks** only.
2. Open the app, then **Settings › Devices › Pair a device**. Two codes appear. The pairing code is valid for ten minutes and works once.

**On the iPhone, only the first time: trust the PC**

The PC signs its own certificate, so the iPhone has to be told once that it belongs to you.

3. Scan the first code with the camera and open it in Safari. Safari warns about the connection, because it does not
   know the PC yet. Tap **Show Details**, then **visit this website**, and **Allow** the download.
4. Open the iPhone's **Settings**. Tap **Profile Downloaded**. Before you install it, tap **More Details** and compare the
   SHA-256 fingerprint with the one on the PC. If they differ, stop.
5. Tap **Install**. Then go to **General › About › Certificate Trust Settings** and switch on the APEX AI entry.

**Pair and install**

6. Scan the second code. The pairing code is filled in. Give the iPhone a name and confirm.
7. In Safari tap **Share › Add to Home Screen**. Open APEX AI from there from now on. If it asks for a code again, create a new one on the PC:
   iOS keeps the Home Screen app apart from Safari.
8. For notifications, open **Settings › Notifications** in the Home Screen app and switch them on. iOS offers them only there (iOS 16.4 or later).

## What to know

- **The certificate can only be used for your PC's name and for home-network addresses.** Its key is in `certs` on your PC. Do not share that folder.
- The app renews the certificate by itself, before Apple's limit of 825 days. The iPhone does not have to trust it again.
- If the router gives the PC a new number, the Home Screen app no longer finds it. Give the PC a fixed address in the router
  (often called *DHCP reservation*), or open **Other addresses** next to the codes and use the one that ends in `.local`.
- Without a connection to the PC, the app shows the last values with their age and says so. Orders need the connection.
- **Settings › Devices** removes a device at once. Do this if you lose the iPhone.

## Connect from outside your home

Do not forward a port in your router: that would put the app on the public internet. A private network such as
[Tailscale](https://tailscale.com/pricing?plan=personal) does the same without opening anything. Its Personal plan is free for
non-commercial use, for up to six users. Tailscale wrote in 2023 that signing up needs no payment card; check that on the page before you sign up.

1. Install Tailscale on the PC and the iPhone and sign in to the same account on both.
2. In the Tailscale admin console, on the DNS page, switch on **MagicDNS** and **HTTPS certificates**.
3. On the PC run `tailscale serve --bg 8787` in a terminal. It prints an address such as `https://my-pc.tail1234.ts.net`.
4. Put that name, without `https://`, into `.env` as `APEX_ALLOWED_HOSTS=my-pc.tail1234.ts.net` and restart the app. `start.bat` is enough here.
5. Pair the iPhone under **Settings › Devices** as above. This address needs no own certificate, so steps 3 to 5 at the top are not needed.

Use `tailscale serve`, never `tailscale funnel`: funnel makes the app public. With HTTPS switched on, the name of your PC appears in a public
certificate list, so give the PC a neutral name first. These steps follow Tailscale's documentation; they were not tested with a real account.

## If it does not work

| Problem | What to do |
|---|---|
| Safari cannot find the server | Same Wi-Fi? Guest networks usually block this. Is the network *Private* in Windows (Settings › Network)? |
| Still nothing | In Windows Security › Firewall › Allow an app, tick **Private** for Python. |
| The address on the PC is wrong | Several network adapters (VPN, virtual machines): set `APEX_LAN_ADDRESS=192.168.x.y` in `.env`. |
| "This address is not allowed" | The PC's address changed while the app was running. Restart it. |
| No notifications | They work only in the Home Screen app, over a trusted connection, and while the app runs on the PC. |

Sources: [Apple's certificate rules](https://support.apple.com/103769) ·
[Tailscale plans](https://tailscale.com/docs/reference/faq/pricing) · [Tailscale's 2023 note on cards](https://tailscale.com/blog/pricing-v3)
