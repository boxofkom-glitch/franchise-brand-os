"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import dynamic from "next/dynamic";
import { api, type Project } from "@/lib/api";
import type { Agent } from "@/components/AgentTable3D";

const AgentTable3D = dynamic(() => import("@/components/AgentTable3D"), { ssr: false });

function buildAgents(projectId: string): Agent[] {
  return [
    {
      key: "overview",
      icon: "📊",
      name: "Vue d'ensemble",
      tagline: "Statut, budget IA, food cost",
      color: "#E8349E",
      href: `/dashboard/${projectId}?tab=overview`,
    },
    {
      key: "concept",
      icon: "🎯",
      name: "Concept",
      tagline: "Positionnement, cible, promesse",
      color: "#FF6A3D",
      href: `/dashboard/${projectId}?tab=concept`,
    },
    {
      key: "directions",
      icon: "🎨",
      name: "Direction Artistique",
      tagline: "Palette, typographie, univers visuel",
      color: "#C7F000",
      href: `/dashboard/${projectId}?tab=directions`,
    },
    {
      key: "brand",
      icon: "🏷️",
      name: "Marque",
      tagline: "Logo, ton de voix, guidelines",
      color: "#4FD1C5",
      href: `/dashboard/${projectId}?tab=brand`,
    },
    {
      key: "menu",
      icon: "🍱",
      name: "Menu & Recettes",
      tagline: "Carte, coûts, allergènes",
      color: "#F5B700",
      href: `/dashboard/${projectId}?tab=menu`,
    },
    {
      key: "creator",
      icon: "🎮",
      name: "Mode Créateur",
      tagline: "Construis ton plat étape par étape",
      color: "#B14FE8",
      href: `/builder/${projectId}`,
    },
  ];
}

export default function EntrancePage() {
  const router = useRouter();
  const [projects, setProjects] = useState<Project[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .listProjects()
      .then(setProjects)
      .catch((e) => setError(e.message || "Impossible de charger les marques"));
  }, []);

  const featured = projects?.find((p) => p.name === "Urban Crousty") || projects?.[0] || null;

  return (
    <main className="fixed inset-0 bg-neutral-950 text-neutral-100 overflow-hidden">
      {error && (
        <p className="absolute top-3 left-3 z-10 text-red-400 text-xs bg-neutral-950/80 px-3 py-1.5 rounded-lg">{error}</p>
      )}

      {projects === null && !error && (
        <div className="h-full w-full flex items-center justify-center text-neutral-500">Chargement...</div>
      )}

      {projects !== null && !featured && (
        <div className="h-full w-full flex flex-col items-center justify-center gap-4 text-center px-6">
          <p className="text-neutral-400">Aucune marque encore créée.</p>
          <button
            onClick={() => router.push("/create")}
            className="px-6 py-3 rounded-xl bg-lime-400 text-neutral-950 font-bold"
          >
            Créer ma première marque
          </button>
        </div>
      )}

      {featured && (
        <>
          <div className="absolute inset-0">
            <AgentTable3D agents={buildAgents(featured.id)} onSelect={(href) => router.push(href)} />
          </div>
          <button
            onClick={() => router.push("/create")}
            className="absolute top-3 right-3 z-10 px-3 py-1.5 rounded-full bg-lime-400 text-neutral-950 font-bold text-xs hover:opacity-90 shadow-lg"
          >
            + Nouvelle marque
          </button>
        </>
      )}
    </main>
  );
}
