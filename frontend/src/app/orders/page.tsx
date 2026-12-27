"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiFetch, getToken, OrderResponse } from "@/lib/api";
import { OrderProgressBar } from "@/components/Badges";

export default function OrdersPage() {
  const [hasToken, setHasToken] = useState<boolean | null>(null);
  const [orders, setOrders] = useState<OrderResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState("");

  async function load() {
    setError("");
    try {
      const list = await apiFetch<OrderResponse[]>("/api/orders");
      setOrders(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load orders");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const ok = Boolean(getToken());
    setHasToken(ok);
    if (!ok) {
      setLoading(false);
      return;
    }
    load();
  }, []);

  async function advance(orderId: string) {
    setBusyId(orderId);
    setError("");
    try {
      const updated = await apiFetch<OrderResponse>(`/api/orders/${orderId}/simulate-next`, { method: "POST" });
      setOrders((prev) => prev.map((o) => (o.id === orderId ? updated : o)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not advance status");
    } finally {
      setBusyId(null);
    }
  }

  async function cancel(orderId: string) {
    setBusyId(orderId);
    setError("");
    try {
      const updated = await apiFetch<OrderResponse>(`/api/orders/${orderId}/cancel`, { method: "POST" });
      setOrders((prev) => prev.map((o) => (o.id === orderId ? updated : o)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not cancel order");
    } finally {
      setBusyId(null);
    }
  }

  if (hasToken === false) {
    return (
      <main className="container" style={{ maxWidth: 520 }}>
        <section className="card">
          <h1 style={{ marginTop: 0 }}>Your Orders</h1>
          <p style={{ color: "var(--muted)" }}>Log in to track orders or view past receipts.</p>
          <Link href="/login/" className="btn btn-primary">Log in</Link>
        </section>
      </main>
    );
  }

  return (
    <main className="container" style={{ maxWidth: 860 }}>
      <h1 style={{ marginTop: 0 }}>Order History & Tracking</h1>
      {error && <div className="alert-error">{error}</div>}
      {loading ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }} aria-label="Loading orders">
          <div className="skeleton" style={{ height: 140 }} />
          <div className="skeleton" style={{ height: 140 }} />
        </div>
      ) : orders.length === 0 ? (
        <section className="card">
          <p style={{ margin: "0 0 12px", color: "var(--muted)" }}>No orders yet.</p>
          <Link href="/genie/" className="btn btn-primary">Order with Genie</Link>
        </section>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          {orders.map((o) => (
            <section key={o.id} className="card">
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
                <div>
                  <h2 style={{ margin: 0, fontSize: 20 }}>{o.restaurant_name}</h2>
                  <div style={{ fontSize: 13, color: "var(--muted)" }}>
                    {new Date(o.created_at).toLocaleString()} · {o.delivery_address}
                  </div>
                </div>
                <div className="tabular" style={{ fontWeight: 700, fontSize: 18 }}>
                  ₹{o.total_amount.toFixed(2)}
                </div>
              </div>

              <OrderProgressBar status={o.status} />

              <div style={{ fontSize: 14, color: "var(--ink-soft)", marginBottom: 12 }}>
                {o.items.map((it) => (
                  <div key={it.dish_id}>
                    {it.quantity}× {it.dish_name} <span style={{ color: "var(--muted)" }}>({it.dish_id})</span> — <span className="tabular">₹{it.line_total.toFixed(2)}</span>
                  </div>
                ))}
              </div>

              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                {o.status !== "DELIVERED" && o.status !== "CANCELLED" && (
                  <button className="btn btn-secondary btn-sm" disabled={busyId === o.id} onClick={() => advance(o.id)}>
                    Simulate next step
                  </button>
                )}
                {(o.status === "PLACED" || o.status === "ACCEPTED") && (
                  <button className="btn btn-secondary btn-sm" disabled={busyId === o.id} onClick={() => cancel(o.id)}>
                    Cancel order
                  </button>
                )}
              </div>
            </section>
          ))}
        </div>
      )}
    </main>
  );
}
