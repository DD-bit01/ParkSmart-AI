import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { Car, Bike, Gauge, PauseCircle, PlayCircle } from 'lucide-react';

function createAsphaltTexture() {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 512;
  const ctx = canvas.getContext('2d');

  // Deep tarmac base
  ctx.fillStyle = '#1e242d';
  ctx.fillRect(0, 0, 512, 512);

  // Fine aggregate asphalt noise
  for (let i = 0; i < 16000; i++) {
    const x = Math.random() * 512;
    const y = Math.random() * 512;
    const shade = 24 + Math.floor(Math.random() * 34);
    ctx.fillStyle = `rgb(${shade}, ${shade + 4}, ${shade + 9})`;
    ctx.fillRect(x, y, 2, 2);
  }

  // Subtle darker tire-wear tracks along lanes
  ctx.fillStyle = 'rgba(10, 14, 20, 0.25)';
  ctx.fillRect(0, 120, 512, 46);
  ctx.fillRect(0, 330, 512, 46);

  // Dashed lane divider
  ctx.fillStyle = '#f8fafc';
  for (let x = 16; x < 512; x += 128) {
    ctx.fillRect(x, 248, 72, 10);
  }

  // Side-lane solid yellow/emerald edge line
  ctx.fillStyle = '#10b981';
  ctx.fillRect(0, 44, 512, 7);
  ctx.fillStyle = '#f59e0b';
  ctx.fillRect(0, 462, 512, 6);

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(6, 1);
  tex.anisotropy = 8;
  return tex;
}

function build3DTyre({
  radius = 0.42,
  width = 0.28,
  spokes = 5,
  rimColor = 0xdbeafe,
  caliperColor = 0xef4444,
}) {
  const wheelGroup = new THREE.Group();

  const rubberMat = new THREE.MeshStandardMaterial({
    color: 0x11151c,
    roughness: 0.85,
    metalness: 0.1,
  });
  const treadMat = new THREE.MeshStandardMaterial({
    color: 0x090c10,
    roughness: 0.92,
    metalness: 0.05,
  });
  const alloyMat = new THREE.MeshStandardMaterial({
    color: rimColor,
    roughness: 0.22,
    metalness: 0.88,
  });
  const discMat = new THREE.MeshStandardMaterial({
    color: 0x94a3b8,
    roughness: 0.35,
    metalness: 0.8,
  });
  const caliperMat = new THREE.MeshStandardMaterial({
    color: caliperColor,
    roughness: 0.3,
    metalness: 0.5,
  });

  // Main tire cylinder (axle along Z)
  const tireGeo = new THREE.CylinderGeometry(radius, radius, width, 32);
  tireGeo.rotateX(Math.PI / 2);
  const tireMesh = new THREE.Mesh(tireGeo, rubberMat);
  tireMesh.castShadow = true;
  wheelGroup.add(tireMesh);

  // Sidewall beveled rings for 3D depth
  const sidewallGeo = new THREE.TorusGeometry(radius * 0.78, width * 0.15, 10, 28);
  const sideFront = new THREE.Mesh(sidewallGeo, rubberMat);
  sideFront.position.z = width * 0.38;
  const sideBack = new THREE.Mesh(sidewallGeo, rubberMat);
  sideBack.position.z = -width * 0.38;
  wheelGroup.add(sideFront, sideBack);

  // 22 physical 3D rubber tread lugs around the tyre circumference so rolling is unmistakably visible
  const treadCount = 22;
  const lugGeo = new THREE.BoxGeometry(0.055, 0.025, width * 0.88);
  for (let i = 0; i < treadCount; i++) {
    const angle = (i / treadCount) * Math.PI * 2;
    const lug = new THREE.Mesh(lugGeo, treadMat);
    lug.position.set(Math.cos(angle) * radius, Math.sin(angle) * radius, 0);
    lug.rotation.z = angle + Math.PI / 2;
    wheelGroup.add(lug);
  }

  // Alloy rim outer barrel
  const rimOuterGeo = new THREE.CylinderGeometry(radius * 0.62, radius * 0.62, width * 0.86, 24);
  rimOuterGeo.rotateX(Math.PI / 2);
  const rimOuter = new THREE.Mesh(
    rimOuterGeo,
    new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.35, metalness: 0.75 })
  );
  wheelGroup.add(rimOuter);

  // Brake rotor disc + caliper inside wheel
  const rotorGeo = new THREE.CylinderGeometry(radius * 0.44, radius * 0.44, width * 0.4, 20);
  rotorGeo.rotateX(Math.PI / 2);
  const rotor = new THREE.Mesh(rotorGeo, discMat);
  wheelGroup.add(rotor);

  const caliperGeo = new THREE.BoxGeometry(radius * 0.25, radius * 0.34, width * 0.52);
  const caliper = new THREE.Mesh(caliperGeo, caliperMat);
  caliper.position.set(radius * 0.24, radius * 0.12, 0);
  wheelGroup.add(caliper);

  // Metallic alloy spokes + hub cap on both outer sides
  const spokeGeo = new THREE.BoxGeometry(radius * 0.96, radius * 0.11, 0.035);
  const hubGeo = new THREE.CylinderGeometry(radius * 0.16, radius * 0.16, width * 0.96, 16);
  hubGeo.rotateX(Math.PI / 2);
  const hub = new THREE.Mesh(hubGeo, alloyMat);
  wheelGroup.add(hub);

  for (let s = 0; s < spokes; s++) {
    const angle = (s / spokes) * Math.PI;
    for (const sideZ of [width * 0.43, -width * 0.43]) {
      const spoke = new THREE.Mesh(spokeGeo, alloyMat);
      spoke.position.z = sideZ;
      spoke.rotation.z = angle;
      wheelGroup.add(spoke);
    }
  }

  return { group: wheelGroup, radius };
}

