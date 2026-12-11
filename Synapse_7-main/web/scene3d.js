"use strict";

/**
 * Real-time WebGL 3D volumetric emerald/acid-lime light ribbon shader +
 * 3D floating card parallax controller for RepoHealth.
 */
(function initRepoHealth3D() {
  const canvas = document.getElementById("aurora-3d-canvas");
  if (!canvas) return;

  const state = {
    width: window.innerWidth,
    height: window.innerHeight,
    dpr: Math.min(window.devicePixelRatio || 1, 2),
    targetX: 0,
    targetY: 0,
    mouseX: 0,
    mouseY: 0,
    boost: 0,
    targetBoost: 0,
    sceneMode: 0,
    targetSceneMode: 0,
    palette: 0,
    targetPalette: 0,
  };

  const VERT_SRC = `
    attribute vec2 a_pos;
    void main() {
      gl_Position = vec4(a_pos, 0.0, 1.0);
    }
  `;

  // Volumetric 3D swirling emerald + acid-lime ribbon shader matching the dark hero wave
  const FRAG_SRC = `
    precision highp float;
    uniform vec2 u_res;
    uniform float u_time;
    uniform vec2 u_mouse;
    uniform float u_boost;
    uniform float u_mode;
    uniform float u_palette;

    float hash(vec2 p) {
      return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
    }

    float noise(vec2 p) {
      vec2 i = floor(p);
      vec2 f = fract(p);
      vec2 u = f * f * (3.0 - 2.0 * f);
      return mix(
        mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
        mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
        u.y
      );
    }

    // Smooth 3D-twisted light sheet ribbon
    float ribbonBand(vec2 p, float freq, float amp, float phase, float thickness, float shift) {
      float t = u_time * 0.42;
      // Rotate into a sweeping diagonal arc across the right half
      float curve = sin(p.y * freq + t + phase + p.x * 0.8) * amp
                  + cos(p.y * (freq * 0.55) - t * 0.7 + phase) * (amp * 0.55);
      float dist = abs(p.x - shift - curve);
      float core = exp(-dist * dist * thickness);
      float halo = exp(-dist * (thickness * 0.14));
      return core * 1.15 + halo * 0.42;
    }

    vec3 renderAurora(vec2 uv) {
      float aspect = u_res.x / max(1.0, u_res.y);

      // Center the 3D vortex on the right side (around x = 0.72)
      vec2 p = vec2((uv.x - 0.68) * aspect, uv.y - 0.48);

      // Apply subtle 3D camera tilt from pointer
      p += vec2(u_mouse.x * 0.08, -u_mouse.y * 0.06);

      // Diagonal shear for the sweeping S-ribbon look
      vec2 q = vec2(
        p.x * 0.86 - p.y * 0.48,
        p.x * 0.48 + p.y * 0.86
      );

      float n = noise(q * 2.4 + vec2(u_time * 0.18, -u_time * 0.12));
      vec2 warp = q + vec2(n - 0.5, (n - 0.5) * 0.6) * 0.16;

      float b1 = ribbonBand(warp, 2.3, 0.28, 0.0, 58.0, -0.05);
      float b2 = ribbonBand(warp, 2.8, 0.22, 1.4, 85.0,  0.09);
      float b3 = ribbonBand(warp, 1.9, 0.34, 2.7, 36.0,  0.02);
      float b4 = ribbonBand(warp, 3.4, 0.16, 4.1, 130.0, -0.14);

      // Fade smoothly toward the left hero text area so typography stays razor-sharp
      float rightMask = smoothstep(-0.62, 0.12, p.x);
      float vertMask = smoothstep(1.15, 0.15, abs(p.y));
      float mask = rightMask * vertMask;

      // Palette A (Rose Pink): #070508 -> #7c2d73 -> #c84b86 -> #f089a3 -> #ffd1c7
      vec3 deepPlumA = vec3(0.32, 0.10, 0.30);
      vec3 vividRoseA = vec3(0.78, 0.29, 0.52);
      vec3 blushPinkA = vec3(0.96, 0.58, 0.68);
      vec3 warmPeachA = vec3(1.00, 0.86, 0.82);
      vec3 baseA = vec3(0.024, 0.012, 0.022);
      vec3 glowA = vec3(0.24, 0.07, 0.16);

      // Palette B (Velvet Plum Blush): #190019, #2B124C, #522B5B, #854F6C, #DFB6B2, #FBE4D8
      vec3 deepPlumB = mix(vec3(0.169, 0.071, 0.298), vec3(0.322, 0.169, 0.357), 0.55);
      vec3 vividRoseB = vec3(0.522, 0.310, 0.424);
      vec3 blushPinkB = vec3(0.875, 0.714, 0.698);
      vec3 warmPeachB = vec3(0.984, 0.894, 0.847);
      vec3 baseB = vec3(0.098, 0.0, 0.098);
      vec3 glowB = vec3(0.322, 0.169, 0.357);

      vec3 deepPlum = mix(deepPlumA, deepPlumB, u_palette);
      vec3 vividRose = mix(vividRoseA, vividRoseB, u_palette);
      vec3 blushPink = mix(blushPinkA, blushPinkB, u_palette);
      vec3 warmPeachCore = mix(warmPeachA, warmPeachB, u_palette);

      vec3 col = mix(baseA, baseB, u_palette);
      col += deepPlum * (b3 * 0.85 + b1 * 0.35) * mask;
      col += vividRose * (b1 * 0.68 + b2 * 0.55) * mask;
      col += blushPink * (b2 * 0.58 + b4 * 0.72) * mask;
      col += warmPeachCore * pow(clamp(b2 * 0.55 + b4 * 0.65, 0.0, 1.5), 2.2) * mask;

      // Subtle atmospheric radial bloom on the right side
      float radial = exp(-dot(p - vec2(0.08, 0.04), p - vec2(0.08, 0.04)) * 2.1);
      col += mix(glowA, glowB, u_palette) * radial * 0.50;

      // Boost energy slightly during live scans
      col *= (1.0 + u_boost * 0.42);

      // Subtle filmic tone-map
      col = col / (1.0 + col * 0.35);
      return col;
    }

    // Ridged organic 3D surface height for sculpted silk drapery folds
    float fluidHeight(vec2 p) {
      float t = u_time * 0.42;
      vec2 q = vec2(p.x * 0.82 - p.y * 0.57, p.x * 0.57 + p.y * 0.82);

      // Domain warp for flowing liquid silk folds
      vec2 w = q + 0.24 * vec2(
        sin(q.y * 3.6 + t),
        cos(q.x * 3.2 - t * 0.85)
      );
      w += 0.14 * vec2(
        cos(w.y * 5.2 - t * 0.6),
        sin(w.x * 4.8 + t * 0.7)
      );

      float ridge1 = 1.0 - abs(sin(w.x * 4.6 + w.y * 2.1 + t * 0.5));
      float ridge2 = 1.0 - abs(sin(w.y * 5.4 - w.x * 1.8 - t * 0.4));
      float fold = pow(clamp(ridge1, 0.0, 1.0), 1.7) * 0.65 + pow(clamp(ridge2, 0.0, 1.0), 2.0) * 0.45;
      float n = noise(w * 3.0 + t * 0.2);
      return fold + n * 0.28;
    }

    // 3D Glossy Sculpted Iridescent Fluid Ribbon + Deep Violet Backdrop (Sign Up page only)
    vec3 renderSculptedFluid(vec2 uv) {
      float aspect = u_res.x / max(1.0, u_res.y);
      vec2 p = vec2((uv.x - 0.67) * aspect, uv.y - 0.50);
      p += vec2(u_mouse.x * 0.045, -u_mouse.y * 0.035);

      // Deep dark violet-indigo background gradient matching the OPTICORE photo
      vec3 bgVoid   = vec3(0.024, 0.006, 0.045);   // #06010c
      vec3 bgViolet = vec3(0.155, 0.028, 0.255);   // #270741
      vec3 bgGlow   = vec3(0.320, 0.050, 0.360);

      float glowSpot = exp(-dot(uv - vec2(0.74, 0.60), uv - vec2(0.74, 0.60)) * 2.4);
      float diagGrad = smoothstep(0.10, 0.95, uv.x) * smoothstep(0.05, 0.92, uv.y);
      vec3 bg = mix(bgVoid, bgViolet, diagGrad * 0.80 + glowSpot * 0.55);
      bg += bgGlow * glowSpot * 0.35;

      // Sweeping S-curved organic ribbon silhouette
      float t = u_time * 0.36;
      vec2 s = vec2(p.x * 0.72 + p.y * 0.69, -p.x * 0.69 + p.y * 0.72);
      s.x += sin(s.y * 3.2 + t) * 0.095 + cos(s.y * 1.9 - t * 0.7) * 0.05;
      s.y += cos(s.x * 2.8 - t * 0.6) * 0.055;

      float lobe1 = length(vec2(s.x * 1.25, s.y * 0.66));
      float lobe2 = length(vec2((s.x - 0.12) * 1.45, (s.y - 0.16) * 0.95));
      float lobe3 = length(vec2((s.x + 0.11) * 1.35, (s.y + 0.17) * 0.90));
      float shapeDist = min(lobe1, min(lobe2, lobe3)) + (noise(s * 3.8 + t * 0.25) - 0.5) * 0.07;
      float body = smoothstep(0.39, 0.27, shapeDist);

      // High-relief surface normals
      float eps = 0.006;
      float h0 = fluidHeight(p);
      float hx = fluidHeight(p + vec2(eps, 0.0));
      float hy = fluidHeight(p + vec2(0.0, eps));
      vec3 normal = normalize(vec3((h0 - hx) * 26.0, (h0 - hy) * 26.0, 1.0));

      vec3 light1 = normalize(vec3(-0.55, 0.70, 0.72));
      vec3 light2 = normalize(vec3(0.75, -0.45, 0.60));
      vec3 viewDir = vec3(0.0, 0.0, 1.0);

      float diff1 = max(dot(normal, light1), 0.0);
      float diff2 = max(dot(normal, light2), 0.0);
      vec3 half1 = normalize(light1 + viewDir);
      vec3 half2 = normalize(light2 + viewDir);
      float spec1 = pow(max(dot(normal, half1), 0.0), 42.0);
      float spec2 = pow(max(dot(normal, half2), 0.0), 22.0);
      float fresnel = pow(1.0 - max(dot(normal, viewDir), 0.0), 2.4);

      // Iridescent cobalt-violet -> electric magenta -> coral-peach silk palette from the photo
      vec3 deepIndigo   = vec3(0.16, 0.06, 0.44);
      vec3 cobaltViolet = vec3(0.36, 0.27, 0.98);
      vec3 neonMagenta  = vec3(0.95, 0.15, 0.74);
      vec3 coralPeach   = vec3(1.00, 0.58, 0.48);
      vec3 whiteSpec    = vec3(1.00, 0.95, 1.00);

      float band = clamp(h0 * 0.75 + normal.x * 0.35 + 0.15, 0.0, 1.0);
      vec3 surf = mix(deepIndigo, cobaltViolet, smoothstep(0.0, 0.48, band));
      surf = mix(surf, neonMagenta, smoothstep(0.38, 0.82, band) + diff2 * 0.35);
      surf = mix(surf, coralPeach, pow(fresnel, 1.4) * 0.75 + smoothstep(0.75, 1.0, band) * 0.5);
      surf += cobaltViolet * diff1 * 0.32;
      surf += whiteSpec * (spec1 * 1.15 + spec2 * 0.42 + fresnel * 0.30);

      // Soft magenta-violet bloom around sculpture edges
      float halo = exp(-shapeDist * shapeDist * 5.2);
      bg += neonMagenta * halo * 0.18 + cobaltViolet * halo * 0.14;

      vec3 finalCol = mix(bg, surf, body);
      return finalCol / (1.0 + finalCol * 0.18);
    }

    void main() {
      vec2 uv = gl_FragCoord.xy / u_res.xy;
      vec3 auroraCol = u_mode < 0.99 ? renderAurora(uv) : vec3(0.0);
      vec3 sculptCol = u_mode > 0.01 ? renderSculptedFluid(uv) : vec3(0.0);
      gl_FragColor = vec4(mix(auroraCol, sculptCol, u_mode), 1.0);
    }
  `;

  function initWebGL() {
    const gl = canvas.getContext("webgl", { alpha: false, antialias: true });
    if (!gl) return null;

    function compile(type, src) {
      const sh = gl.createShader(type);
      gl.shaderSource(sh, src);
      gl.compileShader(sh);
      if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
        gl.deleteShader(sh);
        return null;
      }
      return sh;
    }

    const vs = compile(gl.VERTEX_SHADER, VERT_SRC);
    const fs = compile(gl.FRAGMENT_SHADER, FRAG_SRC);
    if (!vs || !fs) return null;

    const prog = gl.createProgram();
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return null;

    gl.useProgram(prog);
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(
      gl.ARRAY_BUFFER,
      new Float32Array([-1, -1, 1, -1, -1, 1, -1, 1, 1, -1, 1, 1]),
      gl.STATIC_DRAW
    );
    const loc = gl.getAttribLocation(prog, "a_pos");
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);

    return {
      gl,
      uRes: gl.getUniformLocation(prog, "u_res"),
      uTime: gl.getUniformLocation(prog, "u_time"),
      uMouse: gl.getUniformLocation(prog, "u_mouse"),
      uBoost: gl.getUniformLocation(prog, "u_boost"),
      uMode: gl.getUniformLocation(prog, "u_mode"),
      uPalette: gl.getUniformLocation(prog, "u_palette"),
    };
  }

  const webgl = initWebGL();
  const ctx2d = webgl ? null : canvas.getContext("2d");

  function resize() {
    state.dpr = Math.min(window.devicePixelRatio || 1, 2);
    state.width = window.innerWidth;
    state.height = window.innerHeight;
    canvas.width = Math.floor(state.width * state.dpr);
    canvas.height = Math.floor(state.height * state.dpr);
    canvas.style.width = `${state.width}px`;
    canvas.style.height = `${state.height}px`;
    if (webgl) {
      webgl.gl.viewport(0, 0, canvas.width, canvas.height);
    } else if (ctx2d) {
      ctx2d.setTransform(state.dpr, 0, 0, state.dpr, 0, 0);
    }
  }

  const stage = document.getElementById("pipeline-stage");
  function updateStage3D() {
    if (!stage) return;
    const rx = (state.mouseY * -9).toFixed(2);
    const ry = (state.mouseX * 11).toFixed(2);
    stage.style.transform = `perspective(1200px) rotateX(${rx}deg) rotateY(${ry}deg)`;
  }

  document.addEventListener("pointermove", (ev) => {
    state.targetX = (ev.clientX / Math.max(1, window.innerWidth)) * 2 - 1;
    state.targetY = (ev.clientY / Math.max(1, window.innerHeight)) * 2 - 1;

    const card = ev.target && ev.target.closest ? ev.target.closest(".tilt-3d") : null;
    if (card) {
      const rect = card.getBoundingClientRect();
      const cx = (ev.clientX - rect.left) / Math.max(1, rect.width) - 0.5;
      const cy = (ev.clientY - rect.top) / Math.max(1, rect.height) - 0.5;
      card.style.transform = `perspective(950px) rotateX(${(-cy * 7).toFixed(2)}deg) rotateY(${(cx * 8).toFixed(2)}deg) translateY(-2px)`;
    }
  });

  document.addEventListener("pointerout", (ev) => {
    const card = ev.target && ev.target.closest ? ev.target.closest(".tilt-3d") : null;
    if (card && !card.contains(ev.relatedTarget)) {
      card.style.transform = "";
    }
  });

  window.addEventListener("resize", resize);
  window.setRepoHealth3DBurst = function setBurst(active) {
    state.targetBoost = active ? 1.0 : 0.0;
  };
  window.setRepoHealthSceneMode = function setSceneMode(modeName) {
    state.targetSceneMode = modeName === "sculpt" ? 1.0 : 0.0;
  };
  window.setRepoHealthPalette = function setPalette(themeName) {
    state.targetPalette = themeName === "velvet" ? 1.0 : 0.0;
  };

  const startTime = performance.now();
  function renderFrame(now) {
    const elapsed = (now - startTime) / 1000;
    state.mouseX += (state.targetX - state.mouseX) * 0.06;
    state.mouseY += (state.targetY - state.mouseY) * 0.06;
    state.boost += (state.targetBoost - state.boost) * 0.08;
    state.sceneMode += (state.targetSceneMode - state.sceneMode) * 0.12;
    state.palette += (state.targetPalette - state.palette) * 0.10;

    if (webgl) {
      const { gl, uRes, uTime, uMouse, uBoost, uMode, uPalette } = webgl;
      gl.uniform2f(uRes, canvas.width, canvas.height);
      gl.uniform1f(uTime, elapsed);
      gl.uniform2f(uMouse, state.mouseX, state.mouseY);
      gl.uniform1f(uBoost, state.boost);
      gl.uniform1f(uMode, state.sceneMode);
      gl.uniform1f(uPalette, state.palette);
      gl.drawArrays(gl.TRIANGLES, 0, 6);
    } else if (ctx2d) {
      const isVelvet = state.targetPalette > 0.5;
      ctx2d.fillStyle = isVelvet ? "#190019" : "#070508";
      ctx2d.fillRect(0, 0, state.width, state.height);
      const grad = ctx2d.createRadialGradient(
        state.width * 0.72,
        state.height * 0.45,
        30,
        state.width * 0.72,
        state.height * 0.45,
        state.width * 0.5
      );
      grad.addColorStop(0, isVelvet ? "rgba(223, 182, 178, 0.30)" : "rgba(240, 137, 163, 0.28)");
      grad.addColorStop(0.45, isVelvet ? "rgba(82, 43, 91, 0.26)" : "rgba(124, 45, 115, 0.18)");
      grad.addColorStop(1, isVelvet ? "rgba(25, 0, 25, 0)" : "rgba(7, 5, 8, 0)");
      ctx2d.fillStyle = grad;
      ctx2d.fillRect(0, 0, state.width, state.height);
    }

    updateStage3D();
    requestAnimationFrame(renderFrame);
  }

  resize();
  requestAnimationFrame(renderFrame);
})();
