"use client";

import { useEffect, useMemo, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api } from "@/lib/api";

const SLOT_LABELS: Record<string, string> = {
  proteins: "Protéine",
  bases: "Base",
  crunch: "Croustillant",
  sauces: "Sauce",
  toppings: "Garniture",
};

const SLOT_ICONS: Record<string, string> = {
  proteins: "🍗",
  bases: "🍚",
  crunch: "✨",
  sauces: "🥫",
  toppings: "🌿",
  packaging: "📦",
  sides: "🍟",
  drinks: "🥤",
  desserts: "🍰",
  logo: "🎨",
};

const THEME_STEP_LABELS: Record<string, string> = {
  ambiance: "Ambiance",
  cadrage: "Cadrage",
  fond: "Fond",
  mise_en_scene: "Mise en scène",
  lumiere: "Lumière",
};

const THEME_STEP_ORDER = ["ambiance", "cadrage", "fond", "mise_en_scene", "lumiere"];

const RECIPE_SLOTS = ["proteins", "bases", "crunch", "sauces", "toppings"];

type Screen =
  | "pick-dish"
  | "proteins"
  | "bases"
  | "crunch"
  | "sauces"
  | "toppings"
  | "packaging"
  | "theme"
  | "sides"
  | "drinks"
  | "desserts"
  | "logo"
  | "recap";

const SCREENS: Screen[] = [
  "pick-dish",
  "proteins",
  "bases",
  "crunch",
  "sauces",
  "toppings",
  "packaging",
  "theme",
  "sides",
  "drinks",
  "desserts",
  "logo",
  "recap",
];

function XPBar({ done, total }: { done: number; total: number }) {
  const pct = total > 0 ? Math.round((done / total) * 100) : 0;
  return (
    <div className="w-full">
      <div className="flex justify-between text-xs text-neutral-500 mb-1">
        <span>Progression</span>
        <span>{pct}%</span>
      </div>
      <div className="h-2 w-full rounded-full bg-neutral-800 overflow-hidden">
        <div
          className="h-full rounded-full bg-gradient-to-r from-fuchsia-500 to-lime-400 transition-all duration-500 ease-out"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

function OptionCard({
  selected,
  onClick,
  title,
  caption,
  imageUrl,
  icon,
  disabled,
}: {
  selected: boolean;
  onClick: () => void;
  title: string;
  caption?: string;
  imageUrl?: string | null;
  icon?: string;
  disabled?: boolean;
}) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={`relative text-left rounded-2xl border-2 p-4 transition-all duration-200 ease-out
        hover:scale-[1.03] active:scale-[0.98] disabled:opacity-50 disabled:hover:scale-100
        ${selected ? "border-fuchsia-400 bg-fuchsia-400/10 shadow-[0_0_24px_rgba(232,52,158,0.35)]" : "border-neutral-800 bg-neutral-900 hover:border-neutral-600"}`}
    >
      {selected && (
        <span className="absolute -top-2 -right-2 w-6 h-6 rounded-full bg-fuchsia-400 text-neutral-950 text-xs font-bold flex items-center justify-center">
          ✓
        </span>
      )}
      {imageUrl ? (
        <img src={imageUrl} alt="" className="w-full aspect-video object-cover rounded-lg mb-3 border border-neutral-800" />
      ) : icon ? (
        <div className="w-full aspect-video rounded-lg mb-3 border border-neutral-800 bg-neutral-950/60 flex items-center justify-center text-4xl">
          {icon}
        </div>
      ) : null}
      <p className="font-semibold text-sm">{title}</p>
      {caption && <p className="text-xs text-neutral-500 mt-1 leading-snug">{caption}</p>}
    </button>
  );
}

