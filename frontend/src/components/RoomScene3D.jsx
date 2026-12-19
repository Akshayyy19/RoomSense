import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useThree } from "@react-three/fiber";
import { Grid, Html, Line, OrbitControls } from "@react-three/drei";
import * as THREE from "three";

function CameraRig({ cameraPreset, room }) {
  const { camera } = useThree();
  const controlsRef = useRef();

  useEffect(() => {
    const maxDim = Math.max(room.length, room.width, 3.5);
    if (cameraPreset === "top") {
      camera.position.set(0, maxDim * 1.45, 0.01);
    } else if (cameraPreset === "front") {
      camera.position.set(0, room.height * 0.75, maxDim * 1.18);
    } else {
      camera.position.set(maxDim * 0.95, maxDim * 0.9, maxDim * 1.05);
    }
    if (controlsRef.current) {
      controlsRef.current.target.set(0, 0.6, 0);
      controlsRef.current.update();
    }
  }, [cameraPreset, room.length, room.width, room.height, camera]);

  return null;
}

function PointCloudOverlay({ pointCloudData }) {
  const geometry = useMemo(() => {
    if (!pointCloudData?.points?.length) return null;
    const pts = pointCloudData.points;
    const positions = new Float32Array(pts.length * 3);
    const colors = new Float32Array(pts.length * 3);
    for (let i = 0; i < pts.length; i++) {
      const [x, y, z, r, g, b] = pts[i];
      positions[i * 3] = x;
      positions[i * 3 + 1] = y;
      positions[i * 3 + 2] = z;
      colors[i * 3] = r;
      colors[i * 3 + 1] = g;
      colors[i * 3 + 2] = b;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    geo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
    return geo;
  }, [pointCloudData]);

  if (!geometry) return null;

  return (
    <points geometry={geometry}>
      <pointsMaterial size={0.045} vertexColors transparent opacity={0.82} />
    </points>
  );
}

function FurnitureMesh({
  item,
  shapeType,
  isSelected,
  isFlagged,
  showClearance,
  clearanceFront,
  onSelect,
  onDragStart,
}) {
  const w = item.width;
  const h = item.height;
  const d = item.depth;
  const baseColor = item.color_hex || "#64748b";

  const renderShape = () => {
    switch (shapeType) {
      case "fridge":
        return (
          <group>
            <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
              <boxGeometry args={[w, h, d]} />
              <meshStandardMaterial color={baseColor} metalness={0.35} roughness={0.35} />
            </mesh>
            {/* Door seam & handles on +Z front */}
            <mesh position={[0, h * 0.62, d / 2 + 0.01]}>
              <boxGeometry args={[w * 0.94, 0.015, 0.01]} />
              <meshStandardMaterial color="#334155" />
            </mesh>
            <mesh position={[-w * 0.34, h * 0.72, d / 2 + 0.025]}>
              <boxGeometry args={[0.025, h * 0.25, 0.025]} />
              <meshStandardMaterial color="#e2e8f0" metalness={0.6} />
            </mesh>
            <mesh position={[-w * 0.34, h * 0.32, d / 2 + 0.025]}>
              <boxGeometry args={[0.025, h * 0.22, 0.025]} />
              <meshStandardMaterial color="#e2e8f0" metalness={0.6} />
            </mesh>
          </group>
        );
      case "stove":
        return (
          <group>
            <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
              <boxGeometry args={[w, h, d]} />
              <meshStandardMaterial color={baseColor} metalness={0.3} roughness={0.45} />
            </mesh>
            {/* Oven glass front */}
            <mesh position={[0, h * 0.44, d / 2 + 0.01]}>
              <boxGeometry args={[w * 0.74, h * 0.45, 0.015]} />
              <meshStandardMaterial color="#0f172a" roughness={0.2} metalness={0.6} />
            </mesh>
            {/* 4 burners on top */}
            {[
              [-w * 0.22, -d * 0.18],
              [w * 0.22, -d * 0.18],
              [-w * 0.22, d * 0.18],
              [w * 0.22, d * 0.18],
            ].map(([bx, bz], i) => (
              <mesh key={i} position={[bx, h + 0.012, bz]}>
                <cylinderGeometry args={[0.09, 0.09, 0.02, 20]} />
                <meshStandardMaterial color="#1e293b" />
              </mesh>
            ))}
          </group>
        );
      case "sink":
        return (
          <group>
            <mesh position={[0, (h - 0.04) / 2, 0]} castShadow receiveShadow>
              <boxGeometry args={[w, h - 0.04, d]} />
              <meshStandardMaterial color="#475569" roughness={0.6} />
            </mesh>
            {/* Countertop & recessed stainless basin */}
            <mesh position={[0, h - 0.02, 0]} castShadow>
              <boxGeometry args={[w + 0.02, 0.04, d + 0.02]} />
              <meshStandardMaterial color="#e2e8f0" roughness={0.25} metalness={0.2} />
            </mesh>
            <mesh position={[0, h + 0.005, 0]}>
              <boxGeometry args={[w * 0.62, 0.015, d * 0.62]} />
              <meshStandardMaterial color="#94a3b8" metalness={0.7} roughness={0.25} />
            </mesh>
            {/* Faucet */}
            <mesh position={[0, h + 0.11, -d * 0.34]}>
              <cylinderGeometry args={[0.018, 0.022, 0.22, 12]} />
              <meshStandardMaterial color="#cbd5e1" metalness={0.8} roughness={0.2} />
            </mesh>
          </group>
        );
      case "table":
        return (
          <group>
            <mesh position={[0, h - 0.025, 0]} castShadow receiveShadow>
              <boxGeometry args={[w, 0.05, d]} />
              <meshStandardMaterial color={baseColor} roughness={0.5} />
            </mesh>
            {[
              [-w / 2 + 0.06, -d / 2 + 0.06],
              [w / 2 - 0.06, -d / 2 + 0.06],
              [-w / 2 + 0.06, d / 2 - 0.06],
              [w / 2 - 0.06, d / 2 - 0.06],
            ].map(([lx, lz], i) => (
              <mesh key={i} position={[lx, (h - 0.05) / 2, lz]} castShadow>
                <boxGeometry args={[0.06, h - 0.05, 0.06]} />
                <meshStandardMaterial color="#334155" />
              </mesh>
            ))}
          </group>
        );
      case "chair":
        return (
          <group>
            <mesh position={[0, h * 0.52, 0]} castShadow receiveShadow>
              <boxGeometry args={[w, 0.05, d]} />
              <meshStandardMaterial color={baseColor} roughness={0.55} />
            </mesh>
            <mesh position={[0, h * 0.78, -d / 2 + 0.03]} castShadow>
              <boxGeometry args={[w, h * 0.46, 0.05]} />
              <meshStandardMaterial color={baseColor} roughness={0.55} />
            </mesh>
            {[
              [-w / 2 + 0.04, -d / 2 + 0.04],
              [w / 2 - 0.04, -d / 2 + 0.04],
              [-w / 2 + 0.04, d / 2 - 0.04],
              [w / 2 - 0.04, d / 2 - 0.04],
            ].map(([lx, lz], i) => (
              <mesh key={i} position={[lx, h * 0.25, lz]} castShadow>
                <boxGeometry args={[0.04, h * 0.5, 0.04]} />
                <meshStandardMaterial color="#1e293b" />
              </mesh>
            ))}
          </group>
        );
      default:
        return (
          <group>
            <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
              <boxGeometry args={[w, h, d]} />
              <meshStandardMaterial color={baseColor} roughness={0.55} />
            </mesh>
            {(shapeType === "cabinet" || shapeType === "island") && (
              <mesh position={[0, h + 0.015, 0]}>
                <boxGeometry args={[w + 0.02, 0.03, d + 0.02]} />
                <meshStandardMaterial color="#e2e8f0" roughness={0.3} />
              </mesh>
            )}
          </group>
        );
    }
  };

  return (
    <group
      position={[item.x, item.y || 0, item.z]}
      rotation={[0, item.rotation_y || 0, 0]}
      onPointerDown={(e) => {
        e.stopPropagation();
        onSelect(item._uid);
        onDragStart(item._uid);
      }}
    >
      {renderShape()}

      {/* Highlight wireframe when selected or flagged with validation error */}
      {(isSelected || isFlagged) && (
        <mesh position={[0, h / 2, 0]}>
          <boxGeometry args={[w + 0.04, h + 0.04, d + 0.04]} />
          <meshBasicMaterial
            color={isFlagged ? "#ef4444" : "#14b8a6"}
            wireframe
          />
        </mesh>
      )}

      {/* Front clearance zone preview */}
      {showClearance && clearanceFront > 0.1 && (item.y || 0) < 1.2 && (
        <mesh position={[0, 0.015, d / 2 + clearanceFront / 2]}>
          <boxGeometry args={[Math.max(0.35, w * 0.85), 0.01, clearanceFront]} />
          <meshBasicMaterial
            color={isFlagged ? "#f59e0b" : "#14b8a6"}
            transparent
            opacity={0.14}
          />
        </mesh>
      )}

      {/* Floating item label when selected or flagged */}
      {(isSelected || isFlagged) && (
        <Html position={[0, h + 0.2, 0]} center distanceFactor={8}>
          <div
            style={{
              padding: "2px 8px",
              borderRadius: 6,
              fontSize: 11,
              fontWeight: 600,
              whiteSpace: "nowrap",
              background: isFlagged ? "rgba(185,28,28,0.9)" : "rgba(15,23,42,0.9)",
              color: "#fff",
              border: `1px solid ${isFlagged ? "#fca5a5" : "#2dd4bf"}`,
              pointerEvents: "none",
            }}
          >
            {item.label} {item.is_fixed ? "📌" : ""}
          </div>
        </Html>
      )}
    </group>
  );
}

function OpeningMesh({ opening, roomLength, roomWidth }) {
  const halfL = roomLength / 2;
  const halfW = roomWidth / 2;
  const isDoor = opening.opening_type === "door";
  const clrDepth = opening.clearance_depth || (isDoor ? 0.95 : 0.45);

  let pos = [0, 0, 0];
  let rotY = 0;
  if (opening.wall === "north") {
    pos = [-halfL + opening.offset_along_wall + opening.width / 2, 0, -halfW];
    rotY = 0;
  } else if (opening.wall === "south") {
    pos = [-halfL + opening.offset_along_wall + opening.width / 2, 0, halfW];
    rotY = Math.PI;
  } else if (opening.wall === "west") {
    pos = [-halfL, 0, -halfW + opening.offset_along_wall + opening.width / 2];
    rotY = Math.PI / 2;
  } else {
    pos = [halfL, 0, -halfW + opening.offset_along_wall + opening.width / 2];
    rotY = -Math.PI / 2;
  }

  return (
    <group position={pos} rotation={[0, rotY, 0]}>
      <mesh
        position={[
          0,
          (opening.sill_height || 0) + opening.height / 2,
          0.02,
        ]}
      >
        <boxGeometry args={[opening.width, opening.height, 0.08]} />
        <meshStandardMaterial
          color={isDoor ? "#78350f" : "#38bdf8"}
          transparent={!isDoor}
          opacity={isDoor ? 0.92 : 0.45}
          roughness={isDoor ? 0.6 : 0.15}
        />
      </mesh>
      {/* Inward door/window clearance footprint */}
      <mesh position={[0, 0.012, clrDepth / 2]}>
        <boxGeometry args={[opening.width, 0.01, clrDepth]} />
        <meshBasicMaterial
          color={isDoor ? "#f59e0b" : "#38bdf8"}
          transparent
          opacity={isDoor ? 0.2 : 0.1}
        />
      </mesh>
    </group>
  );
}

export default function RoomScene3D({
  room,
  openings,
  items,
  catalogMap,
  selectedUid,
  flaggedIds,
  cameraPreset,
  showGrid,
  showClearance,
  showPointCloud,
  pointCloudData,
  onSelectItem,
  onMoveItem,
}) {
  const [draggingUid, setDraggingUid] = useState(null);
  const orbitRef = useRef();

  const halfL = room.length / 2;
  const halfW = room.width / 2;
  const wallH = room.height;

  const floorColors = {
    light_oak: "#c29b6f",
    warm_tile: "#cbd5e1",
    slate_stone: "#475569",
  };

  const handleFloorPointerMove = (e) => {
    if (!draggingUid) return;
    e.stopPropagation();
    const item = items.find((it) => it._uid === draggingUid);
    if (!item || item.is_fixed) return;
    const pt = e.point;
    const snap = 0.05;
    const clampedX = Math.max(
      -halfL + item.width / 2,
      Math.min(halfL - item.width / 2, Math.round(pt.x / snap) * snap)
    );
    const clampedZ = Math.max(
      -halfW + item.depth / 2,
      Math.min(halfW - item.depth / 2, Math.round(pt.z / snap) * snap)
    );
    onMoveItem(draggingUid, Number(clampedX.toFixed(2)), Number(clampedZ.toFixed(2)));
  };

  return (
    <Canvas
      shadows
      camera={{ position: [4.8, 4.4, 5.2], fov: 45 }}
      onPointerUp={() => setDraggingUid(null)}
    >
      <color attach="background" args={["#0b1118"]} />
      <ambientLight intensity={0.65} />
      <directionalLight
        position={[5, 8, 5]}
        intensity={1.1}
        castShadow
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
      />
      <pointLight position={[-3, wallH - 0.2, -2]} intensity={0.4} />

      <OrbitControls
        ref={orbitRef}
        enabled={!draggingUid}
        maxPolarAngle={Math.PI / 2 - 0.03}
        minDistance={2.0}
        maxDistance={18.0}
      />
      <CameraRig cameraPreset={cameraPreset} room={room} />

      {/* Floor plane + drag capture surface */}
      <mesh
        rotation={[-Math.PI / 2, 0, 0]}
        position={[0, 0, 0]}
        receiveShadow
        onPointerMove={handleFloorPointerMove}
        onPointerUp={() => setDraggingUid(null)}
        onClick={(e) => {
          if (!draggingUid) {
            e.stopPropagation();
            onSelectItem(null);
          }
        }}
      >
        <planeGeometry args={[room.length, room.width]} />
        <meshStandardMaterial
          color={floorColors[room.floor_material] || "#c29b6f"}
          roughness={0.8}
        />
      </mesh>

      {showGrid && (
        <Grid
          position={[0, 0.004, 0]}
          args={[room.length, room.width]}
          cellSize={0.5}
          cellThickness={0.5}
          cellColor="#334155"
          sectionSize={1}
          sectionThickness={1}
          sectionColor="#475569"
          fadeDistance={25}
        />
      )}

      {/* 4 Rectangular Room Walls (North/West opaque-ish, South/East cutaway-friendly translucent) */}
      {/* North Wall (Z = -halfW) */}
      <mesh position={[0, wallH / 2, -halfW - 0.04]} receiveShadow>
        <boxGeometry args={[room.length + 0.16, wallH, 0.08]} />
        <meshStandardMaterial color={room.wall_color || "#e2e8f0"} roughness={0.85} />
      </mesh>
      {/* West Wall (X = -halfL) */}
      <mesh position={[-halfL - 0.04, wallH / 2, 0]} receiveShadow>
        <boxGeometry args={[0.08, wallH, room.width]} />
        <meshStandardMaterial color={room.wall_color || "#e2e8f0"} roughness={0.85} />
      </mesh>
      {/* South Wall (Z = +halfW, translucent cutaway so interior stays visible) */}
      <mesh position={[0, wallH / 2, halfW + 0.04]}>
        <boxGeometry args={[room.length + 0.16, wallH, 0.08]} />
        <meshStandardMaterial
          color={room.wall_color || "#cbd5e1"}
          transparent
          opacity={0.22}
        />
      </mesh>
      {/* East Wall (X = +halfL, translucent cutaway) */}
      <mesh position={[halfL + 0.04, wallH / 2, 0]}>
        <boxGeometry args={[0.08, wallH, room.width]} />
        <meshStandardMaterial
          color={room.wall_color || "#cbd5e1"}
          transparent
          opacity={0.22}
        />
      </mesh>

      {/* Wall Perimeter Outline & Dimension Guides */}
      <Line
        points={[
          [-halfL, 0.01, -halfW],
          [halfL, 0.01, -halfW],
          [halfL, 0.01, halfW],
          [-halfL, 0.01, halfW],
          [-halfL, 0.01, -halfW],
        ]}
        color="#2dd4bf"
        lineWidth={1.5}
      />

      {/* Doors & Windows */}
      {openings.map((op, i) => (
        <OpeningMesh
          key={op.id || i}
          opening={op}
          roomLength={room.length}
          roomWidth={room.width}
        />
      ))}

      {/* Furniture Items */}
      {items.map((item) => {
        const cat = catalogMap[item.catalog_item_id] || {};
        const isFlagged =
          flaggedIds.has(item.id) ||
          flaggedIds.has(item._uid) ||
          flaggedIds.has(item.label);
        return (
          <FurnitureMesh
            key={item._uid}
            item={item}
            shapeType={cat.shape_type || "box"}
            isSelected={selectedUid === item._uid}
            isFlagged={isFlagged}
            showClearance={showClearance}
            clearanceFront={cat.clearance_front || 0}
            onSelect={onSelectItem}
            onDragStart={(uid) => {
              const target = items.find((it) => it._uid === uid);
              if (target && !target.is_fixed) {
                setDraggingUid(uid);
              }
            }}
          />
        );
      })}

      {/* Visual 3D Reconstruction Point Cloud Overlay */}
      {showPointCloud && pointCloudData && (
        <PointCloudOverlay pointCloudData={pointCloudData} />
      )}
    </Canvas>
  );
}
