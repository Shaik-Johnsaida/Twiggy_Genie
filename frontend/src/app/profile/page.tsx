"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiFetch, getToken, Profile } from "@/lib/api";

const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"];
const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

export default function ProfilePage() {
  const [hasToken, setHasToken] = useState<boolean | null>(null);
  const [name, setName] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [address, setAddress] = useState("");
  const [diet, setDiet] = useState("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [budget, setBudget] = useState("500");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    const ok = Boolean(getToken());
    setHasToken(ok);
    if (!ok) {
      setLoading(false);
      return;
    }
    apiFetch<Profile>("/api/profile")
      .then((p) => {
        setName(p.name);
        setCity(p.city);
        setAddress(p.address);
        setDiet(p.diet);
        setAllergens(p.allergens || []);
        setBudget(String(p.default_budget));
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load profile"))
      .finally(() => setLoading(false));
  }, []);

  function toggleAllergen(a: string) {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      await apiFetch<Profile>("/api/profile", {
        method: "PUT",
        body: JSON.stringify({
          name,
          city,
          address,
          diet,
          allergens,
          default_budget: Number(budget) || 500,
        }),
      });
      setSuccess("Profile updated. Future Genie searches and backend checks will use these settings.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed");
    } finally {
      setSaving(false);
    }
  }

  if (hasToken === false) {
    return (
      <main className="container" style={{ maxWidth: 520 }}>
        <section className="card">
          <h1 style={{ marginTop: 0 }}>Your Profile</h1>
          <p style={{ color: "var(--muted)" }}>Log in to manage your diet, allergens, address and budget.</p>
          <Link href="/login/" className="btn btn-primary">Log in</Link>
        </section>
      </main>
    );
  }

  return (
    <main className="container" style={{ maxWidth: 560 }}>
      <section className="card">
        <h1 style={{ marginTop: 0 }}>Your Profile</h1>
        <p style={{ fontSize: 14, color: "var(--muted)", marginTop: 0 }}>
          Diet and allergen restrictions are locked inside Genie and can be changed only here.
        </p>
        {error && <div className="alert-error">{error}</div>}
        {success && <div className="alert-success">{success}</div>}
        {loading ? (
          <p style={{ color: "var(--muted)" }}>Loading profile...</p>
        ) : (
          <form onSubmit={handleSave}>
            <div className="field">
              <label htmlFor="p-name">Name</label>
              <input id="p-name" className="input" required value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="p-city">City</label>
              <select id="p-city" className="input" value={city} onChange={(e) => setCity(e.target.value)}>
                {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div className="field">
              <label htmlFor="p-address">Delivery address</label>
              <input id="p-address" className="input" required value={address} onChange={(e) => setAddress(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="p-diet">Diet</label>
              <select id="p-diet" className="input" value={diet} onChange={(e) => setDiet(e.target.value)}>
                <option value="veg">Vegetarian</option>
                <option value="jain">Jain</option>
                <option value="eggetarian">Eggetarian</option>
                <option value="nonveg">Non-Vegetarian</option>
              </select>
            </div>
            <div className="field">
              <label>Allergens</label>
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                {ALLERGENS.map((a) => (
                  <label key={a} style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 14, minHeight: 36 }}>
                    <input type="checkbox" checked={allergens.includes(a)} onChange={() => toggleAllergen(a)} />
                    {a.replace("_", " ")}
                  </label>
                ))}
              </div>
            </div>
            <div className="field">
              <label htmlFor="p-budget">Default budget (₹)</label>
              <input id="p-budget" type="number" min={50} className="input tabular" value={budget} onChange={(e) => setBudget(e.target.value)} />
            </div>
            <button type="submit" className="btn btn-primary" disabled={saving} style={{ width: "100%" }}>
              {saving ? "Saving..." : "Save profile"}
            </button>
          </form>
        )}
      </section>
    </main>
  );
}
