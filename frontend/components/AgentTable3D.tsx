"use client";

import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Html, OrbitControls, Text, useGLTF, useTexture } from "@react-three/drei";
import { Bloom, EffectComposer, Noise, Vignette } from "@react-three/postprocessing";
import { clone as cloneSkeleton } from "three/examples/jsm/utils/SkeletonUtils.js";
import * as THREE from "three";

export type Agent = {
  key: string;
  icon: string;
  name: string;
  tagline: string;
  color: string;
  href: string;
};

// Rotates `bone` (in place, local quaternion) so that its local `axis`
// points at world-space `targetWorldDir`, computed from the bone's CURRENT
// world orientation — proper vector math instead of guessed Euler angles.
// Repeated angle-guessing on these bones kept producing wrong results
// (arms swinging sideways, then behind the back) because Mixamo bones have
// an arbitrary non-axis-aligned local "roll" baked into their bind
// rotation — a plain .rotation.z / rotateZ() has no reliable relationship
// to "up/down" in world space. This is frame-independent of that roll.
function pointBoneAt(bone: THREE.Object3D, axis: THREE.Vector3, targetWorldDir: THREE.Vector3) {
  const worldQuat = new THREE.Quaternion();
  bone.getWorldQuaternion(worldQuat);
  const currentWorldDir = axis.clone().applyQuaternion(worldQuat).normalize();
  const correction = new THREE.Quaternion().setFromUnitVectors(currentWorldDir, targetWorldDir.clone().normalize());
  const newWorldQuat = correction.multiply(worldQuat);
  const parentWorldQuat = new THREE.Quaternion();
  bone.parent!.getWorldQuaternion(parentWorldQuat);
  bone.quaternion.copy(parentWorldQuat.invert().multiply(newWorldQuat));
}

const DOWN = new THREE.Vector3(0, -1, 0);
// Empirically probed (console-logged each local axis's world direction in
// the T-pose bind): local +Y is the axis that points "along the arm" —
// horizontal in T-pose, exactly as expected. Local ±X turned out to be the
// bone's roll axis (already vertical in bind pose, which is why the first
// attempt using it as the "along arm" axis silently did nothing — the
// correction was already near-identity).
const BONE_AXIS = new THREE.Vector3(0, 1, 0);

// Real rigged human character sourced from Mixamo (explicit user login,
// 2026-08-25 — "Claire" base, downloaded as FBX T-pose, converted to GLB via
// FBX2glTF) — see frontend/public/models/office_avatar.glb. Real face/hair/
// clothing textures, no sci-fi armor. No animation clip is used: every pose
// (resting stance, raised arm on hover) is driven directly by overriding
// these named bones' rotation each frame — full manual control, nothing to
// fight against.
function Avatar({ hovered, facingAngle }: { hovered: boolean; facingAngle: number }) {
  const { scene } = useGLTF("/models/office_avatar.glb");
  const cloned = useMemo(() => cloneSkeleton(scene), [scene]);
  const rightArm = useRef<THREE.Object3D | null>(null);
  const rightForeArm = useRef<THREE.Object3D | null>(null);
  const leftArm = useRef<THREE.Object3D | null>(null);
  const armLift = useRef(0);
  // "Raise the hand" means reach toward the table CENTER, not a fixed world
  // direction — every seat faces a different way around the table, so this
  // has to be derived per-seat from facingAngle (explicit user correction,
  // 2026-08-25). facingAngle already rotates the character to face center
  // (see Scene below), so the same forward vector, tilted upward, is the
  // "raise toward center" target.
  const raisedDir = useMemo(() => {
    const forward = new THREE.Vector3(Math.sin(facingAngle), 0, Math.cos(facingAngle));
    return new THREE.Vector3(forward.x * 0.7, 0.65, forward.z * 0.7).normalize();
  }, [facingAngle]);

  useEffect(() => {
    const bone = (suffix: string) =>
      cloned.getObjectByName(`mixamorig:${suffix}`) || cloned.getObjectByName(`mixamorig${suffix}`) || null;
    rightArm.current = bone("RightArm");
    rightForeArm.current = bone("RightForeArm");
    leftArm.current = bone("LeftArm");

    cloned.updateMatrixWorld(true);
    // Set the permanent resting pose once — arms hanging straight down —
    // using the world-space solver above, on both sides.
    if (leftArm.current) pointBoneAt(leftArm.current, BONE_AXIS, DOWN);
    if (rightArm.current) pointBoneAt(rightArm.current, BONE_AXIS, DOWN);
    cloned.updateMatrixWorld(true);

    cloned.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
      }
    });
  }, [cloned]);

  useFrame((_, delta) => {
    const target = hovered ? 1 : 0;
    armLift.current += (target - armLift.current) * Math.min(1, delta * 6);
    const t = armLift.current;
    // Right arm swings from hanging-down to raised-out-and-up on hover;
    // left arm and the rest of the body stay at their resting pose (set
    // once above) — nothing here needs to touch them every frame anymore.
    if (rightArm.current) {
      cloned.updateMatrixWorld(true);
      const dir = new THREE.Vector3().lerpVectors(DOWN, raisedDir, t).normalize();
      pointBoneAt(rightArm.current, BONE_AXIS, dir);
    }
    if (rightForeArm.current) {
      rightForeArm.current.rotation.set(0, 0, 0);
      rightForeArm.current.rotateY(THREE.MathUtils.lerp(0, -1.2, t));
    }
  });

  return <primitive object={cloned} scale={1.05} />;
}
useGLTF.preload("/models/office_avatar.glb");

