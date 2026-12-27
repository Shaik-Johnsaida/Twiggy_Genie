"use client";

import { useRef, useState } from "react";
import { Minus, Plus, Star } from "lucide-react";
import { DietBadge, SpiceLabel } from "./Badges";

export type DishCardData = {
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

export function DishCard3D({
  dish,
  qty,
  busy,
  onAdd,
  onUpdateQty,
}: {
  dish: DishCardData;
  qty: number;
  busy: boolean;
  onAdd: (dishId: string) => void;
  onUpdateQty: (dishId: string, qty: number) => void;
}) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [tilt, setTilt] = useState({ rx: 0, ry: 0, mx: 50, my: 50, active: false });

  function handleMove(e: React.PointerEvent<HTMLDivElement>) {
    if (e.pointerType === "touch") return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const el = ref.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width;
    const py = (e.clientY - rect.top) / rect.height;
    setTilt({
      rx: (0.5 - py) * 9,
      ry: (px - 0.5) * 9,
      mx: px * 100,
      my: py * 100,
      active: true,
    });
  }

  function handleLeave() {
    setTilt({ rx: 0, ry: 0, mx: 50, my: 50, active: false });
  }

  return (
    <div
      ref={ref}
      className="dish-card dish-card-3d"
      onPointerMove={handleMove}
      onPointerLeave={handleLeave}
      style={{
        transform: tilt.active
          ? `perspective(700px) rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg) translateY(-2px)`
          : "perspective(700px) rotateX(0deg) rotateY(0deg)",
        backgroundImage: tilt.active
          ? `radial-gradient(220px circle at ${tilt.mx}% ${tilt.my}%, color-mix(in srgb, var(--primary) 16%, transparent), transparent 65%)`
          : undefined,
      }}
    >
      <div className="dish-card-banner">
        <span style={{ fontSize: 12, fontWeight: 600 }}>
          {dish.restaurant_name || dish.restaurant_id}
        </span>
        {dish.rating != null && (
          <span
            className="tabular"
            style={{ display: "inline-flex", alignItems: "center", gap: 3, fontSize: 12, fontWeight: 600 }}
          >
            <Star size={12} fill="currentColor" aria-hidden="true" /> {dish.rating}
          </span>
        )}
      </div>

      <div>
        <DietBadge vegType={dish.veg_type} jainFriendly={dish.jain_friendly} />
        <div style={{ fontWeight: 700, fontSize: 15, marginTop: 6, color: "var(--ink)" }}>
          {dish.name}
        </div>
        <div style={{ fontSize: 12, color: "var(--muted)" }}>{dish.id}</div>
      </div>

      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center", fontSize: 12, color: "var(--muted)" }}>
        <SpiceLabel level={dish.spice_level} />
        {dish.eta_minutes != null && <span>~{dish.eta_minutes} min</span>}
      </div>

      {dish.allergens && dish.allergens.length > 0 && (
        <div style={{ fontSize: 11, color: "var(--muted)" }}>
          Contains: {dish.allergens.map((a) => a.replace("_", " ")).join(", ")}
        </div>
      )}

      <div style={{ marginTop: "auto", display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
        <strong className="tabular" style={{ fontSize: 16, color: "var(--ink)" }}>
          ₹{dish.price}
        </strong>
        {qty === 0 ? (
          <button type="button" className="btn btn-primary btn-sm" disabled={busy} onClick={() => onAdd(dish.id)}>
            Add
          </button>
        ) : (
          <div style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
            <button
              type="button"
              aria-label={`Decrease quantity of ${dish.name}`}
              className="btn btn-secondary"
              style={{ minHeight: 34, minWidth: 34, padding: 0 }}
              disabled={busy}
              onClick={() => onUpdateQty(dish.id, qty - 1)}
            >
              <Minus size={13} />
            </button>
            <span className="tabular" style={{ minWidth: 20, textAlign: "center", fontWeight: 700, fontSize: 13 }}>
              {qty}
            </span>
            <button
              type="button"
              aria-label={`Increase quantity of ${dish.name}`}
              className="btn btn-secondary"
              style={{ minHeight: 34, minWidth: 34, padding: 0 }}
              disabled={busy}
              onClick={() => onUpdateQty(dish.id, qty + 1)}
            >
              <Plus size={13} />
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