function build3DCar() {
  const car = new THREE.Group();

  const paintMat = new THREE.MeshStandardMaterial({
    color: 0x2563eb,
    metalness: 0.62,
    roughness: 0.24,
  });
  const trimMat = new THREE.MeshStandardMaterial({
    color: 0x0f172a,
    metalness: 0.25,
    roughness: 0.65,
  });
  const glassMat = new THREE.MeshStandardMaterial({
    color: 0x0b1220,
    metalness: 0.9,
    roughness: 0.08,
  });
  const headlightMat = new THREE.MeshStandardMaterial({
    color: 0xfef08a,
    emissive: 0xfde047,
    emissiveIntensity: 1.8,
  });
  const taillightMat = new THREE.MeshStandardMaterial({
    color: 0xf43f5e,
    emissive: 0xe11d48,
    emissiveIntensity: 1.4,
  });

  // Lower chassis & bumper skirt
  const lowerBody = new THREE.Mesh(new THREE.BoxGeometry(3.85, 0.56, 1.66), paintMat);
  lowerBody.position.set(0, 0.64, 0);
  lowerBody.castShadow = true;
  car.add(lowerBody);

  // Dark splitter / lower rocker trim
  const skirt = new THREE.Mesh(new THREE.BoxGeometry(3.92, 0.14, 1.7), trimMat);
  skirt.position.set(0, 0.36, 0);
  car.add(skirt);

  // Sculpted fastback cabin
  const cabinGeo = new THREE.CylinderGeometry(0.76, 1.05, 1.95, 4);
  cabinGeo.rotateY(Math.PI / 4);
  cabinGeo.scale(1.38, 0.56, 0.96);
  const cabin = new THREE.Mesh(cabinGeo, glassMat);
  cabin.position.set(-0.18, 1.13, 0);
  cabin.castShadow = true;
  car.add(cabin);

  // Roof cap
  const roof = new THREE.Mesh(new THREE.BoxGeometry(1.52, 0.08, 1.24), paintMat);
  roof.position.set(-0.2, 1.38, 0);
  car.add(roof);

  // Front hood slope
  const hood = new THREE.Mesh(new THREE.BoxGeometry(1.25, 0.14, 1.56), paintMat);
  hood.position.set(1.22, 0.92, 0);
  hood.rotation.z = -0.09;
  car.add(hood);

  // Side mirrors
  for (const zSign of [1, -1]) {
    const mirror = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.1, 0.18), paintMat);
    mirror.position.set(0.55, 1.02, zSign * 0.9);
    car.add(mirror);
  }

  // LED headlights & taillights
  for (const zSign of [1, -1]) {
    const hl = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.14, 0.32), headlightMat);
    hl.position.set(1.92, 0.68, zSign * 0.56);
    car.add(hl);

    const tl = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.14, 0.36), taillightMat);
    tl.position.set(-1.93, 0.72, zSign * 0.56);
    car.add(tl);
  }

  // Four 3D rolling wheels
  const wheelCoords = [
    [1.22, 0.42, 0.86],
    [1.22, 0.42, -0.86],
    [-1.22, 0.42, 0.86],
    [-1.22, 0.42, -0.86],
  ];
  const wheels = wheelCoords.map(([x, y, z]) => {
    const w = build3DTyre({ radius: 0.42, width: 0.28, spokes: 5 });
    w.group.position.set(x, y, z);
    car.add(w.group);
    return w;
  });

  return { group: car, wheels };
}