function AgentSeat({
  agent,
  position,
  facingAngle,
  onSelect,
}: {
  agent: Agent;
  position: [number, number, number];
  facingAngle: number;
  onSelect: (href: string) => void;
}) {
  const outer = useRef<THREE.Group>(null);
  const [hovered, setHovered] = useState(false);

  return (
    <group
      ref={outer}
      position={position}
      rotation={[0, facingAngle, 0]}
      onPointerOver={(e) => {
        e.stopPropagation();
        setHovered(true);
        document.body.style.cursor = "pointer";
      }}
      onPointerOut={(e) => {
        e.stopPropagation();
        setHovered(false);
        document.body.style.cursor = "auto";
      }}
      onClick={(e) => {
        e.stopPropagation();
        onSelect(agent.href);
      }}
    >
      <group position={[0, 0, 0]}>
        <Avatar hovered={hovered} facingAngle={facingAngle} />
      </group>

      {/* prop on the table, matching this agent's specialty */}
      <group position={[0, 0.63, 1.15]} scale={hovered ? 1.15 : 1}>
        <AgentProp agentKey={agent.key} color={agent.color} />
      </group>

      {/* soft ground glow, keeps per-agent color identity */}
      <mesh position={[0, 0.01, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[0.55, 32]} />
        <meshBasicMaterial color={agent.color} transparent opacity={hovered ? 0.32 : 0.14} />
      </mesh>

      <Html position={[0, -0.15, 0]} center distanceFactor={9} occlude={false} pointerEvents="none">
        <div
          className={`select-none text-center transition-all duration-150 ${hovered ? "opacity-100 scale-105" : "opacity-90 scale-100"}`}
        >
          <div
            className="px-2.5 py-1 rounded-lg text-xs font-bold whitespace-nowrap"
            style={{ background: hovered ? agent.color : "rgba(10,10,10,0.8)", color: hovered ? "#0A0A0A" : "#F7F3EC" }}
          >
            {agent.icon} {agent.name}
          </div>
          {hovered && <div className="text-[10px] text-neutral-300 mt-1 max-w-[140px] mx-auto">{agent.tagline}</div>}
        </div>
      </Html>
    </group>
  );
}

// A small prop on the table in front of each seat, matching that agent's
// specialty (explicit user request, 2026-08-25: "sur la table des
// accessoire en lien avec leurs compétence") — built from primitives, no
// external assets needed.
function AgentProp({ agentKey, color }: { agentKey: string; color: string }) {
  switch (agentKey) {
    case "overview": // laptop with a little bar-chart on the screen — flipped
      // 180° so the screen faces the character, not the table center
      // (explicit user report, 2026-08-26: it was showing its back).
      return (
        <group rotation={[0, Math.PI, 0]}>
          <mesh position={[0, 0, 0]} rotation={[0, 0, 0]}>
            <boxGeometry args={[0.32, 0.02, 0.22]} />
            <meshStandardMaterial color="#2a2a2e" roughness={0.4} metalness={0.3} />
          </mesh>
          <group position={[0, 0.01, -0.1]} rotation={[-0.35, 0, 0]}>
            <mesh position={[0, 0.11, 0]}>
              <boxGeometry args={[0.32, 0.22, 0.015]} />
              <meshStandardMaterial color="#1c1c1e" roughness={0.5} />
            </mesh>
            {[0, 1, 2].map((i) => (
              <mesh key={i} position={[-0.08 + i * 0.08, 0.05 + i * 0.015, 0.01]}>
                <boxGeometry args={[0.05, 0.06 + i * 0.03, 0.005]} />
                <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.6} />
              </mesh>
            ))}
          </group>
        </group>
      );
    case "concept": // dartboard on a stand
      return (
        <group position={[0, 0.16, 0]}>
          <mesh position={[0, -0.16, 0]}>
            <cylinderGeometry args={[0.02, 0.02, 0.32, 8]} />
            <meshStandardMaterial color="#3a3a3e" roughness={0.6} />
          </mesh>
          {[0.15, 0.11, 0.075, 0.04].map((r, i) => (
            <mesh key={i} position={[0, 0, 0.001 * i]} rotation={[Math.PI / 2, 0, 0]}>
              <cylinderGeometry args={[r, r, 0.015, 24]} />
              <meshStandardMaterial color={i % 2 === 0 ? "#c94f4f" : DG_CREAM} roughness={0.7} />
            </mesh>
          ))}
        </group>
      );
    case "directions": // palette + brush
      return (
        <group>
          <mesh rotation={[Math.PI / 2, 0, 0.3]}>
            <cylinderGeometry args={[0.14, 0.14, 0.015, 24]} />
            <meshStandardMaterial color="#caa876" roughness={0.6} />
          </mesh>
          {[
            ["#E8349E", 0.05, 0.03],
            ["#FF6A3D", -0.02, 0.06],
            ["#C7F000", -0.07, -0.02],
            ["#4FD1C5", 0.03, -0.06],
          ].map(([c, x, z], i) => (
            <mesh key={i} position={[Number(x), 0.012, Number(z)]}>
              <sphereGeometry args={[0.02, 8, 8]} />
              <meshStandardMaterial color={c as string} roughness={0.4} />
            </mesh>
          ))}
          <mesh position={[0.16, 0.02, 0.12]} rotation={[0, 0, 0.9]}>
            <cylinderGeometry args={[0.008, 0.008, 0.24, 8]} />
            <meshStandardMaterial color="#8a5a2e" roughness={0.7} />
          </mesh>
        </group>
      );
    case "brand": // binder + hanging tag
      return (
        <group>
          <mesh position={[0, 0.04, 0]}>
            <boxGeometry args={[0.22, 0.08, 0.28]} />
            <meshStandardMaterial color="#1c1c1e" roughness={0.6} />
          </mesh>
          <mesh position={[0, 0.085, 0.02]}>
            <boxGeometry args={[0.16, 0.005, 0.16]} />
            <meshStandardMaterial color={DG_CREAM} roughness={0.7} />
          </mesh>
          <mesh position={[0.16, 0.09, -0.1]} rotation={[Math.PI / 2, 0, Math.PI / 4]}>
            <boxGeometry args={[0.09, 0.09, 0.006]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.3} roughness={0.5} />
          </mesh>
        </group>
      );
    case "menu": // bowl with a few "food" pieces
      return (
        <group>
          <mesh position={[0, 0.03, 0]}>
            <sphereGeometry args={[0.15, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2.2]} />
            <meshStandardMaterial color="#e8e0d0" roughness={0.5} side={2} />
          </mesh>
          {[
            ["#e0a94a", 0.03, 0.02],
            ["#8fae4a", -0.04, 0.03],
            ["#c9573f", 0.01, -0.04],
          ].map(([c, x, z], i) => (
            <mesh key={i} position={[Number(x), 0.09, Number(z)]}>
              <sphereGeometry args={[0.03, 10, 10]} />
              <meshStandardMaterial color={c as string} roughness={0.6} />
            </mesh>
          ))}
        </group>
      );
    case "creator": // game controller
      return (
        <group rotation={[-Math.PI / 2, 0, 0]}>
          <mesh>
            <boxGeometry args={[0.32, 0.14, 0.06]} />
            <meshStandardMaterial color="#2a2a2e" roughness={0.4} />
          </mesh>
          <mesh position={[-0.09, 0, 0.035]}>
            <cylinderGeometry args={[0.035, 0.035, 0.02, 16]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.4} roughness={0.5} />
          </mesh>
          <mesh position={[0.09, 0, 0.035]}>
            <cylinderGeometry args={[0.035, 0.035, 0.02, 16]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.4} roughness={0.5} />
          </mesh>
        </group>
      );
    default:
      return null;
  }
}

