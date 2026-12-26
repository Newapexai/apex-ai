"use client";

import { AdminForm } from "./form";
import { setRole } from "@/lib/actions/admin/shop";

export function RoleForm({ userId, role, name }: { userId: string; role: string; name: string }) {
  return (
    <AdminForm key={role} action={setRole.bind(null, userId)} compact submit="Set" className="flex items-center gap-2">
      <select name="role" defaultValue={role} aria-label={`Access for ${name}`} className="field w-32"><option value="customer">Customer</option><option value="staff">Staff</option><option value="admin">Admin</option></select>
    </AdminForm>
  );
}
