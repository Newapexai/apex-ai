import { en } from "@/lib/admin";
import type { Enums } from "@/lib/supabase/database.types";
import { Tag, type Tone } from "./layout";

const orderTone: Record<Enums<"order_status">, Tone> = {
  pending: "wait", confirmed: "neutral", processing: "neutral", ready_for_pickup: "neutral", shipped: "neutral", delivered: "good", cancelled: "bad", returned: "bad",
};
const payTone: Record<Enums<"payment_status">, Tone> = { unpaid: "neutral", pending: "wait", paid: "good", failed: "bad", refunded: "bad" };

export const OrderTag = ({ status }: { status: Enums<"order_status"> }) => <Tag tone={orderTone[status]}>{en.order.statuses[status]}</Tag>;
export const PayTag = ({ status }: { status: Enums<"payment_status"> }) => <Tag tone={payTone[status]}>{en.order.paymentStatuses[status]}</Tag>;
export const DemoTag = () => <Tag>Demo</Tag>;