// DG Resto office palette — warm cream + black, matching the real logo
// (explicit user asset, 2026-08-25) instead of the previous neon-void look.
const DG_CREAM = "#F7F3EC";
const DG_BLACK = "#141210";
const DG_ACCENT = "#E8349E";

const LOGO_ASPECT = 208 / 261;
const LOGO_HEIGHT = 1.6;
const LOGO_X = 0; // centered on the back wall, clear of the window and the
// bar counter (both of which used to visually collide with it — explicit
// user report, 2026-08-26).
const LOGO_Y = 2.25;

// Real logo, properly framed with a wood-tone border, two warm sconce
// lights, and a small decor shelf underneath — not just a bare plane
// (explicit user request, 2026-08-26: "encadré le logo... mettre de la déco").
function LogoDisplay() {
  const texture = useTexture("/dg-resto-logo.png");
  const w = LOGO_HEIGHT * LOGO_ASPECT;
  return (
    <group position={[LOGO_X, LOGO_Y, -ROOM_HALF]}>
      {/* frame */}
      <mesh position={[0, 0, 0.02]}>
        <planeGeometry args={[w + 0.3, LOGO_HEIGHT + 0.3]} />
        <meshStandardMaterial color="#3a2e22" roughness={0.4} metalness={0.15} />
      </mesh>
      <mesh position={[0, 0, 0.03]}>
        <planeGeometry args={[w + 0.14, LOGO_HEIGHT + 0.14]} />
        <meshStandardMaterial color={DG_BLACK} roughness={0.5} />
      </mesh>
      <mesh position={[0, 0, 0.04]}>
        <planeGeometry args={[w, LOGO_HEIGHT]} />
        <meshBasicMaterial map={texture} transparent toneMapped={false} />
      </mesh>

      {/* sconce lights flanking the sign */}
      {[-1, 1].map((side) => (
        <group key={side} position={[side * (w / 2 + 0.55), 0.1, 0.15]}>
          <mesh>
            <boxGeometry args={[0.1, 0.22, 0.1]} />
            <meshStandardMaterial color="#161616" roughness={0.4} metalness={0.5} />
          </mesh>
          <mesh position={[0, -0.14, 0.02]}>
            <sphereGeometry args={[0.05, 12, 12]} />
            <meshStandardMaterial color="#ffd9a0" emissive="#ffd9a0" emissiveIntensity={1.4} toneMapped={false} />
          </mesh>
          <pointLight position={[0, -0.14, 0.1]} color="#ffcf8a" intensity={0.5} distance={2} />
        </group>
      ))}

      {/* small decor shelf below the sign */}
      <mesh position={[0, -(LOGO_HEIGHT / 2 + 0.35), 0.15]}>
        <boxGeometry args={[w + 0.1, 0.05, 0.22]} />
        <meshStandardMaterial color="#3a2e22" roughness={0.4} metalness={0.15} />
      </mesh>
      {[
        [-w / 2 + 0.25, "#2a5c3f", 0.22],
        [0, "#8a2e2e", 0.28],
        [w / 2 - 0.25, "#c99a4a", 0.2],
      ].map(([x, c, h], i) => (
        <mesh key={i} position={[Number(x), -(LOGO_HEIGHT / 2 + 0.35) + Number(h) / 2 + 0.03, 0.15]}>
          <cylinderGeometry args={[0.06, 0.07, Number(h), 12]} />
          <meshStandardMaterial color={c as string} roughness={0.3} metalness={0.2} />
        </mesh>
      ))}
    </group>
  );
}

