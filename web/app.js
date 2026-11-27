/* ==========================================================================
   ARCHBENCH STUDIO APPLICATION — Interactive CAD Proof & Verification Engine
   ========================================================================== */

(() => {
  "use strict";

  const ROOM_FILLS = {
    living: "#dce8f2",
    dining: "#e4ebf2",
    kitchen: "#f4ded5",
    bedroom: "#e2ddf2",
    bathroom: "#f6ebd2",
    wc: "#f6ebd2",
    hallway: "#eae6dd",
    corridor: "#eae6dd",
    lobby: "#dce8f2",
    entrance: "#dce8f2",
    courtyard: "#dfece1",
    gallery: "#f4ded5",
    exhibit: "#f0e3d1",
    retail: "#e4ebf2",
    anchor: "#d6e2ef",
    food_court: "#f5e3d6",
    office: "#e6e3da",
    storage: "#dfd9ce",
    service: "#dfd9ce",
    mechanical: "#d7d2c8",
    reception: "#dce8f2",
  };

  let appData = null;
  let activePlanKey = "housing_pass";
  let showGraphOverlay = false;
  let showDimensions = true;
  let activeRuleLayer = "All";
  let activeStatsTable = "main_pass_rates";
  let activeSensProfile = "Strict (Default)";

  /* ------------------------------------------------------------------------
     1. ARCHITECTURAL PROTOTYPE PRELOADER
     ------------------------------------------------------------------------ */
  function initPreloader() {
    const preloader = document.getElementById("arch-preloader");
    const pctEl = document.getElementById("loader-pct");
    const barEl = document.getElementById("preloader-bar");
    const stepEl = document.getElementById("loader-step-text");
    const skipBtn = document.getElementById("skip-preloader");

    if (!preloader || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      if (preloader) preloader.classList.add("is-done");
      return;
    }

    const stages = [
      [18, "Projecting datum axes & plot envelope (12.0 × 10.0 m)…"],
      [48, "Partitioning bays & resolving boundary adjacencies…"],
      [76, "Sweeping 90° swing-door egress & glazing mullions…"],
      [100, "Verifying Shapely checks — prototype sheet ready."],
    ];

    let finished = false;
    const finish = () => {
      if (finished) return;
      finished = true;
      if (pctEl) pctEl.textContent = "DRAFTING 100%";
      if (barEl) barEl.style.width = "100%";
      setTimeout(() => preloader.classList.add("is-done"), 240);
    };

    if (skipBtn) skipBtn.addEventListener("click", finish);

    const start = performance.now();
    const duration = 2250;

    function tick(now) {
      if (finished) return;
      const t = Math.min(1, (now - start) / duration);
      const pct = Math.round(t * 100);
      if (pctEl) pctEl.textContent = `DRAFTING ${String(pct).padStart(3, "0")}%`;
      if (barEl) barEl.style.width = `${pct}%`;

      for (const [threshold, label] of stages) {
        if (pct <= threshold) {
          if (stepEl) stepEl.textContent = label;
          break;
        }
      }

      if (t < 1) {
        requestAnimationFrame(tick);
      } else {
        finish();
      }
    }

    requestAnimationFrame(tick);
  }

  /* ------------------------------------------------------------------------
     2. SCROLL PROGRESS, REVEAL OBSERVER & KPI COUNT-UPS
     ------------------------------------------------------------------------ */
  function initChrome() {
    const progressEl = document.getElementById("scroll-progress");
    window.addEventListener(
      "scroll",
      () => {
        const docH = document.documentElement.scrollHeight - window.innerHeight;
        const pct = docH > 0 ? (window.scrollY / docH) * 100 : 0;
        if (progressEl) progressEl.style.width = `${pct.toFixed(1)}%`;
      },
      { passive: true }
    );

    const io = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            io.unobserve(entry.target);
          }
        }
      },
      { threshold: 0.08 }
    );
    document.querySelectorAll(".reveal").forEach((el) => io.observe(el));

    // Subtle numeric counter animation on KPIs
    document.querySelectorAll(".count-up").forEach((el) => {
      const target = parseFloat(el.dataset.target || "0");
      const decimals = parseInt(el.dataset.decimals || "1", 10);
      const start = performance.now();
      const dur = 1200;
      const step = (now) => {
        const p = Math.min(1, (now - start) / dur);
        const eased = 1 - Math.pow(1 - p, 3);
        el.textContent = (target * eased).toFixed(decimals);
        if (p < 1) requestAnimationFrame(step);
        else el.textContent = target.toFixed(decimals);
      };
      setTimeout(() => requestAnimationFrame(step), 400);
    });
  }

  /* ------------------------------------------------------------------------
     3. LIGHTBOX ZOOM FOR PAPER FIGURES
     ------------------------------------------------------------------------ */
  function initLightbox() {
    const box = document.getElementById("lightbox");
    const imgEl = document.getElementById("lightbox-img");
    const capEl = document.getElementById("lightbox-cap");
    const closeBtn = document.getElementById("lightbox-close");

    document.querySelectorAll("img[data-zoom]").forEach((img) => {
      img.addEventListener("click", () => {
        imgEl.src = img.src;
        imgEl.alt = img.alt;
        const fig = img.closest("figure");
        const cap = fig ? fig.querySelector("figcaption") : null;
        capEl.textContent = cap ? cap.textContent.trim() : img.alt;
        box.classList.add("open");
        box.setAttribute("aria-hidden", "false");
      });
    });

    const close = () => {
      box.classList.remove("open");
      box.setAttribute("aria-hidden", "true");
    };
    closeBtn.addEventListener("click", close);
    box.addEventListener("click", (e) => {
      if (e.target === box) close();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && box.classList.contains("open")) close();
    });
  }

  /* ------------------------------------------------------------------------
     4. ARCHITECTURAL SVG CAD RENDERER (Shared for Hero & Full Inspector)
     ------------------------------------------------------------------------ */
  function svgEl(tag, attrs = {}) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) {
      el.setAttribute(k, String(v));
    }
    return el;
  }

  function sharedWallSegment(r1, r2, tol = 0.06) {
    // Check vertical shared wall (x aligned)
    if (Math.abs(r1.x + r1.w - r2.x) <= tol || Math.abs(r2.x + r2.w - r1.x) <= tol) {
      const x = Math.abs(r1.x + r1.w - r2.x) <= tol ? r1.x + r1.w : r2.x + r2.w;
      const y0 = Math.max(r1.y, r2.y);
      const y1 = Math.min(r1.y + r1.h, r2.y + r2.h);
      if (y1 - y0 > 0.05) return { orient: "v", x1: x, y1: y0, x2: x, y2: y1, len: y1 - y0 };
    }
    // Check horizontal shared wall (y aligned)
    if (Math.abs(r1.y + r1.h - r2.y) <= tol || Math.abs(r2.y + r2.h - r1.y) <= tol) {
      const y = Math.abs(r1.y + r1.h - r2.y) <= tol ? r1.y + r1.h : r2.y + r2.h;
      const x0 = Math.max(r1.x, r2.x);
      const x1 = Math.min(r1.x + r1.w, r2.x + r2.w);
      if (x1 - x0 > 0.05) return { orient: "h", x1: x0, y1: y, x2: x1, y2: y, len: x1 - x0 };
    }
    return null;
  }

  function outsideWallSegment(room, plot, tol = 0.06) {
    if (Math.abs(room.y) <= tol && room.w > 0.4) {
      return { orient: "h", x1: room.x, y1: 0, x2: room.x + room.w, y2: 0, len: room.w };
    }
    if (Math.abs(room.x) <= tol && room.h > 0.4) {
      return { orient: "v", x1: 0, y1: room.y, x2: 0, y2: room.y + room.h, len: room.h };
    }
    if (Math.abs(room.y + room.h - plot.height) <= tol && room.w > 0.4) {
      return { orient: "h", x1: room.x, y1: plot.height, x2: room.x + room.w, y2: plot.height, len: room.w };
    }
    if (Math.abs(room.x + room.w - plot.width) <= tol && room.h > 0.4) {
      return { orient: "v", x1: plot.width, y1: room.y, x2: plot.width, y2: room.y + room.h, len: room.h };
    }
    return null;
  }

  function renderPlanSVG(svg, planObj, options = {}) {
    const {
      widthPx = 700,
      heightPx = 520,
      showGraph = false,
      showDims = true,
      onRoomHover = null,
    } = options;

    svg.innerHTML = "";
    svg.setAttribute("viewBox", `0 0 ${widthPx} ${heightPx}`);

    const plot = planObj.plot || { width: 12, height: 10 };
    const rooms = planObj.rooms || [];
    const doors = planObj.doors || [];
    const windows = planObj.windows || [];

    // Compute world bounds including out-of-bounds rooms so G3 errors stay visible
    let minX = 0, minY = 0, maxX = plot.width, maxY = plot.height;
    for (const r of rooms) {
      minX = Math.min(minX, r.x);
      minY = Math.min(minY, r.y);
      maxX = Math.max(maxX, r.x + r.w);
      maxY = Math.max(maxY, r.y + r.h);
    }

    const padL = showDims ? 62 : 28;
    const padR = 32;
    const padT = showDims ? 48 : 26;
    const padB = showDims ? 48 : 26;

    const worldW = Math.max(1, maxX - minX);
    const worldH = Math.max(1, maxY - minY);
    const scale = Math.min((widthPx - padL - padR) / worldW, (heightPx - padT - padB) / worldH);

    const drawW = worldW * scale;
    const drawH = worldH * scale;
    const offsetX = padL + (widthPx - padL - padR - drawW) / 2;
    const offsetY = padT + (heightPx - padT - padB - drawH) / 2;

    const sx = (x) => offsetX + (x - minX) * scale;
    // Architectural Cartesian: y=0 at bottom
    const sy = (y) => offsetY + (maxY - y) * scale;

    // Defs: crimson error hatch pattern
    const defs = svgEl("defs");
    const pat = svgEl("pattern", {
      id: `errHatch_${svg.id || "main"}`,
      width: 7,
      height: 7,
      patternUnits: "userSpaceOnUse",
      patternTransform: "rotate(45)",
    });
    pat.appendChild(svgEl("line", { x1: 0, y1: 0, x2: 0, y2: 7, stroke: "#b43b32", "stroke-width": 1.6, "stroke-opacity": 0.55 }));
    defs.appendChild(pat);
    svg.appendChild(defs);

    const hatchUrl = `url(#errHatch_${svg.id || "main"})`;

    // 1. Plot boundary footprint
    svg.appendChild(
      svgEl("rect", {
        x: sx(0),
        y: sy(plot.height),
        width: plot.width * scale,
        height: plot.height * scale,
        fill: "#ffffff",
        stroke: "#244c6d",
        "stroke-width": 1.6,
        "stroke-dasharray": "5 4",
      })
    );

    // 2. Rooms
    const roomMap = {};
    for (const r of rooms) roomMap[r.id] = r;

    for (const r of rooms) {
      const rx = sx(r.x);
      const ry = sy(r.y + r.h);
      const rw = r.w * scale;
      const rh = r.h * scale;
      const outOfBounds = r.x < -1e-4 || r.y < -1e-4 || r.x + r.w > plot.width + 1e-4 || r.y + r.h > plot.height + 1e-4;
      const baseFill = ROOM_FILLS[r.type] || "#ece9e2";

      const grp = svgEl("g", { class: "cad-room", "data-room-id": r.id });
      grp.appendChild(
        svgEl("rect", {
          x: rx,
          y: ry,
          width: rw,
          height: rh,
          fill: baseFill,
          stroke: outOfBounds ? "#b43b32" : "#191815",
          "stroke-width": outOfBounds ? 2.2 : 1.7,
        })
      );

      if (outOfBounds) {
        grp.appendChild(
          svgEl("rect", {
            x: rx,
            y: ry,
            width: rw,
            height: rh,
            fill: hatchUrl,
            "pointer-events": "none",
          })
        );
      }

      // Labels (adaptive font size for dense plans like malls)
      const cx = rx + rw / 2;
      const cy = ry + rh / 2;
      const area = (r.w * r.h).toFixed(1);
      const small = rw < 48 || rh < 34;

      if (rw > 26 && rh > 18) {
        const titleTxt = svgEl("text", {
          x: cx,
          y: small ? cy + 2 : cy - 5,
          "text-anchor": "middle",
          "font-family": "JetBrains Mono, monospace",
          "font-size": small ? 8 : 10,
          "font-weight": 600,
          fill: outOfBounds ? "#b43b32" : "#191815",
          stroke: "rgba(255, 255, 255, 0.9)",
          "stroke-width": 2.8,
          "paint-order": "stroke",
          "pointer-events": "none",
        });
        titleTxt.textContent = r.id;
        grp.appendChild(titleTxt);

        if (!small && rh > 42) {
          const subTxt = svgEl("text", {
            x: cx,
            y: cy + 9,
            "text-anchor": "middle",
            "font-family": "JetBrains Mono, monospace",
            "font-size": 8.2,
            fill: "#5c574e",
            stroke: "rgba(255, 255, 255, 0.9)",
            "stroke-width": 2.4,
            "paint-order": "stroke",
            "pointer-events": "none",
          });
          subTxt.textContent = `${r.type} · ${area}m²`;
          grp.appendChild(subTxt);
        }
      }

      if (onRoomHover) {
        grp.addEventListener("mouseenter", () => onRoomHover(r, outOfBounds));
        grp.addEventListener("click", () => onRoomHover(r, outOfBounds));
      }

      svg.appendChild(grp);
    }

    // 3. Highlight Shapely-style pairwise overlaps (G2)
    for (let i = 0; i < rooms.length; i++) {
      for (let j = i + 1; j < rooms.length; j++) {
        const a = rooms[i];
        const b = rooms[j];
        const ox0 = Math.max(a.x, b.x);
        const oy0 = Math.max(a.y, b.y);
        const ox1 = Math.min(a.x + a.w, b.x + b.w);
        const oy1 = Math.min(a.y + a.h, b.y + b.h);
        if (ox1 - ox0 > 1e-3 && oy1 - oy0 > 1e-3) {
          svg.appendChild(
            svgEl("rect", {
              x: sx(ox0),
              y: sy(oy1),
              width: (ox1 - ox0) * scale,
              height: (oy1 - oy0) * scale,
              fill: hatchUrl,
              stroke: "#b43b32",
              "stroke-width": 1.6,
              "pointer-events": "none",
            })
          );
        }
      }
    }

    // 4. Exterior Windows (Double Glazing Architectural Symbol)
    for (const w of windows) {
      const r = roomMap[w.room];
      if (!r) continue;
      const winLen = Math.min(w.width || 1.2, w.wall === "north" || w.wall === "south" ? r.w * 0.8 : r.h * 0.8);
      if (w.wall === "south" || w.wall === "north") {
        const wy = sy(w.wall === "south" ? r.y : r.y + r.h);
        const wx0 = sx(r.x + (r.w - winLen) / 2);
        const wx1 = sx(r.x + (r.w + winLen) / 2);
        svg.appendChild(svgEl("line", { x1: wx0, y1: wy - 2.2, x2: wx1, y2: wy - 2.2, stroke: "#244c6d", "stroke-width": 1.6 }));
        svg.appendChild(svgEl("line", { x1: wx0, y1: wy + 2.2, x2: wx1, y2: wy + 2.2, stroke: "#244c6d", "stroke-width": 1.6 }));
      } else {
        const wx = sx(w.wall === "west" ? r.x : r.x + r.w);
        const wy1 = sy(r.y + (r.h - winLen) / 2);
        const wy0 = sy(r.y + (r.h + winLen) / 2);
        svg.appendChild(svgEl("line", { x1: wx - 2.2, y1: wy0, x2: wx - 2.2, y2: wy1, stroke: "#244c6d", "stroke-width": 1.6 }));
        svg.appendChild(svgEl("line", { x1: wx + 2.2, y1: wy0, x2: wx + 2.2, y2: wy1, stroke: "#244c6d", "stroke-width": 1.6 }));
      }
    }

    // 5. Doors & Architectural 90° Swing Arcs (or C2 invalid links)
    for (const d of doors) {
      const dw = d.width || 0.9;
      let seg = null;
      if (d.a === "outside" || d.b === "outside") {
        const rm = roomMap[d.a === "outside" ? d.b : d.a];
        if (rm) seg = outsideWallSegment(rm, plot);
      } else if (roomMap[d.a] && roomMap[d.b]) {
        seg = sharedWallSegment(roomMap[d.a], roomMap[d.b]);
      }

      if (seg && seg.len >= dw - 0.05) {
        const arcPx = Math.max(7, Math.min(20, dw * scale * 0.78));
        if (seg.orient === "h") {
          const midX = sx((seg.x1 + seg.x2) / 2);
          const yPx = sy(seg.y1);
          const xStart = midX - arcPx / 2;
          svg.appendChild(svgEl("line", { x1: xStart, y1: yPx, x2: xStart + arcPx, y2: yPx, stroke: "#fcfbf8", "stroke-width": 3.5 }));
          svg.appendChild(svgEl("line", { x1: xStart, y1: yPx, x2: xStart, y2: yPx - arcPx, stroke: "#c85a32", "stroke-width": 1.6 }));
          svg.appendChild(svgEl("path", { d: `M ${xStart + arcPx} ${yPx} A ${arcPx} ${arcPx} 0 0 0 ${xStart} ${yPx - arcPx}`, fill: "none", stroke: "#c85a32", "stroke-width": 1.1, "stroke-dasharray": "2 2" }));
        } else {
          const midY = sy((seg.y1 + seg.y2) / 2);
          const xPx = sx(seg.x1);
          const yStart = midY - arcPx / 2;
          svg.appendChild(svgEl("line", { x1: xPx, y1: yStart, x2: xPx, y2: yStart + arcPx, stroke: "#fcfbf8", "stroke-width": 3.5 }));
          svg.appendChild(svgEl("line", { x1: xPx, y1: yStart, x2: xPx + arcPx, y2: yStart, stroke: "#c85a32", "stroke-width": 1.6 }));
          svg.appendChild(svgEl("path", { d: `M ${xPx} ${yStart + arcPx} A ${arcPx} ${arcPx} 0 0 0 ${xPx + arcPx} ${yStart}`, fill: "none", stroke: "#c85a32", "stroke-width": 1.1, "stroke-dasharray": "2 2" }));
        }
      } else if (roomMap[d.a] && roomMap[d.b]) {
        // C2 invalid door between non-touching rooms: draw red dashed warning link
        const ra = roomMap[d.a], rb = roomMap[d.b];
        svg.appendChild(
          svgEl("line", {
            x1: sx(ra.x + ra.w / 2),
            y1: sy(ra.y + ra.h / 2),
            x2: sx(rb.x + rb.w / 2),
            y2: sy(rb.y + rb.h / 2),
            stroke: "#b43b32",
            "stroke-width": 1.7,
            "stroke-dasharray": "4 3",
          })
        );
      }
    }

    // 6. Optional Door-Graph Circulation Overlay
    if (showGraph) {
      const outsidePos = { x: sx(plot.width / 2), y: sy(0) + 18 };
      for (const d of doors) {
        const p1 = d.a === "outside" ? outsidePos : roomMap[d.a] ? { x: sx(roomMap[d.a].x + roomMap[d.a].w / 2), y: sy(roomMap[d.a].y + roomMap[d.a].h / 2) } : null;
        const p2 = d.b === "outside" ? outsidePos : roomMap[d.b] ? { x: sx(roomMap[d.b].x + roomMap[d.b].w / 2), y: sy(roomMap[d.b].y + roomMap[d.b].h / 2) } : null;
        if (p1 && p2) {
          svg.appendChild(svgEl("line", { x1: p1.x, y1: p1.y, x2: p2.x, y2: p2.y, stroke: "#244c6d", "stroke-width": 2, "stroke-opacity": 0.78 }));
        }
      }
      for (const r of rooms) {
        svg.appendChild(svgEl("circle", { cx: sx(r.x + r.w / 2), cy: sy(r.y + r.h / 2), r: 4.2, fill: "#244c6d", stroke: "#fff", "stroke-width": 1.2 }));
      }
      svg.appendChild(svgEl("circle", { cx: outsidePos.x, cy: outsidePos.y, r: 5.5, fill: "#c85a32", stroke: "#fff", "stroke-width": 1.4 }));
      const outTxt = svgEl("text", { x: outsidePos.x + 9, y: outsidePos.y + 3, "font-family": "JetBrains Mono, monospace", "font-size": 9, fill: "#c85a32", "font-weight": 600 });
      outTxt.textContent = "OUTSIDE";
      svg.appendChild(outTxt);
    }

    // 7. Architectural Dimension Chains
    if (showDims) {
      const x0 = sx(0), x1 = sx(plot.width);
      const yTop = sy(maxY) - 18;
      svg.appendChild(svgEl("line", { x1: x0, y1: yTop, x2: x1, y2: yTop, stroke: "#5c574e", "stroke-width": 1 }));
      svg.appendChild(svgEl("line", { x1: x0, y1: yTop - 5, x2: x0, y2: yTop + 5, stroke: "#5c574e", "stroke-width": 1 }));
      svg.appendChild(svgEl("line", { x1: x1, y1: yTop - 5, x2: x1, y2: yTop + 5, stroke: "#5c574e", "stroke-width": 1 }));
      const wLabel = svgEl("text", { x: (x0 + x1) / 2, y: yTop - 6, "text-anchor": "middle", "font-family": "JetBrains Mono, monospace", "font-size": 10, fill: "#244c6d" });
      wLabel.textContent = `PLOT WIDTH · ${plot.width.toFixed(1)} m`;
      svg.appendChild(wLabel);

      const xLeft = sx(minX) - 18;
      const yb = sy(0), yt = sy(plot.height);
      svg.appendChild(svgEl("line", { x1: xLeft, y1: yt, x2: xLeft, y2: yb, stroke: "#5c574e", "stroke-width": 1 }));
      svg.appendChild(svgEl("line", { x1: xLeft - 5, y1: yt, x2: xLeft + 5, y2: yt, stroke: "#5c574e", "stroke-width": 1 }));
      svg.appendChild(svgEl("line", { x1: xLeft - 5, y1: yb, x2: xLeft + 5, y2: yb, stroke: "#5c574e", "stroke-width": 1 }));
      const hLabel = svgEl("text", { x: xLeft - 8, y: (yt + yb) / 2, transform: `rotate(-90 ${xLeft - 8} ${(yt + yb) / 2})`, "text-anchor": "middle", "font-family": "JetBrains Mono, monospace", "font-size": 10, fill: "#244c6d" });
      hLabel.textContent = `HEIGHT · ${plot.height.toFixed(1)} m`;
      svg.appendChild(hLabel);
    }
  }

  /* ------------------------------------------------------------------------
     5. SECTION HYDRATION FROM REAL BENCHMARK JSON
     ------------------------------------------------------------------------ */
  function renderInspector() {
    if (!appData) return;
    const planItem = appData.showcase_plans.find((p) => p.key === activePlanKey) || appData.showcase_plans[0];

    document.getElementById("insp-title").textContent = `${planItem.title} — ${planItem.overall_score_pct}% Overall (${planItem.n_violations} violations)`;
    document.getElementById("insp-subtitle").textContent = `${planItem.model} · ${planItem.condition} · Plot ${planItem.plan.plot.width}×${planItem.plan.plot.height} m`;

    const cadSvg = document.getElementById("cad-svg");
    const statusBar = document.getElementById("room-status-bar");
    renderPlanSVG(cadSvg, planItem.plan, {
      widthPx: 700,
      heightPx: 470,
      showGraph: showGraphOverlay,
      showDims: showDimensions,
      onRoomHover: (r, oob) => {
        const area = (r.w * r.h).toFixed(2);
        statusBar.innerHTML = `<strong>${r.id}</strong> (${r.type}) — origin=(${r.x.toFixed(1)}, ${r.y.toFixed(1)}) m, size=${r.w.toFixed(1)}×${r.h.toFixed(1)} m, area=<strong>${area} m²</strong>${oob ? ' · <span style="color:#b43b32">OUTSIDE PLOT BOUNDARY (G3 FAIL)</span>' : ""}`;
      },
    });

    // Layer pills
    document.getElementById("layer-score-pills").innerHTML = [
      ["Geometry", planItem.geometry_score_pct],
      ["Circulation", planItem.circulation_score_pct],
      ["Adjacency", planItem.adjacency_score_pct],
      ["Typology", planItem.typology_score_pct],
    ]
      .map(([name, val]) => `<div class="layer-mini"><small>${name}</small><strong>${val}%</strong></div>`)
      .join("");

    // Violations box
    const vbox = document.getElementById("violations-box");
    if (planItem.violations.length === 0) {
      vbox.className = "violations-box clean";
      vbox.innerHTML = `<strong>Strict Pass Confirmed:</strong> Zero violations across all ${planItem.checks.length} rules.`;
    } else {
      vbox.className = "violations-box dirty";
      vbox.innerHTML = `<strong>${planItem.violations.length} Rule Violation${planItem.violations.length > 1 ? "s" : ""} Caught:</strong><ul>${planItem.violations.map((v) => `<li>${v}</li>`).join("")}</ul>`;
    }

    // Rule checklist grid
    document.getElementById("rule-checklist").innerHTML = planItem.checks
      .map((c) => `<div class="rule-chip ${c.passed ? "pass" : "fail"}"><span>${c.id}</span><span>${c.passed ? "PASS" : "FAIL"}</span></div>`)
      .join("");

    // Raw JSON & Brief tabs
    document.getElementById("json-code").textContent = JSON.stringify(planItem.plan, null, 2);
    document.getElementById("brief-code").textContent = JSON.stringify(planItem.brief, null, 2);

    // Highlight active selector pill
    document.querySelectorAll(".plan-pill").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.key === activePlanKey);
    });
  }

  function renderRuleAuditTable() {
    if (!appData) return;
    const rows = appData.tables.rule_audit.filter((r) => activeRuleLayer === "All" || r.layer === activeRuleLayer);
    const tbody = document.querySelector("#rule-audit-table tbody");
    tbody.innerHTML = rows
      .map((r) => {
        const cls = r.v0_brief_status.toLowerCase();
        return `<tr>
          <td><code>${r.rule_id}</code></td>
          <td>${r.layer}</td>
          <td>${r.applies_to}</td>
          <td>${r.rule_summary}</td>
          <td><span class="audit-pill ${cls}">${r.v0_brief_status}</span></td>
          <td>${r.audit_notes}</td>
        </tr>`;
      })
      .join("");
  }

  function renderStatsTable() {
    if (!appData) return;
    const rows = appData.tables[activeStatsTable] || [];
    const tableEl = document.getElementById("stats-table");
    if (!rows.length) return;
    const cols = Object.keys(rows[0]);
    const head = `<thead><tr>${cols.map((c) => `<th>${c.replace(/_/g, " ")}</th>`).join("")}</tr></thead>`;
    const body = `<tbody>${rows
      .map((row) => `<tr>${cols.map((c) => `<td>${row[c]}</td>`).join("")}</tr>`)
      .join("")}</tbody>`;
    tableEl.innerHTML = head + body;
  }

  function renderSensitivityReadout() {
    if (!appData) return;
    const matches = appData.tables.sensitivity.filter((r) => r.profile === activeSensProfile);
    const host = document.getElementById("sensitivity-readout");
    host.innerHTML = matches
      .map(
        (m) => `<div class="sens-metric">
          <div class="model-name">${m.model}</div>
          <div class="big-num">${m.strict_pass_rate}% <small style="font-size:0.85rem;color:#5c574e">(${m.strict_pass_count}/${m.n})</small></div>
          <div class="mono-muted">Mean rule score: ${m.mean_overall_score}% · Area ±${m.area_tol_pct}% · Overlap ≤${m.overlap_tol_m2}m²</div>
        </div>`
      )
      .join("");
  }

  function hydrateApp(data) {
    appData = data;

    // 1. Render Hero Prototype SVG from clean housing_02_run1
    const heroPlan = data.showcase_plans[0];
    const heroSvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    heroSvg.id = "hero-cad";
    renderPlanSVG(heroSvg, heroPlan.plan, {
      widthPx: 480,
      heightPx: 375,
      showGraph: false,
      showDims: true,
      onRoomHover: (r) => {
        document.getElementById("hero-room-readout").innerHTML = `<strong>${r.id}</strong> (${r.type}): ${r.w.toFixed(1)}×${r.h.toFixed(1)} m = <strong>${(r.w * r.h).toFixed(1)} m²</strong>`;
      },
    });
    document.getElementById("hero-svg-host").appendChild(heroSvg);

    // 2. Plan Selector Pills
    const selHost = document.getElementById("plan-selector");
    selHost.innerHTML = data.showcase_plans
      .map(
        (p) => `<button type="button" class="plan-pill ${p.n_violations === 0 ? "is-pass" : "is-fail"}" data-key="${p.key}">
          <strong>${p.title}</strong>
          <small>${p.badge} · ${p.model}</small>
        </button>`
      )
      .join("");

    selHost.addEventListener("click", (e) => {
      const btn = e.target.closest(".plan-pill");
      if (!btn) return;
      activePlanKey = btn.dataset.key;
      renderInspector();
    });

    // 3. CAD Controls & Ledger Tabs
    document.getElementById("toggle-graph").addEventListener("click", (e) => {
      showGraphOverlay = !showGraphOverlay;
      e.currentTarget.classList.toggle("active", showGraphOverlay);
      e.currentTarget.setAttribute("aria-pressed", String(showGraphOverlay));
      renderInspector();
    });

    document.getElementById("toggle-dims").addEventListener("click", (e) => {
      showDimensions = !showDimensions;
      e.currentTarget.classList.toggle("active", showDimensions);
      e.currentTarget.setAttribute("aria-pressed", String(showDimensions));
      renderInspector();
    });

    document.querySelectorAll(".ledger-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        document.querySelectorAll(".ledger-tab").forEach((t) => t.classList.remove("active"));
        document.querySelectorAll(".ledger-body").forEach((b) => b.classList.remove("active"));
        tab.classList.add("active");
        document.getElementById(`${tab.dataset.tab}-panel`).classList.add("active");
      });
    });

    document.getElementById("copy-json-btn").addEventListener("click", async (e) => {
      const text = document.getElementById("json-code").textContent;
      try {
        await navigator.clipboard.writeText(text);
        e.currentTarget.textContent = "Copied ✓";
        setTimeout(() => (e.target.textContent = "Copy JSON"), 1400);
      } catch {
        e.currentTarget.textContent = "Select & Ctrl+C";
      }
    });

    // 4. 37-Rule Filter Tabs
    const layers = ["All", "Validity", "Geometry", "Circulation", "Adjacency", "Housing", "Museum", "Mall"];
    const filterHost = document.getElementById("rule-filter-tabs");
    filterHost.innerHTML = layers
      .map((l) => `<button type="button" class="filter-pill ${l === "All" ? "active" : ""}" data-layer="${l}">${l}</button>`)
      .join("");
    filterHost.addEventListener("click", (e) => {
      const btn = e.target.closest(".filter-pill");
      if (!btn) return;
      activeRuleLayer = btn.dataset.layer;
      filterHost.querySelectorAll(".filter-pill").forEach((b) => b.classList.toggle("active", b === btn));
      renderRuleAuditTable();
    });

    // 5. Paper Data Table Switcher
    document.getElementById("stats-table-tabs").addEventListener("click", (e) => {
      const btn = e.target.closest(".stats-tab");
      if (!btn) return;
      activeStatsTable = btn.dataset.table;
      document.querySelectorAll(".stats-tab").forEach((b) => b.classList.toggle("active", b === btn));
      renderStatsTable();
    });

    // 6. Sensitivity Profile Switcher
    document.querySelectorAll(".sens-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeSensProfile = btn.dataset.profile;
        document.querySelectorAll(".sens-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderSensitivityReadout();
      });
    });

    renderInspector();
    renderRuleAuditTable();
    renderStatsTable();
    renderSensitivityReadout();
  }

  /* ------------------------------------------------------------------------
     BOOT
     ------------------------------------------------------------------------ */
  document.addEventListener("DOMContentLoaded", () => {
    initPreloader();
    initChrome();
    initLightbox();
    fetch("./data/archbench-data.json")
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then(hydrateApp)
      .catch((err) => {
        console.error("Failed to load archbench-data.json:", err);
      });
  });
})();
