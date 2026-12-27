"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import {
  apiFetch,
  CartView,
  clearToken,
  getToken,
  OrderResponse,
  PreviewOrder,
  Profile,
  streamChat,
} from "@/lib/api";

type TraceStep = { tool: string; label: string; ok?: boolean; summary?: any };
type ChatEntry = { role: "user" | "assistant"; content: string; traces?: TraceStep[] };

export default function GeniePage() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [cart, setCart] = useState<CartView | null>(null);
  const [preview, setPreview] = useState<PreviewOrder | null>(null);
  const [activeOrder, setActiveOrder] = useState<OrderResponse | null>(null);
  const [secondConfirmNeeded, setSecondConfirmNeeded] = useState(false);
  const [messages, setMessages] = useState<ChatEntry[]>([
    {
      role: "assistant",
      content: "Tell me what you'd like to eat — cuisine, spice level, budget, or ETA.",
    },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [liveTraces, setLiveTraces] = useState<TraceStep[]>([]);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!getToken()) return;
    Promise.all([
      apiFetch<Profile>("/api/profile"),
      apiFetch<CartView>("/api/cart"),
    ])
      .then(([p, c]) => {
        setProfile(p);
        setCart(c);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Auth error"));
  }, []);

  async function sendMessage(text: string, highValueConfirmedTurn = false) {
    const trimmed = text.trim();
    if (!trimmed || busy) return;
    setError("");
    setBusy(true);
    setLiveTraces([]);
    const history = [...messages, { role: "user" as const, content: trimmed }];
    setMessages(history);
    setInput("");

    const ctrl = new AbortController();
    abortRef.current = ctrl;
    const collectedTraces: TraceStep[] = [];

    try {
      await streamChat(
        history.map(({ role, content }) => ({ role, content })),
        highValueConfirmedTurn,
        (ev) => {
          if (ev.event === "tool_start") {
            const step: TraceStep = { tool: ev.data.tool, label: ev.data.label };
            collectedTraces.push(step);
            setLiveTraces([...collectedTraces]);
          } else if (ev.event === "tool_result") {
            const last = collectedTraces[collectedTraces.length - 1];
            if (last && last.tool === ev.data.tool) {
              last.ok = ev.data.ok;
              last.summary = ev.data.summary;
              setLiveTraces([...collectedTraces]);
            }
            if (ev.data.cart) setCart(ev.data.cart);
          } else if (ev.event === "done") {
            if (ev.data.cart) setCart(ev.data.cart);
            if (ev.data.preview) {
              setPreview(ev.data.preview);
              setSecondConfirmNeeded(Boolean(ev.data.requires_second_confirm));
            }
            if (ev.data.order) {
              setActiveOrder(ev.data.order);
              setPreview(null);
              setSecondConfirmNeeded(false);
            }
            setMessages((prev) => [
              ...prev,
              { role: "assistant", content: ev.data.reply, traces: collectedTraces },
            ]);
          } else if (ev.event === "error") {
            setError(ev.data.message || "Chat error");
          }
        },
        ctrl.signal
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError(err instanceof Error ? err.message : "Failed to reach Genie");
      }
    } finally {
      setBusy(false);
      setLiveTraces([]);
      abortRef.current = null;
    }
  }

  async function updateQty(dishId: string, qty: number) {
    try {
      const updated = await apiFetch<CartView>(`/api/cart/items/${dishId}`, {
        method: "PUT",
        body: JSON.stringify({ quantity: qty }),
      });
      setCart(updated);
      setPreview(null);
      setSecondConfirmNeeded(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update cart");
    }
  }

  async function handlePreview() {
    setError("");
    try {
      const p = await apiFetch<PreviewOrder>("/api/orders/preview", { method: "POST" });
      setPreview(p);
      setSecondConfirmNeeded(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Preview failed");
    }
  }

  async function handlePlaceOrder(confirmHighValue = false) {
    if (!preview) return;
    if (preview.requires_high_value_confirm && !confirmHighValue) {
      setSecondConfirmNeeded(true);
      return;
    }
    setError("");
    try {
      const order = await apiFetch<OrderResponse>("/api/orders/place", {
        method: "POST",
        body: JSON.stringify({
          confirmation_id: preview.confirmation_id,
          confirm_high_value: confirmHighValue,
        }),
      });
      setActiveOrder(order);
      setPreview(null);
      setSecondConfirmNeeded(false);
      const emptyCart = await apiFetch<CartView>("/api/cart");
      setCart(emptyCart);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Order failed");
    }
  }

  async function simulateNext() {
    if (!activeOrder) return;
    try {
      const next = await apiFetch<OrderResponse>(`/api/orders/${activeOrder.id}/simulate-next`, {
        method: "POST",
      });
      setActiveOrder(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Status step failed");
    }
  }

  if (!getToken()) {
    return (
      <main className="container" style={{ maxWidth: 520 }}>
        <section className="card">
          <h1 style={{ marginTop: 0 }}>Sign in to use Genie</h1>
          <p style={{ color: "var(--muted)" }}>
            Your cart, diet, allergens, and orders are isolated to your account.
          </p>
          <div style={{ display: "flex", gap: 12 }}>
            <Link href="/login" className="btn btn-primary">Log In</Link>
            <Link href="/signup" className="btn btn-secondary">Sign Up</Link>
          </div>
        </section>
      </main>
    );
  }

  const budgetPct = cart && cart.budget > 0 ? Math.min(100, (cart.total_amount / cart.budget) * 100) : 0;

  return (
    <main className="container">
      {profile && (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12, flexWrap: "wrap", gap: 8 }}>
          <div style={{ fontSize: 14 }}>
            <strong>{profile.name}</strong> · {profile.city} · Diet: <strong>{profile.diet}</strong>
            {profile.allergens.length > 0 && ` · No: ${profile.allergens.join(", ")}`} · Budget: ₹{profile.default_budget}
          </div>
          <button
            className="btn btn-secondary"
            style={{ minHeight: 36, fontSize: 13 }}
            onClick={() => {
              clearToken();
              window.location.href = "/login";
            }}
          >
            Log out
          </button>
        </div>
      )}

      {error && <div className="error-box">{error}</div>}

      <div className="genie-grid">
        {/* Chat panel */}
        <section className="card">
          <div style={{ minHeight: 360, maxHeight: 540, overflowY: "auto", marginBottom: 12 }}>
            {messages.map((m, idx) => (
              <div key={idx}>
                {m.traces && m.traces.length > 0 && (
                  <div style={{ marginBottom: 6 }}>
                    {m.traces.map((t, i) => (
                      <div key={i} className="trace-item">
                        {t.label} ({t.tool}) — {t.ok === false ? "blocked/error" : "done"}
                      </div>
                    ))}
                  </div>
                )}
                <div className={`msg ${m.role === "user" ? "msg-user" : "msg-assistant"}`}>
                  {m.content}
                </div>
              </div>
            ))}
            {liveTraces.map((t, i) => (
              <div key={`live-${i}`} className="trace-item">
                {t.label} ({t.tool})...
              </div>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage(input, secondConfirmNeeded);
            }}
            style={{ display: "flex", gap: 8 }}
          >
            <input
              className="input"
              placeholder="e.g. spicy veg under 300 in 30 mins, no peanuts"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={busy}
            />
            {busy ? (
              <button type="button" className="btn btn-secondary" onClick={() => abortRef.current?.abort()}>
                Stop
              </button>
            ) : (
              <button type="submit" className="btn btn-primary">Send</button>
            )}
          </form>
        </section>

        {/* Live Order Ticket */}
        <aside className="card">
          <h2 style={{ margin: "0 0 8px", fontSize: 20 }}>Order Ticket</h2>
          {!cart || cart.items.length === 0 ? (
            <p style={{ color: "var(--muted)", fontSize: 14 }}>Your cart is empty.</p>
          ) : (
            <>
              <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 8 }}>
                {cart.restaurant_name} ({cart.restaurant_id})
              </div>
              {cart.items.map((it) => (
                <div key={it.dish_id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "6px 0", borderBottom: "1px solid var(--border)", fontSize: 14 }}>
                  <div>
                    <div>{it.dish_name}</div>
                    <div style={{ fontSize: 12, color: "var(--muted)" }}>{it.dish_id} · ₹{it.unit_price}</div>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <button className="btn btn-secondary" style={{ minHeight: 32, padding: "0 10px" }} onClick={() => updateQty(it.dish_id, it.quantity - 1)}>-</button>
                    <span>{it.quantity}</span>
                    <button className="btn btn-secondary" style={{ minHeight: 32, padding: "0 10px" }} onClick={() => updateQty(it.dish_id, it.quantity + 1)}>+</button>
                  </div>
                </div>
              ))}
              <div style={{ fontSize: 14, marginTop: 10 }}>
                <div style={{ display: "flex", justifyContent: "space-between" }}><span>Subtotal</span><span>₹{cart.subtotal.toFixed(2)}</span></div>
                <div style={{ display: "flex", justifyContent: "space-between" }}><span>Delivery</span><span>₹{cart.delivery_fee.toFixed(2)}</span></div>
                <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 700 }}><span>Total</span><span>₹{cart.total_amount.toFixed(2)}</span></div>
                {cart.eta_minutes !== null && <div style={{ color: "var(--muted)", fontSize: 13 }}>ETA: ~{cart.eta_minutes} mins</div>}
              </div>
              <div className="budget-bar"><div className="budget-fill" style={{ width: `${budgetPct}%`, background: cart.within_budget ? "var(--highlight)" : "var(--nonveg)" }} /></div>
              <div style={{ fontSize: 12, marginBottom: 10 }}>
                {cart.safety_checks.map((c, i) => (
                  <div key={i} style={{ color: c.passed ? "var(--veg)" : "var(--nonveg)" }}>
                    {c.passed ? "✓" : "✕"} {c.detail}
                  </div>
                ))}
              </div>

              {!preview ? (
                <button className="btn btn-primary" style={{ width: "100%" }} onClick={handlePreview}>
                  Preview Order
                </button>
              ) : (
                <div style={{ borderTop: "1px solid var(--border)", paddingTop: 10 }}>
                  <div style={{ fontSize: 13, marginBottom: 8 }}>
                    Confirming <strong>₹{preview.total_amount.toFixed(2)}</strong> to {preview.delivery_address}.
                  </div>
                  {secondConfirmNeeded ? (
                    <div style={{ background: "#fff7ed", border: "1px solid #fed7aa", padding: 10, borderRadius: 6, marginBottom: 8, fontSize: 13 }}>
                      Total exceeds ₹2,000 (<strong>₹{preview.total_amount.toFixed(2)}</strong>). Click below to give your second explicit confirmation.
                      <button className="btn btn-primary" style={{ width: "100%", marginTop: 8 }} onClick={() => handlePlaceOrder(true)}>
                        Yes, confirm ₹{preview.total_amount.toFixed(2)}
                      </button>
                    </div>
                  ) : (
                    <button className="btn btn-primary" style={{ width: "100%" }} onClick={() => handlePlaceOrder(false)}>
                      Place Order
                    </button>
                  )}
                  <button className="btn btn-secondary" style={{ width: "100%", marginTop: 6 }} onClick={() => { setPreview(null); setSecondConfirmNeeded(false); }}>
                    Change Order
                  </button>
                </div>
              )}
            </>
          )}

          {activeOrder && (
            <div style={{ borderTop: "2px solid var(--border)", marginTop: 16, paddingTop: 12, fontSize: 14 }}>
              <div style={{ fontWeight: 700 }}>Active Order</div>
              <div>{activeOrder.restaurant_name} · ₹{activeOrder.total_amount.toFixed(2)}</div>
              <div>Status: <strong>{activeOrder.status}</strong></div>
              {activeOrder.status !== "DELIVERED" && activeOrder.status !== "CANCELLED" && (
                <button className="btn btn-secondary" style={{ width: "100%", marginTop: 8 }} onClick={simulateNext}>
                  Simulate Next Status
                </button>
              )}
            </div>
          )}
        </aside>
      </div>
    </main>
  );
}