function Bookshelf() {
  return (
    <group position={[-ROOM_HALF + 0.25, 0, -1.5]} rotation={[0, Math.PI / 2, 0]}>
      <mesh position={[0, 1.1, 0]}>
        <boxGeometry args={[1.8, 2.2, 0.35]} />
        <meshStandardMaterial color="#3a2e22" roughness={0.7} />
      </mesh>
      {[0.4, 0.9, 1.4, 1.9].map((y, i) => (
        <group key={i} position={[0, y, 0.2]}>
          {Array.from({ length: 4 }).map((_, j) => (
            <mesh key={j} position={[-0.65 + j * 0.42, 0, 0]}>
              <boxGeometry args={[0.12, 0.36, 0.06]} />
              <meshStandardMaterial color={j % 2 === 0 ? DG_CREAM : DG_ACCENT} roughness={0.6} />
            </mesh>
          ))}
        </group>
      ))}
    </group>
  );
}

function Plant() {
  return (
    <group position={[ROOM_HALF - 0.35, 0, -1.5]}>
      <mesh position={[0, 0.3, 0]}>
        <cylinderGeometry args={[0.28, 0.22, 0.6, 16]} />
        <meshStandardMaterial color="#1c1c1e" roughness={0.6} />
      </mesh>
      {[0, 1, 2, 3, 4].map((i) => (
        <mesh key={i} position={[Math.sin(i) * 0.13, 0.85 + i * 0.1, Math.cos(i) * 0.13]} rotation={[0.3, i, 0.2]}>
          <coneGeometry args={[0.15, 0.75, 8]} />
          <meshStandardMaterial color="#2f5233" roughness={0.8} />
        </mesh>
      ))}
    </group>
  );
}