function build3DBike() {
  const bike = new THREE.Group();

  const frameMat = new THREE.MeshStandardMaterial({
    color: 0x059669,
    metalness: 0.55,
    roughness: 0.26,
  });
  const darkMat = new THREE.MeshStandardMaterial({
    color: 0x1e293b,
    metalness: 0.45,
    roughness: 0.45,
  });
  const headlightMat = new THREE.MeshStandardMaterial({
    color: 0xfef08a,
    emissive: 0xfde047,
    emissiveIntensity: 1.7,
  });

  // Wheels
  const rearWheel = build3DTyre({
    radius: 0.34,
    width: 0.16,
    spokes: 6,
    rimColor: 0xe2e8f0,
    caliperColor: 0x10b981,
  });
  rearWheel.group.position.set(-0.72, 0.34, 0);
  bike.add(rearWheel.group);

  const frontWheel = build3DTyre({
    radius: 0.34,
    width: 0.14,
    spokes: 6,
    rimColor: 0xe2e8f0,
    caliperColor: 0x10b981,
  });
  frontWheel.group.position.set(0.76, 0.34, 0);
  bike.add(frontWheel.group);

  // Chassis & engine block
  const engine = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.36, 0.28), darkMat);
  engine.position.set(-0.04, 0.48, 0);
  engine.castShadow = true;
  bike.add(engine);

  // Fuel tank / fairing
  const tank = new THREE.Mesh(new THREE.BoxGeometry(0.66, 0.26, 0.32), frameMat);
  tank.position.set(0.16, 0.84, 0);
  tank.rotation.z = -0.15;
  tank.castShadow = true;
  bike.add(tank);

  // Seat
  const seat = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.12, 0.26), darkMat);
  seat.position.set(-0.42, 0.78, 0);
  seat.rotation.z = 0.08;
  bike.add(seat);

  // Front fork & handlebars
  const fork = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.78, 10), darkMat);
  fork.position.set(0.62, 0.68, 0);
  fork.rotation.z = 0.32;
  bike.add(fork);

  const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, 0.62, 10), darkMat);
  bar.rotation.x = Math.PI / 2;
  bar.position.set(0.46, 1.02, 0);
  bike.add(bar);

  // LED headlight
  const lamp = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.14, 0.18), headlightMat);
  lamp.position.set(0.66, 0.88, 0);
  bike.add(lamp);

  return { group: bike, wheels: [rearWheel, frontWheel] };
}

