"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

const FOOD_CATEGORIES = [
  { value: "asian_street_food", label: "Riz Crousty (riz + croustillant + sauce)" },
  { value: "burger", label: "Burger / Smash Burger" },
  { value: "kebab", label: "Kebab" },
  { value: "poke", label: "Poke" },
  { value: "pizza", label: "Pizza" },
  { value: "chicken", label: "Poulet frit" },
];

const PALETTES = [
  { value: "urban_lime", label: "Urban Lime", colors: ["#111111", "#C7F000", "#F5EFE2"] },
  { value: "editorial_warm", label: "Editorial Warm", colors: ["#F5EFE2", "#593D2B", "#111111"] },
  { value: "neon_street", label: "Neon Street", colors: ["#111111", "#FF4B2B", "#593D2B"] },
];

export default function WizardPage() {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [name, setName] = useState("");
  const [category, setCategory] = useState("");
  const [ambiance, setAmbiance] = useState("");
  const [palette, setPalette] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const steps = ["Nom de marque", "Cuisine / concept", "Ambiance", "Palette"];
  const canNext =
    (step === 0 && name.trim().length > 0) ||
    (step === 1 && category.length > 0) ||
    (step === 2 && ambiance.trim().length > 0) ||
    (step === 3 && palette.length > 0);

  async function generate() {
    setLoading(true);
    setError("");
    try {
      const project = await api.createProject({
        name,
        food_category: category,
        ambiance,
        palette_choice: palette,
      });
      router.push(`/dashboard/${project.id}`);
    } catch (e: any) {
      setError(e.message || "Une erreur est survenue");
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen bg-neutral-950 text-neutral-100 flex items-center justify-center p-6">
      <div className="w-full max-w-xl">
        <h1 className="text-3xl font-bold tracking-tight mb-1">Franchise Brand OS</h1>
        <p className="text-neutral-400 mb-8">Quatre questions. Une marque de restauration complète.</p>

        <div className="flex gap-2 mb-8">
          {steps.map((s, i) => (
            <div
              key={s}
              className={`h-1 flex-1 rounded-full ${i <= step ? "bg-lime-400" : "bg-neutral-800"}`}
            />
          ))}
        </div>

        {loading ? (
          <div className="py-20 text-center">
            <div className="animate-pulse text-lime-400 text-lg font-medium">
              Génération de ta marque — concept, recherche marché, directions visuelles, carte, recettes, coûts...
            </div>
            <p className="text-neutral-500 mt-2 text-sm">Le pipeline complet tourne côté serveur, généralement quelques secondes.</p>
          </div>
        ) : (
          <div className="space-y-6">
            {step === 0 && (
              <div>
                <label className="block text-sm text-neutral-400 mb-2">Comment s&apos;appelle la marque ?</label>
                <input
                  autoFocus
                  className="w-full bg-neutral-900 border border-neutral-800 rounded-lg px-4 py-3 text-lg outline-none focus:border-lime-400"
                  placeholder="Urban Crousty"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>
            )}

            {step === 1 && (
              <div>
                <label className="block text-sm text-neutral-400 mb-2">Quel type de cuisine ?</label>
                <div className="grid grid-cols-2 gap-2">
                  {FOOD_CATEGORIES.map((c) => (
                    <button
                      key={c.value}
                      onClick={() => setCategory(c.value)}
                      className={`text-left px-4 py-3 rounded-lg border ${
                        category === c.value
                          ? "border-lime-400 bg-lime-400/10"
                          : "border-neutral-800 bg-neutral-900 hover:border-neutral-700"
                      }`}
                    >
                      {c.label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {step === 2 && (
              <div>
                <label className="block text-sm text-neutral-400 mb-2">Ambiance / positionnement</label>
                <textarea
                  autoFocus
                  className="w-full bg-neutral-900 border border-neutral-800 rounded-lg px-4 py-3 outline-none focus:border-lime-400 min-h-[100px]"
                  placeholder="Urbain, affirmé, tactile, premium accessible, pensé pour la livraison"
                  value={ambiance}
                  onChange={(e) => setAmbiance(e.target.value)}
                />
              </div>
            )}

            {step === 3 && (
              <div>
                <label className="block text-sm text-neutral-400 mb-2">Choisis une palette</label>
                <div className="grid grid-cols-1 gap-3">
                  {PALETTES.map((p) => (
                    <button
                      key={p.value}
                      onClick={() => setPalette(p.value)}
                      className={`flex items-center gap-3 px-4 py-3 rounded-lg border ${
                        palette === p.value
                          ? "border-lime-400 bg-lime-400/10"
                          : "border-neutral-800 bg-neutral-900 hover:border-neutral-700"
                      }`}
                    >
                      <div className="flex gap-1">
                        {p.colors.map((c) => (
                          <div key={c} className="w-6 h-6 rounded-full border border-neutral-700" style={{ background: c }} />
                        ))}
                      </div>
                      <span>{p.label}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {error && <p className="text-red-400 text-sm">{error}</p>}

            <div className="flex justify-between pt-4">
              <button
                onClick={() => setStep((s) => Math.max(0, s - 1))}
                disabled={step === 0}
                className="px-4 py-2 rounded-lg text-neutral-400 disabled:opacity-0"
              >
                Retour
              </button>
              {step < 3 ? (
                <button
                  onClick={() => setStep((s) => s + 1)}
                  disabled={!canNext}
                  className="px-6 py-2 rounded-lg bg-lime-400 text-neutral-950 font-semibold disabled:opacity-30"
                >
                  Suivant
                </button>
              ) : (
                <button
                  onClick={generate}
                  disabled={!canNext}
                  className="px-6 py-2 rounded-lg bg-lime-400 text-neutral-950 font-semibold disabled:opacity-30"
                >
                  Générer ma marque
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </main>
  );
}