// "Fier d'être Montois" — the client's real bar, reference photos supplied
// 2026-08-25: teal walls, mustard accent band, black grid drop-ceiling with
// downlights, grey stone floor, red neon window signage. Room shrunk and
// walls lowered per explicit request so the camera can't tilt up and see
// over/behind them (see OrbitControls maxPolarAngle/maxDistance below,
// tuned to match).
const BAR_TEAL = "#164a4a";
const BAR_MUSTARD = "#d99a2e";
const BAR_CEILING = "#0c0c0e";
const BAR_FLOOR = "#6b6b70";
const WALL_H = 3.6; // total wall height, floor to ceiling
const ROOM_HALF = 5.6;

function RecessedLights({ z }: { z: number }) {
  const xs = [-4, -1.3, 1.3, 4];
  return (
    <>
      {xs.map((x) => (
        <mesh key={x} position={[x, WALL_H - 0.02, z]} rotation={[Math.PI / 2, 0, 0]}>
          <circleGeometry args={[0.12, 16]} />
          <meshStandardMaterial color="#fff4d8" emissive="#fff4d8" emissiveIntensity={1.2} toneMapped={false} />
        </mesh>
      ))}
    </>
  );
}

function NeonSign() {
  return (
    <group position={[-3.6, 2.3, -ROOM_HALF + 0.05]}>
      <Text fontSize={0.34} color="#ff1e3a" anchorX="center" anchorY="middle" letterSpacing={0.05}>
        KICK OFF
        <meshBasicMaterial color="#ff1e3a" toneMapped={false} />
      </Text>
      <pointLight color="#ff1e3a" intensity={0.8} distance={3} />
    </group>
  );
}

// Mounted on the RIGHT SIDE wall now, not the back wall — it used to
// overlap the bar counter's footprint there (explicit user report,
// 2026-08-26). rotation faces it inward, matching that wall's own facing.
function WallTV({ position }: { position: [number, number, number] }) {
  return (
    <group position={position} rotation={[0, -Math.PI / 2, 0]}>
      <mesh>
        <boxGeometry args={[1.3, 0.75, 0.06]} />
        <meshStandardMaterial color="#0a0a0a" roughness={0.4} />
      </mesh>
      <mesh position={[0, 0, 0.031]}>
        <planeGeometry args={[1.18, 0.64]} />
        <meshStandardMaterial color="#2d6a2d" emissive="#3d8a3d" emissiveIntensity={0.5} toneMapped={false} />
      </mesh>
    </group>
  );
}

