"use client";

import { useEffect, useRef, useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";

const SLOT_LABELS: Record<string, string> = {
  proteins: "Protéine",
  bases: "Base",
  crunch: "Croustillant",
  sauces: "Sauce",
  toppings: "Garniture",
  unit_item: "Produit",
};

function StatusPill({ status }: { status: string }) {
  const color =
    status === "completed" || status === "OK" || status === "PASS"
      ? "bg-lime-400/20 text-lime-300"
      : status === "blocked" || status === "REJECT" || status === "failed" || status === "BLOCKED"
      ? "bg-red-500/20 text-red-300"
      : status === "WARN"
      ? "bg-amber-500/20 text-amber-300"
      : "bg-neutral-700/40 text-neutral-300";
  return <span className={`text-xs px-2 py-1 rounded-full font-medium ${color}`}>{status}</span>;
}

const TAB_LABELS: Record<string, string> = {
  overview: "Vue d'ensemble",
  concept: "Concept",
  directions: "Directions",
  brand: "Marque",
  menu: "Carte",
};

const VALID_TABS = ["overview", "concept", "directions", "brand", "menu"] as const;

export default function DashboardPage() {
  const params = useParams();
  const router = useRouter();
  const searchParams = useSearchParams();
  const projectId = params.projectId as string;
  const requestedTab = searchParams.get("tab");
  const initialTab = (VALID_TABS as readonly string[]).includes(requestedTab || "") ? (requestedTab as (typeof VALID_TABS)[number]) : "overview";

  const [dashboard, setDashboard] = useState<any>(null);
  const [menu, setMenu] = useState<any[]>([]);
  const [concept, setConcept] = useState<any>(null);
  const [brand, setBrand] = useState<any>(null);
  const [directions, setDirections] = useState<any[]>([]);
  const [componentOptions, setComponentOptions] = useState<any>(null);
  const [packagingOptions, setPackagingOptions] = useState<any[]>([]);
  const [themeFunnel, setThemeFunnel] = useState<any>(null);
  const [themeSelections, setThemeSelections] = useState<Record<string, string>>({});
  const [themeSaving, setThemeSaving] = useState(false);
  const [showThemePicker, setShowThemePicker] = useState(false);
  const [tab, setTab] = useState<"overview" | "concept" | "menu" | "brand" | "directions">(initialTab as any);
  const [error, setError] = useState("");
  const [editingItem, setEditingItem] = useState<string | null>(null);
  const [extras, setExtras] = useState<{ sides: string[]; drinks: string[]; desserts: string[] }>({
    sides: [],
    drinks: [],
    desserts: [],
  });
  const [extrasSaving, setExtrasSaving] = useState(false);
  const [showExtrasPicker, setShowExtrasPicker] = useState(false);
  const [assets, setAssets] = useState<any[]>([]);
  const [batchGenerating, setBatchGenerating] = useState(false);
  const [batchProgress, setBatchProgress] = useState({ done: 0, total: 0 });
  const cancelRequested = useRef(false);
  const [showGenerateConfirm, setShowGenerateConfirm] = useState(false);
  const [genChoices, setGenChoices] = useState<Record<string, "replace" | "delete" | "keep">>({});
  const [builderCategories, setBuilderCategories] = useState<any>(null);
  const [logoOptions, setLogoOptions] = useState<any[]>([]);
  const [logoGenerating, setLogoGenerating] = useState(false);

  function currentExtrasFromMenu(menuData: any[]) {
    const result: any = { sides: [], drinks: [], desserts: [] };
    for (const cat of menuData) {
      if (!(cat.category in result)) continue;
      for (const item of cat.items) {
        const unitLine = item.recipe?.ingredients?.find((i: any) => i.slot === "unit_item");
        if (unitLine) result[cat.category].push(unitLine.ingredient_name);
      }
    }
    return result;
  }

  async function load() {
    try {
      const [d, m, c, b, v, co, po, tf, as, bc, lo] = await Promise.all([
        api.getDashboard(projectId),
        api.getMenu(projectId),
        api.getConcept(projectId).catch(() => null),
        api.getBrand(projectId).catch(() => null),
        api.getVisualDirections(projectId).catch(() => []),
        api.getComponentOptions(projectId).catch(() => null),
        api.getPackagingStyleOptions(projectId).catch(() => ({ options: [] })),
        api.getThemeOptions(projectId).catch(() => null),
        api.getAssets(projectId).catch(() => []),
        api.getBuilderCategories(projectId).catch(() => null),
        api.getLogoOptions(projectId).catch(() => []),
      ]);
      setDashboard(d);
      setMenu(m);
      setConcept(c);
      setBrand(b);
      setDirections(v);
      setComponentOptions(co);
      setExtras(currentExtrasFromMenu(m));
      setPackagingOptions(po.options || []);
      setThemeFunnel(tf?.funnel || null);
      setAssets(as);
      setBuilderCategories(bc?.categories || null);
      setLogoOptions(lo || []);
    } catch (e: any) {
      setError(e.message);
    }
  }

  async function handlePackagingChange(itemId: string, packagingStyle: string) {
    try {
      await api.setItemPackaging(projectId, itemId, packagingStyle);
      load();
    } catch (e: any) {
      alert(e.message);
    }
  }

  async function saveTheme() {
    setThemeSaving(true);
    try {
      await api.setThemeSelection(projectId, themeSelections);
      await load();
      setShowThemePicker(false);
    } catch (e: any) {
      alert(e.message);
    } finally {
      setThemeSaving(false);
    }
  }

  function itemAssetsFor(itemId: string) {
    return assets.filter((a) => a.menu_item_id === itemId && a.asset_type === "food_packshot");
  }

  function itemsMissingAnImage() {
    const missing: any[] = [];
    for (const cat of menu) {
      if (cat.category === "drinks") continue; // drinks aren't photographed individually
      for (const item of cat.items) {
        const hasValidImage = itemAssetsFor(item.id).some((a) => a.status === "generated" || a.status === "approved");
        if (!hasValidImage) missing.push(item);
      }
    }
    return missing;
  }

  function openGenerateConfirm() {
    const missing = itemsMissingAnImage();
    if (missing.length === 0) return;
    const defaults: Record<string, "replace" | "delete" | "keep"> = {};
    for (const item of missing) defaults[item.id] = "replace";
    setGenChoices(defaults);
    setShowGenerateConfirm(true);
  }

  async function runGeneration() {
    const missing = itemsMissingAnImage();
    const toProcess = missing.filter((item) => genChoices[item.id] !== "keep");
    setShowGenerateConfirm(false);
    if (toProcess.length === 0) return;

    cancelRequested.current = false;
    setBatchGenerating(true);
    setBatchProgress({ done: 0, total: toProcess.length });

    for (let i = 0; i < toProcess.length; i++) {
      if (cancelRequested.current) break;
      const item = toProcess[i];
      const choice = genChoices[item.id];
      try {
        if (choice === "delete") {
          for (const a of itemAssetsFor(item.id)) await api.deleteAsset(projectId, a.id);
        } else {
          await api.generateAsset(projectId, item.id);
        }
      } catch (e: any) {
        alert(`Arrêté après ${i}/${toProcess.length} — ${e.message}`);
        break;
      }
      // progressive refresh: newly generated images appear right away,
      // not only once the whole batch finishes.
      const freshAssets = await api.getAssets(projectId).catch(() => assets);
      setAssets(freshAssets);
      setBatchProgress({ done: i + 1, total: toProcess.length });
    }
    await load();
    setBatchGenerating(false);
  }

  function cancelGeneration() {
    cancelRequested.current = true;
  }

  function toggleExtra(category: "sides" | "drinks" | "desserts", key: string) {
    setExtras((prev) => {
      const set = new Set(prev[category]);
      if (set.has(key)) set.delete(key);
      else set.add(key);
      return { ...prev, [category]: Array.from(set) };
    });
  }

  async function saveExtras() {
    setExtrasSaving(true);
    try {
      await api.customizeExtras(projectId, extras.sides, extras.drinks, extras.desserts);
      await load();
      setShowExtrasPicker(false);
    } catch (e: any) {
      alert(e.message);
    } finally {
      setExtrasSaving(false);
    }
  }

  useEffect(() => {
    load();
  }, [projectId]);

  async function handleSwap(itemId: string, slot: string, componentKey: string) {
    try {
      await api.swapRecipeComponent(projectId, itemId, slot, componentKey);
      load();
    } catch (e: any) {
      alert(e.message);
    }
  }

  async function generateLogoPreview() {
    setLogoGenerating(true);
    try {
      await api.generateLogo(projectId);
      await load();
    } catch (e: any) {
      alert(e.message);
    } finally {
      setLogoGenerating(false);
    }
  }

  async function chooseLogo(assetId: string) {
    try {
      await api.selectLogo(projectId, assetId);
      await load();
    } catch (e: any) {
      alert(e.message);
    }
  }

  function referenceFor(dimension: string, key: string): { client_caption: string; reference_image_url: string | null } | null {
    if (!builderCategories) return null;
    const list = builderCategories[dimension];
    if (!Array.isArray(list)) return null;
    return list.find((e: any) => e.key === key) || null;
  }

  if (error) return <div className="p-10 text-red-400">{error}</div>;
  if (!dashboard) return <div className="p-10 text-neutral-400">Chargement...</div>;

  const p = dashboard.project;

  return (
    <main className="min-h-screen bg-neutral-950 text-neutral-100">
      <header className="border-b border-neutral-800 px-8 py-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">{p.name}</h1>
          <p className="text-neutral-500 text-sm">{p.food_category.replace("_", " ")} · {p.status}</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => router.push(`/builder/${projectId}`)}
            className="px-4 py-2 rounded-full bg-gradient-to-r from-fuchsia-500 to-lime-400 text-neutral-950 font-bold text-sm hover:opacity-90"
          >
            🎮 Mode Créateur
          </button>
          <StatusPill status={p.status} />
        </div>
      </header>

      <nav className="px-8 py-3 border-b border-neutral-800 flex gap-4 text-sm">
        {(["overview", "concept", "directions", "brand", "menu"] as const).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-3 py-1.5 rounded-full ${
              tab === t ? "bg-lime-400 text-neutral-950 font-semibold" : "text-neutral-400 hover:text-neutral-100"
            }`}
          >
            {TAB_LABELS[t]}
          </button>
        ))}
      </nav>

      <div className="p-8">
        {tab === "overview" && (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <Metric label="Concept" value={dashboard.concept_ready ? "✓" : "—"} />
            <Metric label="Produits carte" value={String(dashboard.menu_items_count)} />
            <Metric label="Recettes" value={String(dashboard.recipes_count)} />
            <Metric
              label="Food cost moyen"
              value={dashboard.average_food_cost != null ? `${Math.round(dashboard.average_food_cost * 100)}%` : "—"}
              warn={!dashboard.food_cost_max_ok}
            />
            <Metric label="Visuels" value={String(dashboard.visuals_count)} />
            <Metric label="Seuil food cost" value={dashboard.food_cost_max_ok ? "PASS" : "BLOCKED"} warn={!dashboard.food_cost_max_ok} />
            <Metric
              label="Budget IA dépensé"
              value={`${dashboard.ai_spend_usd?.toFixed(2)}$ / ${dashboard.ai_spend_cap_usd?.toFixed(2)}$`}
              warn={dashboard.ai_spend_usd >= dashboard.ai_spend_cap_usd}
            />

            {dashboard.rejected_recipes?.length > 0 && (
              <div className="col-span-full bg-red-500/10 border border-red-500/30 rounded-xl p-4">
                <p className="font-semibold text-red-300 mb-2">
                  {dashboard.rejected_recipes.length} produit(s) dépassent le plafond de 30% de food cost — export bloqué tant que ce n'est pas corrigé
                </p>
                <ul className="text-sm text-red-200 space-y-1">
                  {dashboard.rejected_recipes.map((r: any) => (
                    <li key={r.menu_item}>
                      {r.menu_item} — {Math.round(r.ratio * 100)}%
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="col-span-full mt-4">
              <h3 className="text-sm text-neutral-500 mb-2">Journal du pipeline</h3>
              <div className="space-y-1">
                {dashboard.workflow_runs.map((r: any, i: number) => (
                  <div key={i} className="flex items-center gap-3 text-sm py-1 border-b border-neutral-900">
                    <StatusPill status={r.status} />
                    <span className="text-neutral-300">{r.step}</span>
                    <span className="text-neutral-600 text-xs ml-auto">{new Date(r.created_at).toLocaleTimeString()}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {tab === "concept" && concept && (
          <div className="max-w-2xl space-y-4">
            <Field label="Positionnement" value={concept.positioning} />
            <Field label="Cible" value={concept.target_audience} />
            <Field label="Promesse" value={concept.promise} />
            <Field label="Différenciation" value={concept.differentiation} />
            <Field label="Ton de marque" value={concept.brand_tone} />
            {concept.market_research && (
              <div>
                <h3 className="text-sm text-neutral-500 mb-1">Fiabilité de la recherche marché</h3>
                <p className="text-neutral-300 text-sm">
                  {concept.market_research.confidence} — {concept.market_research.confidence === "unverified"
                    ? "aucune source de recherche live configurée ; signal catégorie uniquement."
                    : "basé sur des références publiques réellement récupérées."}
                </p>
              </div>
            )}
          </div>
        )}

        {tab === "directions" && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {directions.map((d) => (
              <div
                key={d.code}
                className={`rounded-xl border p-4 ${d.selected ? "border-lime-400" : "border-neutral-800"}`}
              >
                <div className="flex items-center justify-between mb-2">
                  <h3 className="font-semibold">{d.code}. {d.name}</h3>
                  {d.selected && <span className="text-xs text-lime-300">SÉLECTIONNÉE</span>}
                </div>
                <p className="text-sm text-neutral-400 mb-3">{d.description}</p>
                <div className="flex gap-1 mb-3">
                  {Object.values(d.palette || {}).map((c: any) => (
                    <div key={c} className="w-6 h-6 rounded-full border border-neutral-700" style={{ background: c }} />
                  ))}
                </div>
                <p className="text-xs text-neutral-500">score moyen : {d.trend_score?.average}</p>
                {!d.selected && (
                  <button
                    onClick={async () => {
                      await api.selectVisualDirection(projectId, d.code);
                      load();
                    }}
                    className="mt-3 text-xs px-3 py-1.5 rounded-full bg-neutral-800 hover:bg-neutral-700"
                  >
                    Choisir cette direction
                  </button>
                )}
              </div>
            ))}

            {directions.some((d) => d.selected) && (
              <div className="col-span-full mt-4 rounded-xl border border-neutral-800 p-4">
                <div className="flex items-center justify-between mb-3">
                  <div>
                    <h3 className="font-semibold">Logo de marque</h3>
                    <p className="text-xs text-neutral-500 mt-1">
                      {dashboard.project.logo_asset_id
                        ? "Logo sélectionné — utilisé comme référence pour tous les futurs visuels."
                        : `Génère jusqu'à 3 aperçus low-cost, puis choisis celui qui te plaît (${logoOptions.length}/3 générés).`}
                    </p>
                  </div>
                  {!dashboard.project.logo_asset_id && (
                    <button
                      onClick={generateLogoPreview}
                      disabled={logoGenerating || logoOptions.length >= 3}
                      className="shrink-0 px-4 py-2 rounded-lg bg-lime-400 text-neutral-950 font-semibold text-sm disabled:opacity-40"
                    >
                      {logoGenerating ? "Génération..." : "Générer un aperçu logo"}
                    </button>
                  )}
                </div>
                {logoOptions.length > 0 && (
                  <div className="grid grid-cols-3 gap-3">
                    {logoOptions.map((l: any) => (
                      <button
                        key={l.id}
                        onClick={() => chooseLogo(l.id)}
                        disabled={!!dashboard.project.logo_asset_id}
                        className={`rounded-lg overflow-hidden border-2 ${
                          dashboard.project.logo_asset_id === l.id ? "border-lime-400" : "border-neutral-800 hover:border-neutral-600"
                        } disabled:cursor-default`}
                      >
                        <img src={api.assetFileUrl(projectId, l.id)} alt="Logo preview" className="w-full aspect-square object-contain bg-neutral-900" />
                        {dashboard.project.logo_asset_id === l.id && (
                          <p className="text-xs text-lime-300 py-1">✓ Sélectionné</p>
                        )}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {tab === "brand" && brand && (
          <div className="max-w-2xl space-y-4">
            <Field label="Concept du logo" value={brand.logo_concept} />
            <Field label="Justification du nom" value={brand.naming_rationale} />
            <Field label="Voix & ton" value={JSON.stringify(brand.voice_and_tone, null, 2)} mono />
            <Field label="Règles graphiques" value={JSON.stringify(brand.guidelines, null, 2)} mono />
          </div>
        )}

        {tab === "menu" && (
          <div className="space-y-8">
            <div className="rounded-xl border border-lime-400/40 bg-lime-400/5 p-4">
              <div className="flex items-center justify-between gap-4">
                <div>
                  <h3 className="font-semibold">Générer les visuels</h3>
                  <p className="text-xs text-neutral-500 mt-1">
                    {itemsMissingAnImage().length > 0
                      ? `${itemsMissingAnImage().length} produit(s) sans visuel valide (nouveau ou marqué à regénérer).`
                      : "Tous les produits ont un visuel."}
                  </p>
                </div>
                {batchGenerating ? (
                  <button
                    onClick={cancelGeneration}
                    className="shrink-0 px-4 py-2 rounded-lg bg-red-500/20 text-red-300 font-semibold text-sm border border-red-500/40"
                  >
                    Annuler ({batchProgress.done}/{batchProgress.total} terminé)
                  </button>
                ) : (
                  <button
                    onClick={openGenerateConfirm}
                    disabled={itemsMissingAnImage().length === 0}
                    className="shrink-0 px-4 py-2 rounded-lg bg-lime-400 text-neutral-950 font-semibold text-sm disabled:opacity-40"
                  >
                    {`Générer tout (${itemsMissingAnImage().length})`}
                  </button>
                )}
              </div>

              {showGenerateConfirm && (
                <div className="mt-4 pt-4 border-t border-lime-400/20 space-y-2">
                  <p className="text-xs text-neutral-400 mb-2">
                    Pour chaque produit, choisis quoi faire avant de lancer la génération :
                  </p>
                  {itemsMissingAnImage().map((item) => {
                    const hadPrevious = itemAssetsFor(item.id).length > 0;
                    return (
                      <div key={item.id} className="flex items-center justify-between gap-3 text-xs bg-neutral-900 rounded-lg px-3 py-2">
                        <span className="text-neutral-300">{item.name}</span>
                        <div className="flex gap-1 shrink-0">
                          {hadPrevious && (
                            <button
                              onClick={() => setGenChoices((p) => ({ ...p, [item.id]: "keep" }))}
                              className={`px-2 py-1 rounded ${genChoices[item.id] === "keep" ? "bg-neutral-600 text-white" : "bg-neutral-800 text-neutral-400"}`}
                            >
                              Garder
                            </button>
                          )}
                          <button
                            onClick={() => setGenChoices((p) => ({ ...p, [item.id]: "replace" }))}
                            className={`px-2 py-1 rounded ${genChoices[item.id] === "replace" ? "bg-lime-400 text-neutral-950" : "bg-neutral-800 text-neutral-400"}`}
                          >
                            {hadPrevious ? "Remplacer" : "Générer"}
                          </button>
                          {hadPrevious && (
                            <button
                              onClick={() => setGenChoices((p) => ({ ...p, [item.id]: "delete" }))}
                              className={`px-2 py-1 rounded ${genChoices[item.id] === "delete" ? "bg-red-500/70 text-white" : "bg-neutral-800 text-neutral-400"}`}
                            >
                              Supprimer
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                  <div className="flex gap-2 pt-2">
                    <button
                      onClick={runGeneration}
                      className="px-4 py-2 rounded-lg bg-lime-400 text-neutral-950 font-semibold text-sm"
                    >
                      Confirmer
                    </button>
                    <button
                      onClick={() => setShowGenerateConfirm(false)}
                      className="px-4 py-2 rounded-lg bg-neutral-800 text-neutral-300 text-sm"
                    >
                      Annuler
                    </button>
                  </div>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-neutral-800 p-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-semibold">Thème des photos</h3>
                  <p className="text-xs text-neutral-500 mt-1">
                    Affine l'ambiance des visuels par menus déroulants — plus c'est précis, plus les photos te ressembleront.
                  </p>
                </div>
                <button
                  onClick={() => setShowThemePicker((s) => !s)}
                  className="text-xs px-3 py-1.5 rounded-full bg-neutral-800 hover:bg-neutral-700"
                >
                  {showThemePicker ? "Fermer" : "Choisir le thème"}
                </button>
              </div>

              {showThemePicker && themeFunnel && (
                <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-3">
                  {Object.entries(themeFunnel).map(([step, options]: [string, any]) => (
                    <div key={step}>
                      <label className="block text-xs text-neutral-500 mb-1 capitalize">{step.replace(/_/g, " ")}</label>
                      <select
                        value={themeSelections[step] || ""}
                        onChange={(e) => setThemeSelections((prev) => ({ ...prev, [step]: e.target.value }))}
                        className="w-full bg-neutral-900 border border-neutral-800 rounded-lg px-3 py-2 text-sm"
                      >
                        <option value="">— non précisé —</option>
                        {options.map((o: any) => (
                          <option key={o.key} value={o.key}>
                            {o.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  ))}
                  <button
                    onClick={saveTheme}
                    disabled={themeSaving}
                    className="col-span-full px-4 py-2 rounded-lg bg-lime-400 text-neutral-950 font-semibold text-sm disabled:opacity-50"
                  >
                    {themeSaving ? "Validation..." : "Valider le thème"}
                  </button>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-neutral-800 p-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-semibold">Sides, boissons & desserts</h3>
                  <p className="text-xs text-neutral-500 mt-1">
                    Choisis ce que tu veux sur la carte parmi le vrai catalogue — rien n'est décidé à ta place.
                  </p>
                </div>
                <button
                  onClick={() => setShowExtrasPicker((s) => !s)}
                  className="text-xs px-3 py-1.5 rounded-full bg-neutral-800 hover:bg-neutral-700"
                >
                  {showExtrasPicker ? "Fermer" : "Personnaliser"}
                </button>
              </div>

              {showExtrasPicker && componentOptions && (
                <div className="mt-4 space-y-5">
                  {(["sides", "drinks", "desserts"] as const).map((cat) => (
                    <div key={cat}>
                      <h4 className="text-sm text-neutral-400 mb-2 capitalize">{cat}</h4>
                      <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
                        {componentOptions.universal_catalogs[cat].map((o: any) => (
                          <label
                            key={o.component_key}
                            className={`flex items-center gap-2 text-xs px-3 py-2 rounded-lg border cursor-pointer ${
                              extras[cat].includes(o.component_key)
                                ? "border-lime-400 bg-lime-400/10"
                                : "border-neutral-800 bg-neutral-900"
                            }`}
                          >
                            <input
                              type="checkbox"
                              checked={extras[cat].includes(o.component_key)}
                              onChange={() => toggleExtra(cat, o.component_key)}
                              className="accent-lime-400"
                            />
                            {o.name}
                          </label>
                        ))}
                      </div>
                    </div>
                  ))}
                  <button
                    onClick={saveExtras}
                    disabled={extrasSaving}
                    className="px-4 py-2 rounded-lg bg-lime-400 text-neutral-950 font-semibold text-sm disabled:opacity-50"
                  >
                    {extrasSaving ? "Validation..." : "Valider la carte"}
                  </button>
                </div>
              )}
            </div>

            {menu.map((cat: any) => (
              <div key={cat.category}>
                <h3 className="text-lg font-semibold capitalize mb-3">{cat.category}</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {cat.items.map((item: any) => (
                    <div key={item.id} className="rounded-xl border border-neutral-800 p-4">
                      {cat.category !== "drinks" && (() => {
                        const itemAssets = itemAssetsFor(item.id);
                        const validAsset = itemAssets.find((a) => a.status === "generated" || a.status === "approved");
                        const stale = itemAssets.find((a) => a.status === "regenerating");
                        return (
                          <div className="mb-3 aspect-square rounded-lg bg-neutral-900 overflow-hidden flex items-center justify-center relative">
                            {validAsset ? (
                              <img
                                src={api.assetFileUrl(projectId, validAsset.id)}
                                alt={item.name}
                                className="w-full h-full object-cover"
                              />
                            ) : (
                              <span className="text-neutral-600 text-xs px-2 text-center">
                                {stale ? "Visuel à regénérer" : "Pas encore de visuel"}
                              </span>
                            )}
                          </div>
                        );
                      })()}
                      <div className="flex justify-between items-start">
                        <h4 className="font-medium">{item.name}</h4>
                        <span className="text-neutral-400 text-sm">{item.selling_price.toFixed(2)} €</span>
                      </div>
                      <p className="text-sm text-neutral-500 mt-1">{item.description}</p>
                      {item.recipe && (
                        <div className="mt-3 flex items-center gap-2 text-xs">
                          <StatusPill status={item.recipe.food_cost_status} />
                          <span className="text-neutral-400">
                            food cost {Math.round((item.recipe.food_cost_ratio || 0) * 100)}% · coût {item.recipe.recipe_cost?.toFixed(2)} €
                          </span>
                        </div>
                      )}
                      {item.recipe?.allergens?.length > 0 && (
                        <p className="text-xs text-neutral-600 mt-1">Allergènes : {item.recipe.allergens.join(", ")}</p>
                      )}

                      {cat.category !== "drinks" && packagingOptions.length > 0 && (
                        <div className="mt-3">
                          <label className="block text-xs text-neutral-500 mb-1">Packaging pour la photo</label>
                          <select
                            value={item.packaging_style || ""}
                            onChange={(e) => handlePackagingChange(item.id, e.target.value)}
                            className="w-full bg-neutral-900 border border-neutral-800 rounded-lg px-2 py-1.5 text-xs"
                          >
                            <option value="">— non choisi —</option>
                            {packagingOptions
                              .filter((o: any) => o.applicable_categories.includes(cat.category))
                              .map((o: any) => (
                                <option key={o.component_key} value={o.component_key}>
                                  {o.name}
                                </option>
                              ))}
                          </select>
                          {item.packaging_style && referenceFor("packaging", item.packaging_style) && (
                            <p className="text-xs text-neutral-500 mt-1">
                              {referenceFor("packaging", item.packaging_style)!.client_caption}
                            </p>
                          )}
                        </div>
                      )}

                      <div className="mt-3 flex gap-2">
                        <button
                          onClick={() => setEditingItem(editingItem === item.id ? null : item.id)}
                          className="text-xs px-3 py-1.5 rounded-full bg-neutral-800 hover:bg-neutral-700"
                        >
                          {editingItem === item.id ? "Fermer" : "Modifier la recette"}
                        </button>
                        <button
                          onClick={async () => {
                            try {
                              await api.generateAsset(projectId, item.id);
                              load();
                            } catch (e: any) {
                              alert(e.message);
                            }
                          }}
                          className="text-xs px-3 py-1.5 rounded-full bg-neutral-800 hover:bg-neutral-700"
                        >
                          Générer le visuel
                        </button>
                      </div>

                      {editingItem === item.id && item.recipe && componentOptions && (
                        <div className="mt-3 pt-3 border-t border-neutral-800 space-y-2">
                          <p className="text-xs text-neutral-500 mb-1">
                            Choisis chaque composant dans la liste — pas besoin de taper, le coût se recalcule automatiquement.
                          </p>
                          {item.recipe.ingredients.map((line: any) => {
                            const choices: string[] =
                              componentOptions.category_library[line.slot] ||
                              (line.slot === "unit_item"
                                ? [
                                    ...componentOptions.universal_catalogs.sides.map((o: any) => o.component_key),
                                    ...componentOptions.universal_catalogs.drinks.map((o: any) => o.component_key),
                                  ]
                                : [line.ingredient_name]);
                            const currentRef = referenceFor(line.slot, line.ingredient_name);
                            return (
                              <div key={line.slot} className="flex items-start gap-2">
                                <span className="text-xs text-neutral-500 w-24 shrink-0 pt-1.5">{SLOT_LABELS[line.slot] || line.slot}</span>
                                <div className="flex-1">
                                  <div className="flex items-center gap-2">
                                    {currentRef?.reference_image_url && (
                                      <img
                                        src={api.staticUrl(currentRef.reference_image_url)}
                                        alt=""
                                        className="w-8 h-8 rounded object-cover border border-neutral-800 shrink-0"
                                      />
                                    )}
                                    <select
                                      value={line.ingredient_name}
                                      onChange={(e) => handleSwap(item.id, line.slot, e.target.value)}
                                      className="flex-1 bg-neutral-900 border border-neutral-800 rounded-lg px-2 py-1 text-xs"
                                    >
                                      {choices.map((c) => (
                                        <option key={c} value={c}>
                                          {c.replace(/_/g, " ")}
                                        </option>
                                      ))}
                                    </select>
                                  </div>
                                  {currentRef?.client_caption && (
                                    <p className="text-xs text-neutral-600 mt-1">{currentRef.client_caption}</p>
                                  )}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </main>
  );
}

function Metric({ label, value, warn }: { label: string; value: string; warn?: boolean }) {
  return (
    <div className={`rounded-xl border p-4 ${warn ? "border-red-500/40 bg-red-500/5" : "border-neutral-800"}`}>
      <p className="text-neutral-500 text-xs mb-1">{label}</p>
      <p className={`text-2xl font-bold ${warn ? "text-red-300" : "text-neutral-100"}`}>{value}</p>
    </div>
  );
}

function Field({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div>
      <h3 className="text-sm text-neutral-500 mb-1">{label}</h3>
      <p className={`text-neutral-200 whitespace-pre-wrap ${mono ? "font-mono text-xs bg-neutral-900 p-3 rounded-lg" : ""}`}>{value}</p>
    </div>
  );
}
