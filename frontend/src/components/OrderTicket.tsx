"use client";

import { useEffect, useState } from "react";
import { Check, AlertCircle, Clock, Minus, Plus, ReceiptText } from "lucide-react";
import { CartView, OrderResponse, PreviewOrder } from "@/lib/api";
import { DietBadge, OrderProgressBar } from "./Badges";

export function OrderTicket({
  cart,
  preview,
  activeOrder,
  secondConfirmNeeded,
  flashDishId,
  busy,
  onUpdateQty,
  onPreview,
  onPlace,
  onCancelPreview,
  onSimulateNext,
}: {
  cart: CartView | null;
  preview: PreviewOrder | null;
  activeOrder: OrderResponse | null;
  secondConfirmNeeded: boolean;
  flashDishId: string | null;
  busy: boolean;
  onUpdateQty: (dishId: string, qty: number) => void;
  onPreview: () => void;
  onPlace: (confirmHighValue: boolean, confirmBudgetOverage: boolean) => void;
  onCancelPreview: () => void;
  onSimulateNext: () => void;
}) {
  const [secsLeft, setSecsLeft] = useState<number | null>(null);

  useEffect(() => {
    if (!preview?.expires_at) {
      setSecsLeft(null);
      return;
    }
    const tick = () => {
      const diff = Math.max(0, Math.floor((new Date(preview.expires_at).getTime() - Date.now()) / 1000));
      setSecsLeft(diff);
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [preview?.expires_at]);

  const budgetPct =
    cart && cart.budget > 0 ? Math.min(100, (cart.total_amount / cart.budget) * 100) : 0;

  return (
    <div className="ticket-card">
      <div className="ticket-head">
        <h2 style={{ margin: 0, fontSize: 18, display: "inline-flex", alignItems: "center", gap: 8 }}>
          <ReceiptText size={18} aria-hidden="true" />
          Order Ticket
        </h2>
        {cart?.eta_minutes != null ? (
          <span style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: 12, fontWeight: 600 }}>
            <Clock size={13} aria-hidden="true" /> ~{cart.eta_minutes} min
          </span>
        ) : (
          <span style={{ fontSize: 12, fontWeight: 600 }}>Live</span>
        )}
      </div>

      <div className="ticket-body">
        {!cart || cart.items.length === 0 ? (
          <p style={{ color: "var(--muted)", fontSize: 14, margin: "4px 0 0" }}>
            Your ticket is empty. Ask Genie for dishes or tap Add on any dish card.
          </p>
        ) : (
          <>
            <div style={{ fontSize: 14, fontWeight: 700, marginBottom: 6, color: "var(--ink)" }}>
              {cart.restaurant_name}{" "}
              <span style={{ fontWeight: 400, color: "var(--muted)" }}>({cart.restaurant_id})</span>
            </div>

            <div style={{ borderTop: "1px dashed var(--line)" }}>
              {cart.items.map((it) => (
                <div
                  key={it.dish_id}
                  className={`ticket-item-row ${flashDishId === it.dish_id ? "row-flash" : ""}`}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: 8,
                    padding: "10px 0",
                    borderBottom: "1px solid var(--line)",
                  }}
                >
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 14, fontWeight: 600, color: "var(--ink)" }}>{it.dish_name}</div>
                    <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap", marginTop: 3 }}>
                      <DietBadge vegType={it.veg_type} jainFriendly={it.jain_friendly} />
                      <span className="tabular" style={{ fontSize: 12, color: "var(--muted)" }}>
                        {it.dish_id} · ₹{it.unit_price}
                      </span>
                    </div>
                  </div>
                  <div style={{ display: "inline-flex", alignItems: "center", gap: 4, flexShrink: 0 }}>
                    <button
                      type="button"
                      aria-label={`Decrease quantity of ${it.dish_name}`}
                      className="btn btn-secondary"
                      style={{ minHeight: 36, minWidth: 36, padding: 0 }}
                      disabled={busy}
                      onClick={() => onUpdateQty(it.dish_id, it.quantity - 1)}
                    >
                      <Minus size={14} />
                    </button>
                    <span className="tabular" style={{ minWidth: 20, textAlign: "center", fontWeight: 700, fontSize: 14 }}>
                      {it.quantity}
                    </span>
                    <button
                      type="button"
                      aria-label={`Increase quantity of ${it.dish_name}`}
                      className="btn btn-secondary"
                      style={{ minHeight: 36, minWidth: 36, padding: 0 }}
                      disabled={busy}
                      onClick={() => onUpdateQty(it.dish_id, it.quantity + 1)}
                    >
                      <Plus size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <div className="tabular" style={{ fontSize: 14, marginTop: 12, display: "flex", flexDirection: "column", gap: 4 }}>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span style={{ color: "var(--muted)" }}>Subtotal</span>
                <span>₹{cart.subtotal.toFixed(2)}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span style={{ color: "var(--muted)" }}>Delivery fee</span>
                <span>₹{cart.delivery_fee.toFixed(2)}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 700, fontSize: 16, paddingTop: 6, borderTop: "1px dashed var(--line)" }}>
                <span>Total</span>
                <span>₹{cart.total_amount.toFixed(2)}</span>
              </div>
            </div>

            <div style={{ marginTop: 10 }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, color: "var(--muted)" }}>
                <span>Budget</span>
                <span className="tabular">₹{cart.total_amount.toFixed(0)} / ₹{cart.budget.toFixed(0)}</span>
              </div>
              <div className="budget-bar">
                <div
                  className="budget-fill"
                  style={{
                    width: `${budgetPct}%`,
                    background: cart.within_budget
                      ? "linear-gradient(90deg, var(--primary), var(--accent))"
                      : "var(--nonveg)",
                  }}
                />
              </div>
            </div>

            {cart.safety_checks.length > 0 && (
              <div style={{ fontSize: 12, display: "flex", flexDirection: "column", gap: 4, margin: "10px 0 14px" }}>
                {cart.safety_checks.map((c, i) => (
                  <div
                    key={i}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 6,
                      color: c.passed ? "var(--success-ink)" : "var(--error-ink)",
                    }}
                  >
                    {c.passed ? <Check size={13} aria-hidden="true" /> : <AlertCircle size={13} aria-hidden="true" />}
                    <span>{c.detail}</span>
                  </div>
                ))}
              </div>
            )}

            {!preview ? (
              <button type="button" className="btn btn-primary" style={{ width: "100%" }} disabled={busy} onClick={onPreview}>
                Preview order
              </button>
            ) : (
              <div className="confirm-flip" style={{ borderTop: "1px solid var(--line)", paddingTop: 12 }}>
                <div style={{ fontSize: 13, marginBottom: 8 }}>
                  Delivering to <strong>{preview.delivery_address}</strong>
                  {secsLeft !== null && (
                    <div style={{ color: secsLeft === 0 ? "var(--error-ink)" : "var(--muted)", marginTop: 2 }} className="tabular">
                      {secsLeft > 0
                        ? `Confirmation expires in ${Math.floor(secsLeft / 60)}:${String(secsLeft % 60).padStart(2, "0")}`
                        : "Confirmation expired — click Change order to refresh"}
                    </div>
                  )}
                </div>

                {!preview.within_budget && (
                  <div className="alert-error" style={{ fontSize: 12 }}>
                    Total <strong className="tabular">₹{preview.total_amount.toFixed(2)}</strong> exceeds your budget of <strong className="tabular">₹{preview.budget.toFixed(2)}</strong>. Clicking place order below explicitly approves this overage.
                  </div>
                )}

                {secondConfirmNeeded ? (
                  <div className="alert-warning">
                    <strong>Second confirmation required:</strong> total is{" "}
                    <strong className="tabular">₹{preview.total_amount.toFixed(2)}</strong> (above ₹2,000).
                    <button
                      type="button"
                      className="btn btn-primary"
                      style={{ width: "100%", marginTop: 8 }}
                      disabled={busy || secsLeft === 0}
                      onClick={() => onPlace(true, !preview.within_budget)}
                    >
                      Yes, place order for ₹{preview.total_amount.toFixed(2)}
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    className="btn btn-primary"
                    style={{ width: "100%" }}
                    disabled={busy || secsLeft === 0}
                    onClick={() => onPlace(false, !preview.within_budget)}
                  >
                    {!preview.within_budget ? "Approve over-budget & place order" : "Place order"}
                  </button>
                )}

                <button
                  type="button"
                  className="btn btn-secondary"
                  style={{ width: "100%", marginTop: 8 }}
                  disabled={busy}
                  onClick={onCancelPreview}
                >
                  Change order
                </button>
              </div>
            )}
          </>
        )}

        {activeOrder && (
          <div style={{ borderTop: "1px dashed var(--line)", marginTop: 16, paddingTop: 14 }}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 14, fontWeight: 700 }}>
              <span>Active order</span>
              <span className="tabular">₹{activeOrder.total_amount.toFixed(2)}</span>
            </div>
            <div style={{ fontSize: 13, color: "var(--muted)" }}>{activeOrder.restaurant_name}</div>
            <OrderProgressBar status={activeOrder.status} />
            {activeOrder.status !== "DELIVERED" && activeOrder.status !== "CANCELLED" && (
              <button type="button" className="btn btn-secondary btn-sm" style={{ width: "100%" }} disabled={busy} onClick={onSimulateNext}>
                Simulate next status
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