function BarCounter() {
  return (
    <group position={[4.1, 0, -ROOM_HALF + 0.9]}>
      <mesh position={[0, 0.55, 0]}>
        <boxGeometry args={[2.8, 1.1, 0.7]} />
        <meshStandardMaterial color="#151515" roughness={0.5} />
      </mesh>
      <mesh position={[0, 1.12, 0]}>
        <boxGeometry args={[2.9, 0.05, 0.75]} />
        <meshStandardMaterial color="#3a2e22" roughness={0.3} metalness={0.2} />
      </mesh>
      {/* back shelving */}
      <mesh position={[0, 1.6, -0.5]}>
        <boxGeometry args={[2.7, 1.4, 0.15]} />
        <meshStandardMaterial color="#0f0f10" roughness={0.6} />
      </mesh>
      {[0.9, 1.4, 1.9].map((y, i) => (
        <group key={i}>
          {Array.from({ length: 5 }).map((_, j) => (
            <mesh key={j} position={[-1.05 + j * 0.5, y, -0.48]}>
              <cylinderGeometry args={[0.05, 0.06, 0.32, 8]} />
              <meshStandardMaterial color={j % 2 === 0 ? "#2a5c3f" : "#5c2a2a"} roughness={0.2} metalness={0.3} />
            </mesh>
          ))}
        </group>
      ))}
    </group>
  );
}