export default function Road3DShowcase({ vehicleType, onSelectVehicle }) {
  const mountRef = useRef(null);
  const modeRef = useRef(vehicleType);
  const pausedRef = useRef(false);
  const [paused, setPaused] = useState(false);
  const [speedKmh, setSpeedKmh] = useState(32);
  const [webglError, setWebglError] = useState(false);

  useEffect(() => {
    modeRef.current = vehicleType;
  }, [vehicleType]);

  useEffect(() => {
    pausedRef.current = paused;
    setSpeedKmh(paused ? 0 : 32);
  }, [paused]);

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' });
    } catch {
      setWebglError(true);
      return;
    }

    const width = container.clientWidth || 960;
    const height = container.clientHeight || 230;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    container.innerHTML = '';
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0b111b);
    scene.fog = new THREE.Fog(0x0b111b, 12, 34);

    const camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 100);
    const baseCamPos = new THREE.Vector3(4.6, 2.05, 5.4);
    camera.position.copy(baseCamPos);
    camera.lookAt(0.2, 0.72, 0);

    // Lighting for metallic body reflections & rubber tyre tread definition
    const hemi = new THREE.HemisphereLight(0xe2e8f0, 0x0f172a, 1.05);
    scene.add(hemi);

    const keyLight = new THREE.DirectionalLight(0xffffff, 2.1);
    keyLight.position.set(5, 8, 6);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(1024, 1024);
    scene.add(keyLight);

    const rimLight = new THREE.DirectionalLight(0x38bdf8, 1.1);
    rimLight.position.set(-6, 4, -5);
    scene.add(rimLight);

    // Asphalt Road
    const roadTex = createAsphaltTexture();
    const roadGeo = new THREE.PlaneGeometry(56, 7.2);
    roadGeo.rotateX(-Math.PI / 2);
    const roadMat = new THREE.MeshStandardMaterial({
      map: roadTex,
      roughness: 0.88,
      metalness: 0.08,
    });
    const roadMesh = new THREE.Mesh(roadGeo, roadMat);
    roadMesh.receiveShadow = true;
    scene.add(roadMesh);

    // Roadside Concrete Curbs & Green Side-Lane Shoulder
    const curbGeo = new THREE.BoxGeometry(56, 0.22, 0.45);
    const curbMat = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.8 });
    const backCurb = new THREE.Mesh(curbGeo, curbMat);
    backCurb.position.set(0, 0.11, -3.7);
    const frontCurb = new THREE.Mesh(curbGeo, curbMat);
    frontCurb.position.set(0, 0.11, 3.7);
    scene.add(backCurb, frontCurb);

    // Moving Side-Lane Bollards / Streetlight Poles for speed reference
    const poles = [];
    const poleGeo = new THREE.CylinderGeometry(0.05, 0.06, 2.8, 8);
    const poleMat = new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.5, roughness: 0.4 });
    const lampMat = new THREE.MeshStandardMaterial({
      color: 0x34d399,
      emissive: 0x10b981,
      emissiveIntensity: 1.5,
    });
    for (let i = -24; i <= 24; i += 8) {
      const pGroup = new THREE.Group();
      const post = new THREE.Mesh(poleGeo, poleMat);
      post.position.y = 1.4;
      const glow = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.12, 0.26), lampMat);
      glow.position.set(0, 2.75, 0.2);
      pGroup.add(post, glow);
      pGroup.position.set(i, 0, -3.45);
      scene.add(pGroup);
      poles.push(pGroup);
    }

    // 3D Vehicles (start off-left on page load/reload so tyres visibly roll in!)
    const carObj = build3DCar();
    carObj.group.position.set(-9.5, 0, -0.85);
    scene.add(carObj.group);

    const bikeObj = build3DBike();
    bikeObj.group.position.set(-11.2, 0, 1.35);
    scene.add(bikeObj.group);

    // Subtle pointer parallax
    let targetPointerX = 0;
    let targetPointerY = 0;
    const onPointerMove = (e) => {
      const rect = container.getBoundingClientRect();
      targetPointerX = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
      targetPointerY = ((e.clientY - rect.top) / rect.height - 0.5) * 2;
    };
    container.addEventListener('pointermove', onPointerMove);

    const resizeObserver = new ResizeObserver(() => {
      if (!container) return;
      const w = container.clientWidth || 960;
      const h = container.clientHeight || 230;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    });
    resizeObserver.observe(container);

    let animId = 0;
    let lastTime = performance.now();
    let elapsed = 0;
    let currentSpeed = 10.5; // Initial reload launch speed so tyres spin noticeably right on reload

    const animate = (now) => {
      animId = requestAnimationFrame(animate);
      const dt = Math.min(0.05, (now - lastTime) / 1000);
      lastTime = now;

      const targetSpeed = pausedRef.current ? 0.0 : 4.6;
      currentSpeed += (targetSpeed - currentSpeed) * Math.min(1, dt * 2.8);
      elapsed += dt;

      // Ease vehicles from reload entrance into hero showcase X positions
      const targetCarX = -0.2;
      const targetBikeX = 1.15;
      carObj.group.position.x += (targetCarX - carObj.group.position.x) * Math.min(1, dt * 2.4);
      bikeObj.group.position.x += (targetBikeX - bikeObj.group.position.x) * Math.min(1, dt * 2.2);

      // Scroll asphalt road texture & roadside bollards backward while wheels roll forward
      roadTex.offset.x += (currentSpeed * dt) / 9.33;
      for (const p of poles) {
        p.position.x -= currentSpeed * dt;
        if (p.position.x < -26) p.position.x += 56;
      }

      // Visibility + lane centering based on selected vehicle filter
      const mode = modeRef.current;
      carObj.group.visible = mode !== 'TWO_WHEELER';
      bikeObj.group.visible = mode !== 'CAR';

      const targetCarZ = mode === 'CAR' ? 0.0 : -0.85;
      const targetBikeZ = mode === 'TWO_WHEELER' ? 0.0 : 1.35;
      carObj.group.position.z += (targetCarZ - carObj.group.position.z) * Math.min(1, dt * 5);
      bikeObj.group.position.z += (targetBikeZ - bikeObj.group.position.z) * Math.min(1, dt * 5);

      // Micro suspension bounce when rolling
      const bounceScale = Math.min(1.3, currentSpeed / 4.6);
      carObj.group.position.y = Math.sin(elapsed * 11) * 0.012 * bounceScale;
      bikeObj.group.position.y = Math.sin(elapsed * 14 + 1.2) * 0.014 * bounceScale;

      // Physical rolling tyre rotation: omega = (v + entrance_delta) / r
      const carRollSpeed = currentSpeed + Math.max(0, targetCarX - carObj.group.position.x) * 1.4;
      const bikeRollSpeed = currentSpeed + Math.max(0, targetBikeX - bikeObj.group.position.x) * 1.4;
      for (const w of carObj.wheels) {
        w.group.rotation.z -= (carRollSpeed * dt) / w.radius;
      }
      for (const w of bikeObj.wheels) {
        w.group.rotation.z -= (bikeRollSpeed * dt) / w.radius;
      }

      // Smooth camera parallax
      camera.position.x += (baseCamPos.x + targetPointerX * 0.85 - camera.position.x) * 0.06;
      camera.position.y += (baseCamPos.y - targetPointerY * 0.25 - camera.position.y) * 0.06;
      camera.lookAt(0.25, 0.72, 0);

      renderer.render(scene, camera);
    };

    animId = requestAnimationFrame(animate);

    return () => {
      cancelAnimationFrame(animId);
      resizeObserver.disconnect();
      container.removeEventListener('pointermove', onPointerMove);
      roadTex.dispose();
      renderer.dispose();
    };
  }, []);

  return (
    <div className="relative mb-5 overflow-hidden rounded-2xl border border-slate-800 bg-slate-950 shadow-lg">
      {/* 3D WebGL Canvas Stage */}
      {!webglError ? (
        <div
          ref={mountRef}
          className="h-[205px] w-full cursor-grab active:cursor-grabbing sm:h-[235px]"
        />
      ) : (
        <div className="flex h-[180px] items-center justify-center bg-slate-900 text-xs text-slate-300">
          3D WebGL preview unavailable on this device — use the Nagpur map below.
        </div>
      )}

      {/* Top-Left Automotive Telemetry HUD */}
      <div className="pointer-events-none absolute left-4 top-3.5 flex flex-col gap-1">
        <div className="inline-flex w-fit items-center gap-2 rounded-lg border border-emerald-400/30 bg-slate-950/80 px-2.5 py-1 text-[11px] font-semibold tracking-wide text-emerald-300 backdrop-blur">
          <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
          NAGPUR SIDE-LANE CORRIDOR • LIVE 3D VIEW
        </div>
        <h1
          className="text-lg font-bold tracking-tight text-white drop-shadow sm:text-xl"
          style={{ fontFamily: "'Space Grotesk', sans-serif" }}
        >
          Leave Main-Road Traffic. Roll Into Verified Side Lanes.
        </h1>
      </div>

      {/* Bottom Interactive Controls (Vehicle Switcher + Brake/Cruise Toggle) */}
      <div className="absolute bottom-3 left-4 right-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1 rounded-xl border border-slate-700/80 bg-slate-950/85 p-1 text-xs font-medium backdrop-blur">
          <button
            type="button"
            onClick={() => onSelectVehicle('ALL')}
            className={`rounded-lg px-2.5 py-1 transition ${
              vehicleType === 'ALL'
                ? 'bg-white text-slate-950 font-semibold'
                : 'text-slate-300 hover:text-white'
            }`}
          >
            Car + Bike
          </button>
          <button
            type="button"
            onClick={() => onSelectVehicle('CAR')}
            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 transition ${
              vehicleType === 'CAR'
                ? 'bg-blue-600 text-white font-semibold'
                : 'text-slate-300 hover:text-white'
            }`}
          >
            <Car className="h-3.5 w-3.5" />
            Car
          </button>
          <button
            type="button"
            onClick={() => onSelectVehicle('TWO_WHEELER')}
            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 transition ${
              vehicleType === 'TWO_WHEELER'
                ? 'bg-emerald-600 text-white font-semibold'
                : 'text-slate-300 hover:text-white'
            }`}
          >
            <Bike className="h-3.5 w-3.5" />
            Two-Wheeler
          </button>
        </div>

        <div className="flex items-center gap-2">
          <span
            className="hidden items-center gap-1.5 rounded-xl border border-slate-700/80 bg-slate-950/85 px-3 py-1.5 text-xs text-slate-200 backdrop-blur sm:inline-flex"
            style={{ fontFamily: "'JetBrains Mono', monospace" }}
          >
            <Gauge className="h-3.5 w-3.5 text-blue-400" />
            {speedKmh} km/h
          </span>
          <button
            type="button"
            onClick={() => setPaused((p) => !p)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700/80 bg-slate-950/85 px-3 py-1.5 text-xs font-semibold text-white backdrop-blur hover:bg-slate-800"
          >
            {paused ? (
              <>
                <PlayCircle className="h-3.5 w-3.5 text-emerald-400" />
                Roll Tyres
              </>
            ) : (
              <>
                <PauseCircle className="h-3.5 w-3.5 text-amber-400" />
                Brake & Park
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
