const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type Project = {
  id: string;
  name: string;
  food_category: string;
  ambiance: string;
  palette_choice: string;
  status: string;
  progress: Record<string, string>;
  created_at: string;
  updated_at: string;
};

export type Brief = {
  name: string;
  food_category: string;
  ambiance: string;
  palette_choice: string;
  country?: string;
};

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options?.headers || {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  createProject: (brief: Brief) =>
    request<Project>("/api/projects", { method: "POST", body: JSON.stringify(brief) }),
  listProjects: () => request<Project[]>("/api/projects"),
  getProject: (id: string) => request<Project>(`/api/projects/${id}`),
  getDashboard: (id: string) => request<any>(`/api/dashboard/${id}`),
  getMenu: (id: string) => request<any[]>(`/api/projects/${id}/menu`),
  getConcept: (id: string) => request<any>(`/api/projects/${id}/concept`),
  getBrand: (id: string) => request<any>(`/api/projects/${id}/brand`),
  getVisualDirections: (id: string) => request<any[]>(`/api/projects/${id}/visual-directions`),
  selectVisualDirection: (id: string, code: string) =>
    request<any>(`/api/projects/${id}/visual-directions/${code}/select`, { method: "POST" }),
  generateAsset: (id: string, menuItemId: string) =>
    request<any>(`/api/projects/${id}/assets/generate?menu_item_id=${menuItemId}`, { method: "POST" }),
  getComponentOptions: (id: string) => request<any>(`/api/projects/${id}/component-options`),
  swapRecipeComponent: (id: string, itemId: string, slot: string, componentKey: string) =>
    request<any>(`/api/projects/${id}/menu-items/${itemId}/recipe`, {
      method: "PATCH",
      body: JSON.stringify({ slot, component_key: componentKey }),
    }),
  customizeExtras: (id: string, sides: string[], drinks: string[], desserts: string[]) =>
    request<any>(`/api/projects/${id}/menu/customize-extras`, {
      method: "POST",
      body: JSON.stringify({ sides, drinks, desserts }),
    }),
  getPackagingStyleOptions: (id: string) => request<any>(`/api/projects/${id}/packaging-style-options`),
  setItemPackaging: (id: string, itemId: string, packagingStyle: string) =>
    request<any>(`/api/projects/${id}/menu-items/${itemId}/packaging`, {
      method: "PATCH",
      body: JSON.stringify({ packaging_style: packagingStyle }),
    }),
  getThemeOptions: (id: string) => request<any>(`/api/projects/${id}/theme-options`),
  setThemeSelection: (id: string, selections: Record<string, string>) =>
    request<any>(`/api/projects/${id}/theme`, { method: "POST", body: JSON.stringify(selections) }),
  getAssets: (id: string) => request<any[]>(`/api/projects/${id}/assets`),
  deleteAsset: (id: string, assetId: string) =>
    request<any>(`/api/projects/${id}/assets/${assetId}`, { method: "DELETE" }),
  assetFileUrl: (id: string, assetId: string) => `${API_URL}/api/projects/${id}/assets/${assetId}/file`,
  staticUrl: (path: string) => `${API_URL}${path}`,
  getBuilderCategories: (id: string) => request<any>(`/api/projects/${id}/builder/categories`),
  getLogoOptions: (id: string) => request<any[]>(`/api/projects/${id}/logo/options`),
  generateLogo: (id: string) => request<any>(`/api/projects/${id}/logo/generate`, { method: "POST" }),
  selectLogo: (id: string, assetId: string) =>
    request<any>(`/api/projects/${id}/logo/select`, { method: "POST", body: JSON.stringify({ asset_id: assetId }) }),
};