function Office() {
  return (
    <group>
      {/* floor — grey stone tile */}
      <mesh position={[0, -0.02, 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[ROOM_HALF * 2, ROOM_HALF * 2]} />
        <meshStandardMaterial color={BAR_FLOOR} roughness={0.55} metalness={0.1} />
      </mesh>
      {/* black grid drop-ceiling with downlights ("poutres") */}
      <mesh position={[0, WALL_H, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <planeGeometry args={[ROOM_HALF * 2, ROOM_HALF * 2]} />
        <meshStandardMaterial color={BAR_CEILING} roughness={0.8} />
      </mesh>
      <RecessedLights z={-2} />
      <RecessedLights z={1.5} />

      {/* back wall — teal with a mustard band under the ceiling */}
      <mesh position={[0, WALL_H / 2, -ROOM_HALF]}>
        <planeGeometry args={[ROOM_HALF * 2, WALL_H]} />
        <meshStandardMaterial color={BAR_TEAL} roughness={0.85} />
      </mesh>
      <mesh position={[0, WALL_H - 0.3, -ROOM_HALF + 0.01]}>
        <planeGeometry args={[ROOM_HALF * 2, 0.5]} />
        <meshStandardMaterial color={BAR_MUSTARD} roughness={0.8} />
      </mesh>
      {/* side walls */}
      <mesh position={[-ROOM_HALF, WALL_H / 2, 0]} rotation={[0, Math.PI / 2, 0]}>
        <planeGeometry args={[ROOM_HALF * 2, WALL_H]} />
        <meshStandardMaterial color={BAR_TEAL} roughness={0.85} />
      </mesh>
      <mesh position={[-ROOM_HALF + 0.01, WALL_H - 0.3, 0]} rotation={[0, Math.PI / 2, 0]}>
        <planeGeometry args={[ROOM_HALF * 2, 0.5]} />
        <meshStandardMaterial color={BAR_MUSTARD} roughness={0.8} />
      </mesh>
      <mesh position={[ROOM_HALF, WALL_H / 2, 0]} rotation={[0, -Math.PI / 2, 0]}>
        <planeGeometry args={[ROOM_HALF * 2, WALL_H]} />
        <meshStandardMaterial color={BAR_TEAL} roughness={0.85} />
      </mesh>
      <mesh position={[ROOM_HALF - 0.01, WALL_H - 0.3, 0]} rotation={[0, -Math.PI / 2, 0]}>
        <planeGeometry args={[ROOM_HALF * 2, 0.5]} />
        <meshStandardMaterial color={BAR_MUSTARD} roughness={0.8} />
      </mesh>

      {/* DG RESTO wall sign — real logo, framed, client-supplied */}
      <Suspense fallback={null}>
        <LogoDisplay />
      </Suspense>

      {/* window with red neon signage, matching the real bar's windows */}
      <mesh position={[-3.6, 2.3, -ROOM_HALF + 0.02]}>
        <planeGeometry args={[2.6, 2.2]} />
        <meshStandardMaterial color="#4a3a1a" emissive="#8a6a2a" emissiveIntensity={0.25} roughness={0.6} />
      </mesh>
      <Suspense fallback={null}>
        <NeonSign />
      </Suspense>

      <WallTV position={[ROOM_HALF - 0.05, 2.2, -3.6]} />

      <BarCounter />
      <Bookshelf />
      <Plant />
    </group>
  );
}

function Scene({ agents, onSelect }: { agents: Agent[]; onSelect: (href: string) => void }) {
  const positions = useMemo(() => {
    const radius = 3.4;
    return agents.map((_, i) => {
      const angle = (i / agents.length) * Math.PI * 2;
      const facing = angle + Math.PI;
      return {
        pos: [Math.sin(angle) * radius, 0, Math.cos(angle) * radius] as [number, number, number],
        facing,
      };
    });
  }, [agents]);

  return (
    <>
      <ambientLight intensity={0.4} />
      <directionalLight position={[5, 8, 4]} intensity={0.9} color="#F7F3EC" castShadow />
      <pointLight position={[0, 3.5, 0]} intensity={0.6} color="#E8349E" distance={13} />
      <pointLight position={[0, 4, -6]} intensity={0.8} color="#FF6A3D" distance={10} />

      <Office />

      {/* table — real wood-tone meeting table with a thin brand-accent rim,
          not the flat magenta disc it used to be (explicit user request,
          2026-08-25: "une vraie table de réunion") */}
      <mesh position={[0, 0.55, 0]}>
        <cylinderGeometry args={[2.6, 2.7, 0.12, 56]} />
        <meshStandardMaterial color="#4a3527" roughness={0.3} metalness={0.15} />
      </mesh>
      <mesh position={[0, 0.615, 0]}>
        <cylinderGeometry args={[2.58, 2.58, 0.015, 56]} />
        <meshStandardMaterial color="#5c4330" roughness={0.2} metalness={0.1} />
      </mesh>
      <mesh position={[0, 0.618, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[2.58, 0.015, 8, 56]} />
        <meshStandardMaterial color={DG_ACCENT} emissive={DG_ACCENT} emissiveIntensity={0.6} roughness={0.4} />
      </mesh>
      {/* pedestal — was a thin column that read as "floating" (explicit user
          report, 2026-08-25); a wider flared foot grounds it visibly,
          matching the real bar's black metal table bases */}
      <mesh position={[0, 0.28, 0]}>
        <cylinderGeometry args={[0.09, 0.13, 0.5, 16]} />
        <meshStandardMaterial color="#161616" roughness={0.4} metalness={0.5} />
      </mesh>
      <mesh position={[0, 0.035, 0]}>
        <cylinderGeometry args={[0.55, 0.62, 0.07, 24]} />
        <meshStandardMaterial color="#161616" roughness={0.4} metalness={0.5} />
      </mesh>

      <Suspense fallback={null}>
        {agents.map((agent, i) => (
          <AgentSeat key={agent.key} agent={agent} position={positions[i].pos} facingAngle={positions[i].facing} onSelect={onSelect} />
        ))}
      </Suspense>

      <OrbitControls
        enablePan={false}
        minDistance={5.5}
        maxDistance={8.5}
        minPolarAngle={Math.PI / 5}
        maxPolarAngle={Math.PI / 2.3}
        minAzimuthAngle={-Math.PI / 2.3}
        maxAzimuthAngle={Math.PI / 2.3}
        autoRotate
        autoRotateSpeed={0.4}
        target={[0, 1, 0]}
      />

      <EffectComposer>
        <Bloom intensity={0.55} luminanceThreshold={0.25} luminanceSmoothing={0.9} mipmapBlur />
        <Vignette eskil={false} offset={0.15} darkness={0.9} />
        <Noise opacity={0.02} />
      </EffectComposer>
    </>
  );
}

export default function AgentTable3D({ agents, onSelect }: { agents: Agent[]; onSelect: (href: string) => void }) {
  return (
    <Canvas camera={{ position: [0, 3.4, 6.8], fov: 50 }} dpr={[1, 1.5]} shadows>
      <color attach="background" args={["#0A0A0A"]} />
      <fog attach="fog" args={["#0A0A0A", 11, 22]} />
      <Scene agents={agents} onSelect={onSelect} />
    </Canvas>
  );
}
