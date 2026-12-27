"use client";

import Link from "next/link";
import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ChevronDown,
  ChevronUp,
  Lock,
  Minus,
  Plus,
  RotateCcw,
  ShoppingBag,
  Square,
  Star,
  X,
} from "lucide-react";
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
import { DietBadge, SpiceLabel } from "@/components/Badges";
import { OrderTicket } from "@/components/OrderTicket";

type DishCard = {
  id: string;
  restaurant_id: string;
  restaurant_name?: string;
  cuisine?: string;
  name: string;
  veg_type?: string | null;
  jain_friendly?: boolean | null;
  spice_level?: number | null;
  allergens?: string[] | null;
  price: number;
  rating?: number | null;
  eta_minutes?: number | null;
};

type TraceStep = { tool: string; label: string; ok?: boolean; args?: any; summary?: any };
type ChatEntry = {
  role: "user" | "assistant";
  content: string;
  traces?: TraceStep[];
  dishes?: DishCard[];
};

const SUGGESTIONS = ["Make it two", "Less spicy", "Show menu", "Preview my order"];
const CUISINE_TINT: Record<string, string> = {
  "South Indian": "#eaf4ee",
  "North Indian": "#fdf2e9",
  Chinese: "#f9ecec",
  Biryani: "#fef6df",
  "Street Food": "#fef3e7",
  Healthy: "#e8f5ee",
  Desserts: "#f8edf2",
  Seafood: "#eaf2f7",
};

