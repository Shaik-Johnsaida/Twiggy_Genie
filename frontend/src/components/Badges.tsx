export const SPICE_TEXT: Record<number, string> = {
  0: "No spice",
  1: "Mild",
  2: "Light",
  3: "Medium",
  4: "Hot",
  5: "Extra hot",
};

export function DietBadge({
  vegType,
  jainFriendly,
}: {
  vegType?: string | null;
  jainFriendly?: boolean | null;
}) {
  const norm = (vegType || "").toLowerCase();
  if (norm === "nonveg") {
    return (
      <span className="diet-marker diet-nonveg">
        <span className="diet-box" aria-hidden="true">
          <span className="diet-dot" />
        </span>
        Non-Veg
      </span>
    );
  }
  if (norm === "egg") {
    return (
      <span className="diet-marker diet-egg">
        <span className="diet-box" aria-hidden="true">
          <span className="diet-dot" />
        </span>
        Egg
      </span>
    );
  }
  return (
    <span className="diet-marker diet-veg">
      <span className="diet-box" aria-hidden="true">
        <span className="diet-dot" />
      </span>
      {jainFriendly ? "Veg · Jain" : "Veg"}
    </span>
  );
}

export function SpiceLabel({ level }: { level?: number | null }) {
  if (level === null || level === undefined) return null;
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 5, fontSize: 12, color: "var(--muted)" }}>
      <span className="spice-meter" aria-label={`Spice ${level} out of 5`}>
        {[1, 2, 3, 4, 5].map((n) => (
          <span key={n} className={`spice-pip ${n <= level ? "spice-pip-on" : ""}`} />
        ))}
      </span>
      <span>{SPICE_TEXT[level] || `Spice ${level}`}</span>
    </span>
  );
}

export const ORDER_STEPS = [
  "PLACED",
  "ACCEPTED",
  "PREPARING",
  "OUT_FOR_DELIVERY",
  "DELIVERED",
];

export function OrderProgressBar({ status }: { status: string }) {
  if (status === "CANCELLED") {
    return (
      <div className="alert-error" style={{ marginTop: 8 }}>
        This order was cancelled.
      </div>
    );
  }
  const activeIdx = ORDER_STEPS.indexOf(status);
  const fillPct = activeIdx >= 0 ? ((activeIdx + 1) / ORDER_STEPS.length) * 100 : 0;
  return (
    <div>
      <div className="track-bar-track" aria-hidden="true">
        <div className="track-bar-fill" style={{ width: `${fillPct}%` }} />
      </div>
      <div className="step-row" role="list" aria-label="Order progress">
        {ORDER_STEPS.map((step, idx) => {
          const cls =
            idx < activeIdx
              ? "step-item step-item-done"
              : idx === activeIdx
              ? "step-item step-item-active"
              : "step-item";
          return (
            <div key={step} className={cls} role="listitem">
              {step.replace(/_/g, " ")}
            </div>
          );
        })}
      </div>
    </div>
  );
}
