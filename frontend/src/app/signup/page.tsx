"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { apiFetch, setToken } from "@/lib/api";

const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"];
const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

export default function SignupPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [address, setAddress] = useState("");
  const [diet, setDiet] = useState("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [budget, setBudget] = useState("500");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  function toggleAllergen(a: string) {
    setAllergens((prev) =>
      prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]
    );
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const data = await apiFetch<{ token: string }>("/api/auth/signup", {
        method: "POST",
        body: JSON.stringify({
          name,
          email,
          password,
          city,
          address,
          diet,
          allergens,
          default_budget: Number(budget) || 500,
        }),
      });
      setToken(data.token);
      router.push("/genie/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Signup failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="container" style={{ maxWidth: 540 }}>
      <section className="card">
        <h1 style={{ marginTop: 0 }}>Create your Twiggy account</h1>
        {error && <div className="alert-error">{error}</div>}
        <form onSubmit={handleSubmit}>
          <div className="field">
            <label htmlFor="name">Name</label>
            <input id="name" className="input" required value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="email">Email</label>
            <input id="email" type="email" className="input" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="password">Password (min 6 characters)</label>
            <input id="password" type="password" className="input" minLength={6} required value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="city">City</label>
            <select id="city" className="input" value={city} onChange={(e) => setCity(e.target.value)}>
              {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="address">Delivery address</label>
            <input id="address" className="input" required value={address} onChange={(e) => setAddress(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="diet">Diet preference</label>
            <select id="diet" className="input" value={diet} onChange={(e) => setDiet(e.target.value)}>
              <option value="veg">Vegetarian</option>
              <option value="jain">Jain</option>
              <option value="eggetarian">Eggetarian</option>
              <option value="nonveg">Non-Vegetarian</option>
            </select>
          </div>
          <div className="field">
            <label>Allergens</label>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {ALLERGENS.map((a) => (
                <label key={a} style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: 14 }}>
                  <input type="checkbox" checked={allergens.includes(a)} onChange={() => toggleAllergen(a)} />
                  {a.replace("_", " ")}
                </label>
              ))}
            </div>
          </div>
          <div className="field">
            <label htmlFor="budget">Default budget (₹)</label>
            <input id="budget" type="number" min={50} className="input" value={budget} onChange={(e) => setBudget(e.target.value)} />
          </div>
          <button type="submit" className="btn btn-primary" disabled={loading} style={{ width: "100%" }}>
            {loading ? "Creating account..." : "Sign up"}
          </button>
        </form>
        <p style={{ fontSize: 14, color: "var(--muted)", marginBottom: 0 }}>
          Already have an account? <Link href="/login/" style={{ textDecoration: "underline" }}>Log in</Link>
        </p>
      </section>
    </main>
  );
}