export default function BuilderPage() {
  const params = useParams();
  const router = useRouter();
  const projectId = params.projectId as string;

  const [screenIndex, setScreenIndex] = useState(0);
  const [themeSubIndex, setThemeSubIndex] = useState(0);
  const [categories, setCategories] = useState<any>(null);
  const [menu, setMenu] = useState<any[]>([]);
  const [dashboard, setDashboard] = useState<any>(null);
  const [signatureItemId, setSignatureItemId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [themeSelections, setThemeSelections] = useState<Record<string, string>>({});
  const [themeSaving, setThemeSaving] = useState(false);
  const [multi, setMulti] = useState<{ sides: string[]; drinks: string[]; desserts: string[] }>({
    sides: [],
    drinks: [],
    desserts: [],
  });
  const [logoOptions, setLogoOptions] = useState<any[]>([]);
  const [logoGenerating, setLogoGenerating] = useState(false);

  async function loadAll() {
    try {
      const [bc, m, d, lo] = await Promise.all([
        api.getBuilderCategories(projectId),
        api.getMenu(projectId),
        api.getDashboard(projectId),
        api.getLogoOptions(projectId).catch(() => []),
      ]);
      setCategories(bc.categories);
      setMenu(m);
      setDashboard(d);
      setLogoOptions(lo || []);
      const currentExtras: any = { sides: [], drinks: [], desserts: [] };
      for (const cat of m) {
        if (!(cat.category in currentExtras)) continue;
        for (const item of cat.items) {
          const unitLine = item.recipe?.ingredients?.find((i: any) => i.slot === "unit_item");
          if (unitLine) currentExtras[cat.category].push(unitLine.ingredient_name);
        }
      }
      setMulti(currentExtras);
    } catch (e: any) {
      setError(e.message || "Erreur de chargement");
    }
  }

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  const bowls = useMemo(() => menu.find((c: any) => c.category === "bowls")?.items || [], [menu]);
  const signatureItem = useMemo(() => bowls.find((i: any) => i.id === signatureItemId) || null, [bowls, signatureItemId]);

  function currentSlotValue(slot: string): string | null {
    if (!signatureItem?.recipe) return null;
    const line = signatureItem.recipe.ingredients.find((i: any) => i.slot === slot);
    return line ? line.ingredient_name : null;
  }

  function referenceFor(dimension: string, key: string) {
    if (!categories) return null;
    const list = categories[dimension];
    if (!Array.isArray(list)) return null;
    return list.find((e: any) => e.key === key) || null;
  }

  async function refreshSignatureItem() {
    const m = await api.getMenu(projectId);
    setMenu(m);
  }

  async function pickSlot(slot: string, key: string) {
    if (!signatureItemId) return;
    setBusy(true);
    setError("");
    try {
      await api.swapRecipeComponent(projectId, signatureItemId, slot, key);
      await refreshSignatureItem();
      setTimeout(() => goNext(), 350);
    } catch (e: any) {
      setError(e.message || "Erreur");
    } finally {
      setBusy(false);
    }
  }

  async function pickPackaging(key: string) {
    if (!signatureItemId) return;
    setBusy(true);
    setError("");
    try {
      await api.setItemPackaging(projectId, signatureItemId, key);
      await refreshSignatureItem();
      setTimeout(() => goNext(), 350);
    } catch (e: any) {
      setError(e.message || "Erreur");
    } finally {
      setBusy(false);
    }
  }

  function toggleMulti(dim: "sides" | "drinks" | "desserts", key: string) {
    setMulti((prev) => {
      const set = new Set(prev[dim]);
      if (set.has(key)) set.delete(key);
      else set.add(key);
      return { ...prev, [dim]: Array.from(set) };
    });
  }

  async function saveMultiAndAdvance() {
    setBusy(true);
    setError("");
    try {
      await api.customizeExtras(projectId, multi.sides, multi.drinks, multi.desserts);
      goNext();
    } catch (e: any) {
      setError(e.message || "Erreur");
    } finally {
      setBusy(false);
    }
  }

  async function pickThemeOption(step: string, key: string) {
    const next = { ...themeSelections, [step]: key };
    setThemeSelections(next);
    if (themeSubIndex < THEME_STEP_ORDER.length - 1) {
      setTimeout(() => setThemeSubIndex((i) => i + 1), 300);
    } else {
      setThemeSaving(true);
      try {
        await api.setThemeSelection(projectId, next);
        setTimeout(() => goNext(), 300);
      } catch (e: any) {
        setError(e.message || "Erreur");
      } finally {
        setThemeSaving(false);
      }
    }
  }

  async function generateLogoPreview() {
    setLogoGenerating(true);
    setError("");
    try {
      await api.generateLogo(projectId);
      const lo = await api.getLogoOptions(projectId);
      setLogoOptions(lo);
      const d = await api.getDashboard(projectId);
      setDashboard(d);
    } catch (e: any) {
      setError(e.message || "Erreur");
    } finally {
      setLogoGenerating(false);
    }
  }

  async function chooseLogo(assetId: string) {
    setBusy(true);
    try {
      await api.selectLogo(projectId, assetId);
      const d = await api.getDashboard(projectId);
      setDashboard(d);
    } catch (e: any) {
      setError(e.message || "Erreur");
    } finally {
      setBusy(false);
    }
  }

  function goNext() {
    setScreenIndex((i) => Math.min(SCREENS.length - 1, i + 1));
  }
  function goBack() {
    if (SCREENS[screenIndex] === "theme" && themeSubIndex > 0) {
      setThemeSubIndex((i) => i - 1);
      return;
    }
    setScreenIndex((i) => Math.max(0, i - 1));
  }

  const screen = SCREENS[screenIndex];
  const doneCount = [
    signatureItemId,
    currentSlotValue("proteins"),
    currentSlotValue("bases"),
    currentSlotValue("crunch"),
    currentSlotValue("sauces"),
    currentSlotValue("toppings"),
    signatureItem?.packaging_style,
    Object.keys(themeSelections).length === THEME_STEP_ORDER.length ? "done" : null,
    multi.sides.length > 0 ? "done" : null,
    multi.drinks.length > 0 ? "done" : null,
    multi.desserts.length > 0 ? "done" : null,
    dashboard?.project?.logo_asset_id,
  ].filter(Boolean).length;

  if (error && !categories) return <div className="p-10 text-red-400">{error}</div>;
  if (!categories || !dashboard) return <div className="min-h-screen bg-neutral-950 flex items-center justify-center text-neutral-400">Chargement du builder...</div>;

  return (
    <main className="min-h-screen bg-neutral-950 text-neutral-100">
      <header className="border-b border-neutral-800 px-6 md:px-10 py-4 sticky top-0 bg-neutral-950/95 backdrop-blur z-10">
        <div className="flex items-center justify-between mb-3">
          <div>
            <p className="text-xs text-fuchsia-400 font-semibold tracking-wide uppercase">Brand Creator</p>
            <h1 className="text-xl font-bold">{dashboard.project.name}</h1>
          </div>
          <button
            onClick={() => router.push(`/dashboard/${projectId}`)}
            className="text-xs px-3 py-1.5 rounded-full bg-neutral-800 hover:bg-neutral-700 text-neutral-300"
          >
            Quitter le builder
          </button>
        </div>
        <XPBar done={doneCount} total={12} />
      </header>

      <div className="max-w-5xl mx-auto px-6 md:px-10 py-8 md:py-12">
        {error && <p className="text-red-400 text-sm mb-4">{error}</p>}

        {screen === "pick-dish" && (
          <div>
            <h2 className="text-2xl md:text-3xl font-bold mb-1">Quel plat tu personnalises ?</h2>
            <p className="text-neutral-500 mb-6">Choisis ton plat signature — tu vas construire sa recette étape par étape.</p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {bowls.map((item: any) => (
                <OptionCard
                  key={item.id}
                  selected={signatureItemId === item.id}
                  onClick={() => setSignatureItemId(item.id)}
                  title={`${item.name} — ${item.selling_price.toFixed(2)} €`}
                  caption={item.description}
                  icon="🍱"
                />
              ))}
            </div>
            <div className="flex justify-end mt-8">
              <button
                onClick={goNext}
                disabled={!signatureItemId}
                className="px-6 py-3 rounded-xl bg-lime-400 text-neutral-950 font-bold disabled:opacity-30"
              >
                Commencer →
              </button>
            </div>
          </div>
        )}

        {RECIPE_SLOTS.includes(screen) && (
          <div>
            <h2 className="text-2xl md:text-3xl font-bold mb-1">
              {SLOT_ICONS[screen]} Choisis {screen === "proteins" ? "ta" : screen === "bases" ? "ta" : screen === "sauces" ? "ta" : "ton/ta"} {SLOT_LABELS[screen].toLowerCase()}
            </h2>
            <p className="text-neutral-500 mb-6">Pour {signatureItem?.name || "ton plat"} — clique une carte pour valider et avancer.</p>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              {(categories[screen] || []).map((entry: any) => (
                <OptionCard
                  key={entry.key}
                  selected={currentSlotValue(screen) === entry.key}
                  onClick={() => pickSlot(screen, entry.key)}
                  title={entry.name}
                  caption={entry.client_caption}
                  imageUrl={entry.reference_image_url ? api.staticUrl(entry.reference_image_url) : null}
                  icon={SLOT_ICONS[screen]}
                  disabled={busy}
                />
              ))}
            </div>
          </div>
        )}

        {screen === "packaging" && (
          <div>
            <h2 className="text-2xl md:text-3xl font-bold mb-1">📦 Choisis ton packaging</h2>
            <p className="text-neutral-500 mb-6">Comment {signatureItem?.name || "ton plat"} sera présenté en photo.</p>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              {(categories.packaging || [])
                .filter((o: any) => o.applicable_categories.includes("bowls"))
                .map((entry: any) => (
                  <OptionCard
                    key={entry.key}
                    selected={signatureItem?.packaging_style === entry.key}
                    onClick={() => pickPackaging(entry.key)}
                    title={entry.name}
                    caption={entry.client_caption}
                    icon="📦"
                    disabled={busy}
                  />
                ))}
            </div>
          </div>
        )}

        {screen === "theme" && (
          <div>
            {(() => {
              const step = THEME_STEP_ORDER[themeSubIndex];
              const options = categories.theme?.[step] || [];
              return (
                <>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs text-neutral-500">Univers visuel — étape {themeSubIndex + 1}/{THEME_STEP_ORDER.length}</span>
                  </div>
                  <h2 className="text-2xl md:text-3xl font-bold mb-1">🎬 {THEME_STEP_LABELS[step]}</h2>
                  <p className="text-neutral-500 mb-6">Cette sélection s'applique à toutes tes futures photos.</p>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    {options.map((entry: any) => (
                      <OptionCard
                        key={entry.key}
                        selected={themeSelections[step] === entry.key}
                        onClick={() => pickThemeOption(step, entry.key)}
                        title={entry.name}
                        caption={entry.client_caption}
                        icon="🎬"
                        disabled={themeSaving}
                      />
                    ))}
                  </div>
                </>
              );
            })()}
          </div>
        )}

        {(screen === "sides" || screen === "drinks" || screen === "desserts") && (
          <div>
            <h2 className="text-2xl md:text-3xl font-bold mb-1">
              {SLOT_ICONS[screen]} Ajoute des {screen === "sides" ? "sides" : screen === "drinks" ? "boissons" : "desserts"}
            </h2>
            <p className="text-neutral-500 mb-6">Optionnel, sélection multiple — vrai catalogue de marques, tu choisis ce que tu veux vendre.</p>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
              {(categories[screen] || []).map((entry: any) => {
                const isSelected = multi[screen as "sides" | "drinks" | "desserts"].includes(entry.key);
                return (
                  <OptionCard
                    key={entry.key}
                    selected={isSelected}
                    onClick={() => toggleMulti(screen as "sides" | "drinks" | "desserts", entry.key)}
                    title={entry.name}
                    icon={SLOT_ICONS[screen]}
                  />
                );
              })}
            </div>
            <div className="flex justify-end mt-8">
              <button
                onClick={saveMultiAndAdvance}
                disabled={busy}
                className="px-6 py-3 rounded-xl bg-lime-400 text-neutral-950 font-bold disabled:opacity-50"
              >
                {busy ? "Sauvegarde..." : "Suivant →"}
              </button>
            </div>
          </div>
        )}

        {screen === "logo" && (
          <div>
            <h2 className="text-2xl md:text-3xl font-bold mb-1">🎨 Crée ton logo</h2>
            <p className="text-neutral-500 mb-6">
              {dashboard.project.logo_asset_id
                ? "Logo sélectionné."
                : `Jusqu'à 3 aperçus low-cost (${logoOptions.length}/3 générés).`}
            </p>
            {!dashboard.project.logo_asset_id && (
              <button
                onClick={generateLogoPreview}
                disabled={logoGenerating || logoOptions.length >= 3}
                className="mb-6 px-5 py-2.5 rounded-xl bg-fuchsia-500 text-white font-bold disabled:opacity-40"
              >
                {logoGenerating ? "Génération..." : "Générer un aperçu logo"}
              </button>
            )}
            {logoOptions.length > 0 && (
              <div className="grid grid-cols-3 gap-4 mb-8">
                {logoOptions.map((l: any) => (
                  <OptionCard
                    key={l.id}
                    selected={dashboard.project.logo_asset_id === l.id}
                    onClick={() => chooseLogo(l.id)}
                    title=""
                    imageUrl={api.assetFileUrl(projectId, l.id)}
                    disabled={!!dashboard.project.logo_asset_id || busy}
                  />
                ))}
              </div>
            )}
            <div className="flex justify-end">
              <button onClick={goNext} className="px-6 py-3 rounded-xl bg-neutral-800 hover:bg-neutral-700 font-semibold text-sm">
                {dashboard.project.logo_asset_id ? "Suivant →" : "Passer pour l'instant →"}
              </button>
            </div>
          </div>
        )}

        {screen === "recap" && (
          <div>
            <h2 className="text-3xl md:text-4xl font-bold mb-2">🏆 Ta marque est prête</h2>
            <p className="text-neutral-500 mb-8">Récap de ta création — retourne au dashboard pour générer les visuels finaux.</p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="rounded-2xl border border-neutral-800 p-5 space-y-3">
                <p className="text-xs text-fuchsia-400 font-semibold uppercase tracking-wide">Plat signature</p>
                <p className="font-bold text-lg">{signatureItem?.name}</p>
                {RECIPE_SLOTS.map((slot) => {
                  const val = currentSlotValue(slot);
                  return val ? (
                    <div key={slot} className="flex justify-between text-sm">
                      <span className="text-neutral-500">{SLOT_LABELS[slot]}</span>
                      <span>{val.replace(/_/g, " ")}</span>
                    </div>
                  ) : null;
                })}
                {signatureItem?.packaging_style && (
                  <div className="flex justify-between text-sm">
                    <span className="text-neutral-500">Packaging</span>
                    <span>{referenceFor("packaging", signatureItem.packaging_style)?.name || signatureItem.packaging_style}</span>
                  </div>
                )}
              </div>
              <div className="rounded-2xl border border-neutral-800 p-5 space-y-3">
                <p className="text-xs text-fuchsia-400 font-semibold uppercase tracking-wide">Univers & extras</p>
                {THEME_STEP_ORDER.map((step) =>
                  themeSelections[step] ? (
                    <div key={step} className="flex justify-between text-sm">
                      <span className="text-neutral-500">{THEME_STEP_LABELS[step]}</span>
                      <span>{referenceFor("theme", themeSelections[step])?.name || themeSelections[step]}</span>
                    </div>
                  ) : null
                )}
                <div className="flex justify-between text-sm">
                  <span className="text-neutral-500">Sides</span>
                  <span>{multi.sides.length}</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-neutral-500">Boissons</span>
                  <span>{multi.drinks.length}</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-neutral-500">Desserts</span>
                  <span>{multi.desserts.length}</span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-neutral-500">Logo</span>
                  <span>{dashboard.project.logo_asset_id ? "✓ choisi" : "non choisi"}</span>
                </div>
              </div>
            </div>
            <div className="flex justify-end mt-8">
              <button
                onClick={() => router.push(`/dashboard/${projectId}`)}
                className="px-6 py-3 rounded-xl bg-lime-400 text-neutral-950 font-bold"
              >
                Aller au dashboard →
              </button>
            </div>
          </div>
        )}

        {screen !== "recap" && (
          <div className="flex justify-between mt-10 pt-6 border-t border-neutral-900">
            <button
              onClick={goBack}
              disabled={screenIndex === 0 && themeSubIndex === 0}
              className="px-4 py-2 rounded-lg text-neutral-400 hover:text-neutral-200 disabled:opacity-0"
            >
              ← Retour
            </button>
            {(screen === "packaging" || screen === "theme" || RECIPE_SLOTS.includes(screen)) && (
              <button onClick={goNext} className="px-4 py-2 rounded-lg text-neutral-500 hover:text-neutral-300 text-sm">
                Passer →
              </button>
            )}
          </div>
        )}
      </div>
    </main>
  );
}