function GenieInner() {
  const searchParams = useSearchParams();
  const [hasToken, setHasToken] = useState<boolean | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [cart, setCart] = useState<CartView | null>(null);
  const [preview, setPreview] = useState<PreviewOrder | null>(null);
  const [activeOrder, setActiveOrder] = useState<OrderResponse | null>(null);
  const [secondConfirmNeeded, setSecondConfirmNeeded] = useState(false);
  const [messages, setMessages] = useState<ChatEntry[]>([
    {
      role: "assistant",
      content: "Tell me what you'd like to eat: cuisine, spice level, budget or delivery time.",
    },
  ]);
  const [input, setInput] = useState("");
  const [lastFailedText, setLastFailedText] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [ticketBusy, setTicketBusy] = useState(false);
  const [flashDishId, setFlashDishId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [liveTraces, setLiveTraces] = useState<TraceStep[]>([]);
  const [openTrace, setOpenTrace] = useState<string | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const autoSentRef = useRef(false);

  useEffect(() => {
    const ok = Boolean(getToken());
    setHasToken(ok);
    if (!ok) return;
    Promise.all([apiFetch<Profile>("/api/profile"), apiFetch<CartView>("/api/cart")])
      .then(([p, c]) => {
        setProfile(p);
        setCart(c);
        const q = searchParams.get("q");
        if (q && !autoSentRef.current) {
          autoSentRef.current = true;
          sendMessage(q, false);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load account"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function flashRow(dishId: string) {
    setFlashDishId(dishId);
    setTimeout(() => setFlashDishId((cur) => (cur === dishId ? null : cur)), 700);
  }

  async function sendMessage(text: string, highValueConfirmedTurn = false) {
    const trimmed = text.trim();
    if (!trimmed || busy) return;
    setError("");
    setLastFailedText(null);
    setBusy(true);
    setLiveTraces([]);
    const history: ChatEntry[] = [...messages, { role: "user", content: trimmed }];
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
            const step: TraceStep = { tool: ev.data.tool, label: ev.data.label, args: ev.data.args };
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
              {
                role: "assistant",
                content: ev.data.reply,
                traces: collectedTraces,
                dishes: ev.data.dishes || [],
              },
            ]);
          } else if (ev.event === "error") {
            setError(ev.data.message || "Chat error");
            setLastFailedText(trimmed);
          }
        },
        ctrl.signal
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError(err instanceof Error ? err.message : "Could not reach Genie");
        setLastFailedText(trimmed);
      }
    } finally {
      setBusy(false);
      setLiveTraces([]);
      abortRef.current = null;
    }
  }

  async function addDish(dishId: string) {
    setTicketBusy(true);
    setError("");
    try {
      const updated = await apiFetch<CartView>("/api/cart/items", {
        method: "POST",
        body: JSON.stringify({ dish_id: dishId, quantity: 1 }),
      });
      setCart(updated);
      setPreview(null);
      setSecondConfirmNeeded(false);
      flashRow(dishId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add dish");
    } finally {
      setTicketBusy(false);
    }
  }

  async function updateQty(dishId: string, qty: number) {
    setTicketBusy(true);
    setError("");
    try {
      const updated = await apiFetch<CartView>(`/api/cart/items/${dishId}`, {
        method: "PUT",
        body: JSON.stringify({ quantity: qty }),
      });
      setCart(updated);
      setPreview(null);
      setSecondConfirmNeeded(false);
      flashRow(dishId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update cart");
    } finally {
      setTicketBusy(false);
    }
  }

  async function handlePreview() {
    setTicketBusy(true);
    setError("");
    try {
      const p = await apiFetch<PreviewOrder>("/api/orders/preview", { method: "POST" });
      setPreview(p);
      setSecondConfirmNeeded(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Preview failed");
    } finally {
      setTicketBusy(false);
    }
  }

  async function handlePlaceOrder(confirmHighValue: boolean) {
    if (!preview) return;
    if (preview.requires_high_value_confirm && !confirmHighValue) {
      setSecondConfirmNeeded(true);
      return;
    }
    setTicketBusy(true);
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
      setCart(await apiFetch<CartView>("/api/cart"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Order failed");
    } finally {
      setTicketBusy(false);
    }
  }

  async function simulateNext() {
    if (!activeOrder) return;
    setTicketBusy(true);
    try {
      setActiveOrder(
        await apiFetch<OrderResponse>(`/api/orders/${activeOrder.id}/simulate-next`, {
          method: "POST",
        })
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Status step failed");
    } finally {
      setTicketBusy(false);
    }
  }

  function qtyInCart(dishId: string): number {
    return cart?.items.find((i) => i.dish_id === dishId)?.quantity || 0;
  }

  if (hasToken === false) {
    return (
      <main className="container" style={{ maxWidth: 520 }}>
        <section className="card">
          <h1 style={{ marginTop: 0 }}>Sign in to chat with Genie</h1>
          <p style={{ color: "var(--muted)" }}>
            Your cart, diet, allergens and orders are strictly isolated to your account.
          </p>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            <Link href="/login/" className="btn btn-primary">Log in</Link>
            <Link href="/signup/" className="btn btn-secondary">Create account</Link>
          </div>
        </section>
      </main>
    );
  }

  const itemCount = cart?.items.reduce((acc, it) => acc + it.quantity, 0) || 0;

  return (
    <main className="container">
      {profile && (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap", marginBottom: 12 }}>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
            <Link href="/profile/" className="chip chip-locked" title="Change in Profile">
              <Lock size={12} aria-hidden="true" /> {profile.diet}
            </Link>
            {profile.allergens.map((a) => (
              <Link key={a} href="/profile/" className="chip chip-locked" title="Change in Profile">
                <Lock size={12} aria-hidden="true" /> no {a.replace("_", " ")}
              </Link>
            ))}
            <span className="chip tabular">{profile.city} · ₹{profile.default_budget}</span>
          </div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => {
              clearToken();
              window.location.href = "/login/";
            }}
          >
            Log out
          </button>
        </div>
      )}

      {error && (
        <div className="alert-error" role="alert">
          <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
          <div style={{ flex: 1 }}>
            {error}
            {lastFailedText && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                style={{ marginLeft: 10 }}
                onClick={() => sendMessage(lastFailedText, secondConfirmNeeded)}
              >
                <RotateCcw size={13} aria-hidden="true" /> Retry
              </button>
            )}
          </div>
        </div>
      )}

      <div className="genie-grid">
        <section className="card">
          <div style={{ minHeight: 380, maxHeight: 560, overflowY: "auto", marginBottom: 12, paddingRight: 4 }}>
            {messages.map((m, idx) => (
              <div key={idx} style={{ marginBottom: 12 }}>
                {m.traces &&
                  m.traces.map((t, i) => {
                    const key = `${idx}-${i}`;
                    const open = openTrace === key;
                    return (
                      <div key={key} className="trace-wrap">
                        <button
                          type="button"
                          className="trace-toggle"
                          onClick={() => setOpenTrace(open ? null : key)}
                        >
                          <span>
                            {t.label} · <code>{t.tool}</code>{" "}
                            <span style={{ color: t.ok === false ? "var(--nonveg)" : "var(--veg)" }}>
                              ({t.ok === false ? "blocked" : "ok"})
                            </span>
                          </span>
                          {open ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                        </button>
                        {open && (
                          <pre className="trace-body">
                            {JSON.stringify({ args: t.args, ok: t.ok }, null, 2)}
                          </pre>
                        )}
                      </div>
                    );
                  })}
                <div className={`msg ${m.role === "user" ? "msg-user" : "msg-assistant"}`}>
                  {m.content}
                </div>
                {m.dishes && m.dishes.length > 0 && (
                  <div className="dish-grid">
                    {m.dishes.map((d) => {
                      const q = qtyInCart(d.id);
                      const bg = CUISINE_TINT[d.cuisine || ""] || "#f2f4f0";
                      return (
                        <div key={d.id} className="dish-card">
                          <div style={{ background: bg, borderRadius: 6, padding: "8px 10px", display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                            <span style={{ fontSize: 12, fontWeight: 600 }}>{d.restaurant_name || d.restaurant_id}</span>
                            {d.rating != null && (
                              <span className="tabular" style={{ display: "inline-flex", alignItems: "center", gap: 3, fontSize: 12, fontWeight: 600 }}>
                                <Star size={12} fill="#FFC845" color="#16241D" aria-hidden="true" /> {d.rating}
                              </span>
                            )}
                          </div>
                          <div>
                            <DietBadge vegType={d.veg_type} jainFriendly={d.jain_friendly} />
                            <div style={{ fontWeight: 700, fontSize: 15, marginTop: 4 }}>{d.name}</div>
                            <div style={{ fontSize: 12, color: "var(--muted)" }}>{d.id}</div>
                          </div>
                          <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center", fontSize: 12, color: "var(--muted)" }}>
                            <SpiceLabel level={d.spice_level} />
                            {d.eta_minutes != null && <span>~{d.eta_minutes} min</span>}
                          </div>
                          {d.allergens && d.allergens.length > 0 && (
                            <div style={{ fontSize: 11, color: "var(--muted)" }}>
                              Contains: {d.allergens.map((a) => a.replace("_", " ")).join(", ")}
                            </div>
                          )}
                          <div style={{ marginTop: "auto", display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                            <strong className="tabular" style={{ fontSize: 16 }}>₹{d.price}</strong>
                            {q === 0 ? (
                              <button type="button" className="btn btn-primary btn-sm" disabled={ticketBusy} onClick={() => addDish(d.id)}>
                                Add
                              </button>
                            ) : (
                              <div style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                                <button type="button" className="btn btn-secondary" style={{ minHeight: 34, minWidth: 34, padding: 0 }} disabled={ticketBusy} onClick={() => updateQty(d.id, q - 1)}>
                                  <Minus size={13} />
                                </button>
                                <span className="tabular" style={{ minWidth: 18, textAlign: "center", fontWeight: 700, fontSize: 13 }}>{q}</span>
                                <button type="button" className="btn btn-secondary" style={{ minHeight: 34, minWidth: 34, padding: 0 }} disabled={ticketBusy} onClick={() => updateQty(d.id, q + 1)}>
                                  <Plus size={13} />
                                </button>
                              </div>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
            {liveTraces.map((t, i) => (
              <div key={`live-${i}`} className="trace-wrap">
                <div className="trace-toggle">
                  <span>{t.label} · <code>{t.tool}</code>...</span>
                </div>
              </div>
            ))}
          </div>

          <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 10 }}>
            {SUGGESTIONS.map((s) => (
              <button key={s} type="button" className="chip-btn" disabled={busy} onClick={() => sendMessage(s, false)}>
                {s}
              </button>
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
              aria-label="Message Genie"
              placeholder="e.g. spicy veg under ₹300 in 30 mins, no peanuts"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={busy}
            />
            {busy ? (
              <button type="button" className="btn btn-secondary" onClick={() => abortRef.current?.abort()}>
                <Square size={14} aria-hidden="true" /> Stop
              </button>
            ) : (
              <button type="submit" className="btn btn-primary">Send</button>
            )}
          </form>
        </section>

        <aside className="ticket-desktop">
          <OrderTicket
            cart={cart}
            preview={preview}
            activeOrder={activeOrder}
            secondConfirmNeeded={secondConfirmNeeded}
            flashDishId={flashDishId}
            busy={ticketBusy || busy}
            onUpdateQty={updateQty}
            onPreview={handlePreview}
            onPlace={handlePlaceOrder}
            onCancelPreview={() => {
              setPreview(null);
              setSecondConfirmNeeded(false);
            }}
            onSimulateNext={simulateNext}
          />
        </aside>
      </div>

      {/* Mobile bottom cart bar */}
      <div className="mobile-cart-bar">
        <div className="tabular" style={{ fontSize: 14 }}>
          <strong>{itemCount} item{itemCount === 1 ? "" : "s"}</strong>
          {cart && cart.total_amount > 0 && ` · ₹${cart.total_amount.toFixed(0)}`}
        </div>
        <button type="button" className="btn btn-primary btn-sm" onClick={() => setSheetOpen(true)}>
          <ShoppingBag size={15} aria-hidden="true" /> View ticket
        </button>
      </div>

      {sheetOpen && (
        <div className="sheet-backdrop" onClick={() => setSheetOpen(false)}>
          <div className="sheet-panel" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 8 }}>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setSheetOpen(false)}>
                <X size={15} aria-hidden="true" /> Close
              </button>
            </div>
            <OrderTicket
              cart={cart}
              preview={preview}
              activeOrder={activeOrder}
              secondConfirmNeeded={secondConfirmNeeded}
              flashDishId={flashDishId}
              busy={ticketBusy || busy}
              onUpdateQty={updateQty}
              onPreview={handlePreview}
              onPlace={handlePlaceOrder}
              onCancelPreview={() => {
                setPreview(null);
                setSecondConfirmNeeded(false);
              }}
              onSimulateNext={simulateNext}
            />
          </div>
        </div>
      )}
    </main>
  );
}

export default function GeniePage() {
  return (
    <Suspense fallback={<main className="container"><p style={{ color: "var(--muted)" }}>Loading Genie...</p></main>}>
      <GenieInner />
    </Suspense>
  );
}
