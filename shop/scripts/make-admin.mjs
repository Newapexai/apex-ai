// Gives an existing account admin rights: npm run make-admin -- name@example.com
// The person first creates an account in the shop and confirms the e-mail.
import { createClient } from "@supabase/supabase-js";

const email = process.argv[2]?.trim().toLowerCase();
const { NEXT_PUBLIC_SUPABASE_URL: url, SUPABASE_SECRET_KEY: key } = process.env;
if (!email) stop("Usage: npm run make-admin -- name@example.com");
if (!url || !key) stop("NEXT_PUBLIC_SUPABASE_URL and SUPABASE_SECRET_KEY must be set in .env.local");

const db = createClient(url, key, { auth: { persistSession: false } });
const { data: profile, error } = await db.from("profiles").select("id, role").eq("email", email).maybeSingle();
if (error) stop(error.message);
if (!profile) stop(`No account for ${email}. Create it in the shop first, then run this again.`);
const { data: account } = await db.auth.admin.getUserById(profile.id);
if (!account.user?.email_confirmed_at) stop(`${email} has not confirmed the address yet. Open the link in the e-mail first.`);
const { error: failed } = await db.from("profiles").update({ role: "admin" }).eq("id", profile.id);
if (failed) stop(failed.message);
console.log(`${email} is now an admin. Open ${process.env.NEXT_PUBLIC_SITE_URL ?? ""}/admin`);

function stop(message) {
  console.error(message);
  process.exit(1);
}
