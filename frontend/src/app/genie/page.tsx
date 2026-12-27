"use client";

import Link from "next/link";
import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ChevronDown,
  ChevronUp,
  Lock,
  RotateCcw,
  ShoppingBag,
  Square,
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
import { DishCard3D, DishCardData } from "@/components/DishCard3D";
import { OrderTicket } from "@/components/OrderTicket";

type TraceStep = { tool: string; label: string; ok?: boolean; args?: any; summary?: any };
type ChatEntry = {
  role: "user" | "assistant";
  content: string;
  traces?: TraceStep[];
  dishes?: DishCardData[];
};

const SUGGESTIONS = ["Make it two", "Less spicy", "Show menu", "Preview my order"];
const CUISINE_FILTERS = ["All", "South Indian", "North Indian", "Chinese", "Biryani", "Street Food", "Healthy", "Desserts", "Seafood"];
const DIET_FILTERS = ["All", "veg", "jain", "egg", "nonveg"];
const SPICE_FILTERS = ["Any", "Mild (0-2)", "Medium (3)", "Hot (4-5)"];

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
  const [accountLoading, setAccountLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [ticketBusy, setTicketBusy] = useState(false);
  const [flashDishId, setFlashDishId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [liveTraces, setLiveTraces] = useState<TraceStep[]>([]);
  const [openTrace, setOpenTrace] = useState<string | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [cuisineFilter, setCuisineFilter] = useState("All");
  const [dietFilter, setDietFilter] = useState("All");
  const [spiceFilter, setSpiceFilter] = useState("Any");
  const abortRef = useRef<AbortController | null>(null);
  const autoSentRef = useRef(false);

  useEffect(() => {
    const ok = Boolean(getToken());
    setHasToken(ok);
    if (!ok) {
      setAccountLoading(false);
      return;
    }
    Promise.all([apiFetch<Profile>("/api/profile"), apiFetch<CartView>("/api/cart")])
      .then(([p, c]) => {
        setProfile(p);
        setCart(c);
        const q = searchParams.get("q");
        if (q && !autoSentRef.current) {
          autoSentRef.current = true;
          sendMessage(q);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load account"))
      .finally(() => setAccountLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function flashRow(dishId: string) {
    setFlashDishId(dishId);
    setTimeout(() => setFlashDishId((cur) => (cur === dishId ? null : cur)), 700);
  }

  async function sendMessage(text: string) {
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

  async function handlePlaceOrder(confirmHighValue: boolean, confirmBudgetOverage: boolean) {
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
          confirm_budget_overage: confirmBudgetOverage,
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

  function matchesFilters(d: DishCardData): boolean {
    if (cuisineFilter !== "All" && d.cuisine !== cuisineFilter) return false;
    if (dietFilter === "jain" && d.jain_friendly !== true) return false;
    if (dietFilter !== "All" && dietFilter !== "jain" && (d.veg_type || "").toLowerCase() !== dietFilter) return false;
    const sp = d.spice_level;
    if (spiceFilter === "Mild (0-2)" && (sp == null || sp > 2)) return false;
    if (spiceFilter === "Medium (3)" && sp !== 3) return false;
    if (spiceFilter === "Hot (4-5)" && (sp == null || sp < 4)) return false;
    return true;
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
      {accountLoading ? (
        <div style={{ display: "flex", gap: 8, marginBottom: 14 }} aria-label="Loading profile">
          <div className="skeleton" style={{ width: 92, height: 34 }} />
          <div className="skeleton" style={{ width: 112, height: 34 }} />
          <div className="skeleton" style={{ width: 140, height: 34 }} />
        </div>
      ) : profile && (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap", marginBottom: 14 }}>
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
                onClick={() => sendMessage(lastFailedText)}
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
              <div key={idx} style={{ marginBottom: 14 }}>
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
                            <span style={{ color: t.ok === false ? "var(--error-ink)" : "var(--success-ink)" }}>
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
                {m.dishes && m.dishes.length > 0 && (() => {
                  const filtered = m.dishes.filter(matchesFilters);
                  if (filtered.length === 0) {
                    return (
                      <div style={{ fontSize: 13, color: "var(--muted)", padding: "8px 0" }}>
                        No dishes in this reply match the selected filter chips.
                      </div>
                    );
                  }
                  return (
                    <div className="dish-grid">
                      {filtered.map((d) => (
                        <DishCard3D
                          key={d.id}
                          dish={d}
                          qty={qtyInCart(d.id)}
                          busy={ticketBusy}
                          onAdd={addDish}
                          onUpdateQty={updateQty}
                        />
                      ))}
                    </div>
                  );
                })()}
              </div>
            ))}
            {liveTraces.map((t, i) => (
              <div key={`live-${i}`} className="trace-wrap">
                <div className="trace-toggle">
                  <span>{t.label} · <code>{t.tool}</code>...</span>
                </div>
              </div>
            ))}
            {busy && (
              <div aria-live="polite">
                <div className="typing-box">
                  <span className="typing-dots" aria-hidden="true">
                    <span className="typing-dot" />
                    <span className="typing-dot" />
                    <span className="typing-dot" />
                  </span>
                  <span>Genie is checking live results</span>
                </div>
                {liveTraces.some((t) => t.tool === "search_restaurants" || t.tool === "get_menu") && (
                  <div className="dish-grid" aria-hidden="true">
                    <div className="skeleton" style={{ height: 150 }} />
                    <div className="skeleton" style={{ height: 150 }} />
                  </div>
                )}
              </div>
            )}
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: 12, paddingBottom: 10, borderBottom: "1px solid var(--line)" }}>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
              <span style={{ fontSize: 12, fontWeight: 600, color: "var(--muted)", marginRight: 2 }}>Cuisine:</span>
              {CUISINE_FILTERS.map((c) => (
                <button key={c} type="button" className={`chip-btn ${cuisineFilter === c ? "chip-btn-active" : ""}`} style={{ minHeight: 30, padding: "2px 10px", fontSize: 12 }} onClick={() => setCuisineFilter(c)}>
                  {c}
                </button>
              ))}
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
              <span style={{ fontSize: 12, fontWeight: 600, color: "var(--muted)", marginRight: 2 }}>Diet:</span>
              {DIET_FILTERS.map((d) => (
                <button key={d} type="button" className={`chip-btn ${dietFilter === d ? "chip-btn-active" : ""}`} style={{ minHeight: 30, padding: "2px 10px", fontSize: 12 }} onClick={() => setDietFilter(d)}>
                  {d === "All" ? "All" : d.toUpperCase()}
                </button>
              ))}
              <span style={{ fontSize: 12, fontWeight: 600, color: "var(--muted)", margin: "0 2px 0 6px" }}>Spice:</span>
              {SPICE_FILTERS.map((sp) => (
                <button key={sp} type="button" className={`chip-btn ${spiceFilter === sp ? "chip-btn-active" : ""}`} style={{ minHeight: 30, padding: "2px 10px", fontSize: 12 }} onClick={() => setSpiceFilter(sp)}>
                  {sp}
                </button>
              ))}
            </div>
          </div>

          <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 10 }}>
            {SUGGESTIONS.map((s) => (
              <button key={s} type="button" className="chip-btn" disabled={busy} onClick={() => sendMessage(s)}>
                {s}
              </button>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage(input);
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
    <Suspense fallback={<main className="container"><div className="skeleton" style={{ height: 260 }} /></main>}>
      <GenieInner />
    </Suspense>
  );
}
