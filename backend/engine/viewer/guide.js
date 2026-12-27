(function () {
  "use strict";

  function qs(id) { return document.getElementById(id); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]; }); }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function dist(ax, ay, bx, by) { var dx = bx - ax, dy = by - ay; return Math.sqrt(dx * dx + dy * dy); }
  function bearingDeg(ax, ay, bx, by) { return (Math.atan2(bx - ax, by - ay) * 180 / Math.PI + 360) % 360; }
  function dirText(b) {
    var dirs = [[0,"north"],[45,"north-east"],[90,"east"],[135,"south-east"],[180,"south"],[225,"south-west"],[270,"west"],[315,"north-west"],[360,"north"]];
    var best = dirs[0], bestD = 999;
    for (var i=0;i<dirs.length;i++){ var d=Math.abs(b-dirs[i][0]); d=Math.min(d,360-d); if(d<bestD){bestD=d; best=dirs[i];}}
    return "Go " + best[1];
  }
  function pointInPoly(x,y,poly){ var inside=false; for(var i=0,j=poly.length-1;i<poly.length;j=i++){var xi=poly[i][0],yi=poly[i][1],xj=poly[j][0],yj=poly[j][1]; var inter=((yi>y)!=(yj>y))&&(x<(xj-xi)*(y-yi)/((yj-yi)||1e-12)+xi); if(inter) inside=!inside;} return inside; }
  function localToScreen(xm, ym, meta){ var ppm=meta.px_per_m; return [(xm-meta.origin_x_m)*ppm, (meta.origin_y_m-ym)*ppm]; }
  function screenToLocal(sx, sy, meta){ var ppm=meta.px_per_m; return [meta.origin_x_m + sx/ppm, meta.origin_y_m - sy/ppm]; }
  function screenArrowDeg(csx,csy,tsx,tsy){ return (Math.atan2(tsy-csy, tsx-csx)*180/Math.PI+360)%360; }
  function fmtTime(d){ function p(n){return n<10?"0"+n:""+n;} return d.getFullYear()+"-"+p(d.getMonth()+1)+"-"+p(d.getDate())+" "+p(d.getHours())+":"+p(d.getMinutes())+":"+p(d.getSeconds()); }
  function uid(){ return "t"+Math.random().toString(36).slice(2,9); }
  function prefersReduced(){ return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches; }

  var dataEl = qs("guide-data");
  if (!dataEl) return;
  var DATA;
  try { DATA = JSON.parse(dataEl.textContent || "{}"); } catch (e) { return; }
  var root = qs("guide-root");
  if (!root) return;

  var CFG = DATA.config || {};
  var GROUND = DATA.ground || {};
  var TARGETS = (DATA.targets || []).map(function(t){ return Object.assign({}, t); });
  var CATS = (DATA.categories || []);
  var CATMAP = {}; CATS.forEach(function(c){ CATMAP[c.id]=c; });
  var ARRIVAL = Number(CFG.arrival_radius_m || 3);
  var EASE = prefersReduced() ? 1 : Number(CFG.arrow_ease || 0.18);
  var PHONE_OFFSET = Number(CFG.phone_offset_px || 28);

  // state
  var state = {
    mode: "2d", // 2d | 3d
    category: "all",
    cursorLocal: null,
    cursorScreen: null,
    hover: false,
    phonePos: {x: 20, y: 20},
    done: {}, // id -> log row
    arrivedId: null,
    lastAction: null,
    log: [],
    anim: null,
    view: {panX:0, panY:0, zoom:1, dragging:false, dragStart:null, panStart:null},
    three: null
  };

  function catTargets(cat){
    return TARGETS.filter(function(t){ return cat === "all" ? true : t.category === cat; });
  }
  function remaining(cat){
    return catTargets(cat).filter(function(t){ return !state.done[t.id]; });
  }
  function nearestRemaining(cat, x, y){
    var rem = remaining(cat);
    var best=null, bestD=1e18;
    for(var i=0;i<rem.length;i++){ var t=rem[i]; var d=dist(x,y,Number(t.x),Number(t.y)); if(d<bestD){ bestD=d; best=t; } }
    if(!best) return null;
    return {target:best, distance_m:bestD, bearing_deg:bearingDeg(x,y,Number(best.x),Number(best.y))};
  }
  function currentArrivedTarget(){
    if(!state.cursorLocal || state.category==="all" && remaining("all").length===0) return null;
    var cat = state.category;
    var rem = remaining(cat);
    for(var i=0;i<rem.length;i++){
      var t=rem[i]; var d=dist(state.cursorLocal.x,state.cursorLocal.y,Number(t.x),Number(t.y));
      var r=Math.max(ARRIVAL, Number(t.radius_m||0));
      var inside = t.polygon_frame_m && t.polygon_frame_m.length>=3 ? pointInPoly(state.cursorLocal.x,state.cursorLocal.y,t.polygon_frame_m) : false;
      if(d<=r || inside) return {target:t, distance_m:d};
    }
    return null;
  }

  // ---------- UI ----------
  root.innerHTML = ''
    + '<div class="guide-toolbar">'
    + '  <div class="group" role="group" aria-label="View mode">'
    + '    <button type="button" class="guide-btn" id="guide2d" aria-pressed="true">2D</button>'
    + '    <button type="button" class="guide-btn" id="guide3d" aria-pressed="false">3D</button>'
    + '  </div>'
    + '  <div class="group" id="guideCats" role="group" aria-label="Category"></div>'
    + '  <div class="group actions-only">'
    + '    <button type="button" class="guide-btn" id="guideReset">Reset</button>'
    + '    <button type="button" class="guide-btn" id="guideUndo">Undo</button>'
    + '    <button type="button" class="guide-btn" id="guideExportCsv">Export log CSV</button>'
    + '    <button type="button" class="guide-btn" id="guideExportJson">Export log JSON</button>'
    + '  </div>'
    + '</div>'
    + '<div class="guide-map-shell" id="guideShell">'
    + '  <div class="guide-map" id="guideMap" tabindex="0" aria-label="Walk-through map. Use arrow keys to move position, Enter to act."></div>'
    + '  <div class="guide-phone hidden" id="guidePhone" aria-hidden="true">'
    + '    <div class="screen">'
    + '      <div class="chip"><span class="dot" id="phoneDot"></span><span id="phoneCat">All places</span></div>'
    + '      <div class="arrow-wrap"><svg class="arrow" id="phoneArrow" viewBox="0 0 100 100"><defs><marker id="ah" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6 z" fill="#1f7a4a"/></marker></defs><circle cx="50" cy="50" r="34" fill="none" stroke="#d7e2d3" stroke-width="2"/><line id="phoneArrowLine" x1="50" y1="50" x2="50" y2="16" stroke="#1f7a4a" stroke-width="6" stroke-linecap="round" marker-end="url(#ah)"/><circle cx="50" cy="50" r="4" fill="#1f7a4a"/></svg></div>'
    + '      <div class="dist" id="phoneDist">--</div>'
    + '      <div class="dir" id="phoneDir">Select a category</div>'
    + '      <div class="progress" id="phoneProg">0 of 0</div>'
    + '      <div class="msg" id="phoneMsg">Move over the map.</div>'
    + '      <div class="compass" id="phoneCompass">N ^</div>'
    + '    </div>'
    + '  </div>'
    + '</div>'
    + '<div class="guide-status" id="guideStatus" aria-live="polite">Select a category to start.</div>'
    + '<div class="guide-note" id="guideNote"></div>'
    + '<div class="guide-legend" id="guideLegend"></div>'
    + '<div class="guide-log"><h3 style="margin:10px 0 6px">Task log</h3><div id="guideLog"></div></div>';

  var mapEl = qs("guideMap");
  var shell = qs("guideShell");
  var phone = qs("guidePhone");
  var statusEl = qs("guideStatus");
  var logEl = qs("guideLog");
  var noteEl = qs("guideNote");
  var legendEl = qs("guideLegend");

  // note
  var notes = (DATA.notes || []).slice();
  if (GROUND && GROUND.is_approximate) notes.push("Approximate placement: position error is larger.");
  if (DATA.position_error_m != null) notes.push("Position error about " + Number(DATA.position_error_m).toFixed(1) + " m.");
  noteEl.textContent = notes.join(" ");

  // legend
  legendEl.innerHTML = CATS.map(function(c){
    return '<span><span class="swatch pattern-'+esc(c.pattern||"dots")+'" style="background-color:'+esc(c.color||"#888")+'"></span>'+esc(c.label)+'</span>';
  }).join('') + '<span><span class="swatch" style="background:#6b7d67"></span>Boundary</span>';

  // categories toolbar
  var catsEl = qs("guideCats");
  function makeCatBtn(id, label, color, pattern, icon){
    var b=document.createElement("button"); b.type="button"; b.className="guide-btn"; b.dataset.cat=id; b.setAttribute("aria-pressed", id==="all"?"true":"false");
    b.innerHTML = (id!=="all"?'<span class="swatch pattern-'+esc(pattern||"dots")+'" style="background-color:'+esc(color||"#888")+'"></span>':'') +
      '<span class="lbl">'+esc(label)+'</span> <span class="count" id="count-'+esc(id)+'"></span> <span class="tick" id="tick-'+esc(id)+'"></span>';
    b.addEventListener("click", function(){ selectCategory(id); });
    return b;
  }
  catsEl.appendChild(makeCatBtn("all","All","","",""));
  CATS.forEach(function(c){ catsEl.appendChild(makeCatBtn(c.id, c.label, c.color, c.pattern, c.icon)); });

  function updateCounts(){
    function setCount(id){
      var rem = remaining(id); var total = catTargets(id).length;
      var ce = qs("count-"+id); var te = qs("tick-"+id);
      if(ce) ce.textContent = total ? ("(" + rem.length + "/" + total + ")") : "(0)";
      if(te) te.textContent = (total>0 && rem.length===0) ? "[done]" : "";
      var btn = catsEl.querySelector('[data-cat="'+id+'"]');
      if(btn) btn.disabled = (id!=="all" && total===0);
    }
    setCount("all");
    CATS.forEach(function(c){ setCount(c.id); });
  }

  // ---------- 2D canvas ----------
  var canvas = document.createElement("canvas");
  canvas.className = "guide-2d";
  mapEl.appendChild(canvas);
  var ctx = canvas.getContext("2d");
  var groundImg = null;
  var groundReady = false;

  function loadGround(){
    if(!GROUND || !GROUND.image) { groundReady = false; draw(); return; }
    // In the report, ground.png is a relative sibling file. Also we support data URI.
    var src = GROUND.data_uri || GROUND.image_path || GROUND.image || "ground.png";
    groundImg = new Image();
    groundImg.onload = function(){ groundReady = true; fitView(); draw(); };
    groundImg.onerror = function(){ groundReady = false; draw(); };
    groundImg.src = src;
  }

  function resizeCanvas(){
    var r = mapEl.getBoundingClientRect();
    var dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(300, Math.floor(r.width * dpr));
    canvas.height = Math.max(300, Math.floor(r.height * dpr));
    ctx.setTransform(dpr,0,0,dpr,0,0);
    draw();
  }

  function fitView(){
    if(!GROUND || !GROUND.width_px) return;
    var r = mapEl.getBoundingClientRect();
    var w = r.width, h = r.height;
    var gw = GROUND.width_px, gh = GROUND.height_px;
    var pad = 24;
    var z = Math.min((w-pad*2)/gw, (h-pad*2)/gh);
    state.view.zoom = clamp(z, 0.05, 20);
    state.view.panX = (w - gw*state.view.zoom)/2;
    state.view.panY = (h - gh*state.view.zoom)/2;
  }

  function worldToView(sx, sy){ return [sx*state.view.zoom + state.view.panX, sy*state.view.zoom + state.view.panY]; }
  function viewToWorld(vx, vy){ return [(vx-state.view.panX)/state.view.zoom, (vy-state.view.panY)/state.view.zoom]; }

  function draw(){
    var r = mapEl.getBoundingClientRect();
    var w=r.width, h=r.height;
    ctx.save(); ctx.setTransform(window.devicePixelRatio||1,0,0,window.devicePixelRatio||1,0,0);
    ctx.clearRect(0,0,w,h);
    // background
    ctx.fillStyle = "#dfe7d8"; ctx.fillRect(0,0,w,h);
    ctx.translate(state.view.panX, state.view.panY);
    ctx.scale(state.view.zoom, state.view.zoom);
    if(groundReady && groundImg){
      ctx.drawImage(groundImg, 0, 0, GROUND.width_px, GROUND.height_px);
    } else if (GROUND && GROUND.width_px) {
      ctx.fillStyle = "#e8efe1"; ctx.fillRect(0,0,GROUND.width_px,GROUND.height_px);
      // polygon
      var poly = GROUND.polygon_frame_m || [];
      if(poly.length>=3){
        ctx.beginPath();
        for(var i=0;i<poly.length;i++){ var p=localToScreen(poly[i][0],poly[i][1],GROUND); if(i===0) ctx.moveTo(p[0],p[1]); else ctx.lineTo(p[0],p[1]); }
        ctx.closePath(); ctx.fillStyle="#d9e6c9"; ctx.fill(); ctx.strokeStyle="#6b7d67"; ctx.lineWidth=2/state.view.zoom; ctx.stroke();
      }
    }
    // boundary
    var poly = (GROUND && GROUND.polygon_frame_m) || [];
    if(poly.length>=3){
      ctx.beginPath();
      for(var i=0;i<poly.length;i++){ var p=localToScreen(poly[i][0],poly[i][1],GROUND); if(i===0) ctx.moveTo(p[0],p[1]); else ctx.lineTo(p[0],p[1]); }
      ctx.closePath(); ctx.strokeStyle="#6b7d67"; ctx.lineWidth=2/state.view.zoom; ctx.stroke();
    }

    // targets: ONLY show when arrived or done (never in default state)
    drawTargets(ctx);

    // cursor position marker (small crosshair) when hovering
    if(state.cursorLocal && state.hover && GROUND && GROUND.width_px){
      var sp = localToScreen(state.cursorLocal.x, state.cursorLocal.y, GROUND);
      ctx.strokeStyle="rgba(30,40,30,0.6)"; ctx.lineWidth=1.5/state.view.zoom;
      ctx.beginPath(); ctx.moveTo(sp[0]-8/state.view.zoom,sp[1]); ctx.lineTo(sp[0]+8/state.view.zoom,sp[1]); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(sp[0],sp[1]-8/state.view.zoom); ctx.lineTo(sp[0],sp[1]+8/state.view.zoom); ctx.stroke();
    }

    ctx.restore();

    // overlays in screen space
    drawScaleBar(ctx, w, h);
    drawNorthArrow(ctx, w, h);
  }

  function drawTargets(ctx){
    if(!GROUND || !GROUND.width_px) return;
    // draw done markers and arrived marker only
    var showIds = {};
    Object.keys(state.done).forEach(function(id){ showIds[id]="done"; });
    if(state.arrivedId && !state.done[state.arrivedId]) showIds[state.arrivedId] = "arrived";
    // also show anim target
    if(state.anim && state.anim.targetId) showIds[state.anim.targetId] = state.anim.phase || "arrived";

    Object.keys(showIds).forEach(function(id){
      var t = TARGETS.find(function(x){ return x.id===id; }); if(!t) return;
      var sp = localToScreen(Number(t.x), Number(t.y), GROUND);
      var rpx = Math.max(ARRIVAL, Number(t.radius_m||ARRIVAL)) * GROUND.px_per_m;
      var cat = CATMAP[t.category] || {color:"#888",pattern:"dots"};
      var st = showIds[id];

      if(st === "arrived" || st === "acting"){
        // soft outline fades in
        ctx.save();
        ctx.globalAlpha = 0.25;
        ctx.fillStyle = cat.color || "#888";
        ctx.beginPath(); ctx.arc(sp[0], sp[1], rpx, 0, Math.PI*2); ctx.fill();
        ctx.globalAlpha = 0.9;
        ctx.strokeStyle = cat.color || "#888";
        ctx.lineWidth = 2.5/state.view.zoom;
        if((cat.pattern||"") === "diagonal") ctx.setLineDash([6/state.view.zoom,4/state.view.zoom]);
        else if((cat.pattern||"") === "drops") ctx.setLineDash([2/state.view.zoom,4/state.view.zoom]);
        else if((cat.pattern||"") === "grid") ctx.setLineDash([4/state.view.zoom,2/state.view.zoom,1/state.view.zoom,2/state.view.zoom]);
        else ctx.setLineDash([3/state.view.zoom,3/state.view.zoom]);
        ctx.beginPath(); ctx.arc(sp[0], sp[1], rpx, 0, Math.PI*2); ctx.stroke();
        ctx.setLineDash([]);
        ctx.restore();
      }

      if(state.done[id]){
        drawDoneMarker(ctx, sp[0], sp[1], rpx, t, cat);
      }

      if(state.anim && state.anim.targetId===id){
        drawAnimation(ctx, sp[0], sp[1], rpx, t, cat);
      }
    });
  }

  function drawDoneMarker(ctx, x,y,rpx,t,cat){
    ctx.save();
    var kind = (cat.animation||"seen_ring");
    if(kind === "water"){
      // wet tint that stays
      ctx.globalAlpha = 0.28;
      ctx.fillStyle = "#2f78b8";
      ctx.beginPath(); ctx.arc(x,y,rpx,0,Math.PI*2); ctx.fill();
      ctx.globalAlpha = 0.85;
      ctx.strokeStyle = "#2f78b8"; ctx.lineWidth=2/state.view.zoom;
      ctx.setLineDash([2/state.view.zoom,3/state.view.zoom]);
      ctx.beginPath(); ctx.arc(x,y,rpx,0,Math.PI*2); ctx.stroke();
      ctx.setLineDash([]);
      // droplet icon
      ctx.fillStyle = "#2f78b8";
      ctx.beginPath(); ctx.moveTo(x, y-8/state.view.zoom); ctx.quadraticCurveTo(x+7/state.view.zoom,y+2/state.view.zoom,x,y+8/state.view.zoom); ctx.quadraticCurveTo(x-7/state.view.zoom,y+2/state.view.zoom,x,y-8/state.view.zoom); ctx.fill();
    } else if(kind === "check_ring"){
      ctx.globalAlpha = 0.18; ctx.fillStyle = cat.color; ctx.beginPath(); ctx.arc(x,y,rpx,0,Math.PI*2); ctx.fill();
      ctx.globalAlpha = 0.9; ctx.strokeStyle = cat.color; ctx.lineWidth=2/state.view.zoom;
      ctx.setLineDash([6/state.view.zoom,4/state.view.zoom]); ctx.beginPath(); ctx.arc(x,y,rpx,0,Math.PI*2); ctx.stroke(); ctx.setLineDash([]);
      // check mark
      ctx.strokeStyle = cat.color; ctx.lineWidth=2.5/state.view.zoom; ctx.beginPath();
      ctx.moveTo(x-6/state.view.zoom,y); ctx.lineTo(x-2/state.view.zoom,y+5/state.view.zoom); ctx.lineTo(x+7/state.view.zoom,y-6/state.view.zoom); ctx.stroke();
    } else {
      ctx.globalAlpha = 0.16; ctx.fillStyle = "#4ca86a"; ctx.beginPath(); ctx.arc(x,y,rpx,0,Math.PI*2); ctx.fill();
      ctx.globalAlpha = 0.85; ctx.strokeStyle = "#4ca86a"; ctx.lineWidth=2/state.view.zoom;
      ctx.setLineDash([3/state.view.zoom,3/state.view.zoom]); ctx.beginPath(); ctx.arc(x,y,rpx,0,Math.PI*2); ctx.stroke(); ctx.setLineDash([]);
      ctx.fillStyle = "#4ca86a"; ctx.font = (12/state.view.zoom)+"px sans-serif"; ctx.textAlign="center"; ctx.textBaseline="middle"; ctx.fillText("OK", x, y);
    }
    ctx.restore();
  }

  function drawAnimation(ctx,x,y,rpx,t,cat){
    var a = state.anim; if(!a) return;
    var p = clamp((Date.now()-a.start)/a.duration, 0, 1);
    ctx.save();
    if(a.type === "water"){
      // falling drops
      var drops = 10;
      for(var i=0;i<drops;i++){
        var dy = (p*1.4 - i*0.08);
        if(dy<0 || dy>1.1) continue;
        var dx = (Math.sin(i*1.7)*0.4) * rpx;
        var yy = y - rpx*1.2 + dy*rpx*1.6;
        ctx.globalAlpha = 0.7*(1-Math.abs(dy-0.5));
        ctx.fillStyle = "#4aa3df";
        ctx.beginPath(); ctx.ellipse(x+dx, yy, 2.5/state.view.zoom, 4/state.view.zoom, 0, 0, Math.PI*2); ctx.fill();
      }
      // ripples
      ctx.globalAlpha = 0.35*(1-p);
      ctx.strokeStyle = "#5ab0e8"; ctx.lineWidth=2/state.view.zoom;
      ctx.beginPath(); ctx.arc(x,y,rpx*0.3 + p*rpx*0.7,0,Math.PI*2); ctx.stroke();
      ctx.beginPath(); ctx.arc(x,y,rpx*0.1 + p*rpx*0.5,0,Math.PI*2); ctx.stroke();
      // settling wet tint
      ctx.globalAlpha = 0.22*p;
      ctx.fillStyle = "#2f78b8"; ctx.beginPath(); ctx.arc(x,y,rpx,0,Math.PI*2); ctx.fill();
    } else {
      // check/seen ring pulse
      ctx.globalAlpha = 0.25*(1-p);
      ctx.strokeStyle = cat.color || "#4ca86a"; ctx.lineWidth=3/state.view.zoom;
      ctx.beginPath(); ctx.arc(x,y,rpx*(0.7+0.5*p),0,Math.PI*2); ctx.stroke();
      ctx.globalAlpha = 0.15 + 0.15*p;
      ctx.fillStyle = cat.color || "#4ca86a"; ctx.beginPath(); ctx.arc(x,y,rpx,0,Math.PI*2); ctx.fill();
    }
    ctx.restore();
  }

  function drawScaleBar(ctx,w,h){
    if(!GROUND || !GROUND.px_per_m) return;
    var ppm = GROUND.px_per_m * state.view.zoom;
    var targetPx = 120;
    var meters = targetPx / ppm;
    var nice = [1,2,5,10,20,50,100,200,500];
    var m = nice[0]; for(var i=0;i<nice.length;i++){ if(Math.abs(nice[i]-meters) < Math.abs(m-meters)) m=nice[i]; }
    var bar = m * ppm;
    var x=16, y=h-20;
    ctx.save(); ctx.setTransform(window.devicePixelRatio||1,0,0,window.devicePixelRatio||1,0,0);
    ctx.fillStyle="rgba(255,255,255,0.8)"; ctx.fillRect(x-6,y-16,bar+12,28);
    ctx.strokeStyle="#223"; ctx.lineWidth=2; ctx.beginPath(); ctx.moveTo(x,y); ctx.lineTo(x+bar,y); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(x,y-5); ctx.lineTo(x,y+5); ctx.moveTo(x+bar,y-5); ctx.lineTo(x+bar,y+5); ctx.stroke();
    ctx.fillStyle="#223"; ctx.font="12px sans-serif"; ctx.fillText(m+" m", x+4, y-4);
    ctx.restore();
  }
  function drawNorthArrow(ctx,w,h){
    var x=w-28, y=36;
    ctx.save(); ctx.setTransform(window.devicePixelRatio||1,0,0,window.devicePixelRatio||1,0,0);
    ctx.fillStyle="rgba(255,255,255,0.8)"; ctx.beginPath(); ctx.arc(x,y,16,0,Math.PI*2); ctx.fill();
    ctx.fillStyle="#223"; ctx.beginPath(); ctx.moveTo(x,y-12); ctx.lineTo(x+5,y+6); ctx.lineTo(x,y+2); ctx.lineTo(x-5,y+6); ctx.closePath(); ctx.fill();
    ctx.font="bold 11px sans-serif"; ctx.textAlign="center"; ctx.fillText("N", x, y+15);
    ctx.restore();
  }

  // ---------- phone / guidance ----------
  function updatePhone(){
    if(!state.hover || !state.cursorLocal || !GROUND || !GROUND.width_px){
      phone.classList.add("hidden"); return;
    }
    phone.classList.remove("hidden");
    var cat = state.category;
    var rem = remaining(cat);
    var total = catTargets(cat).length;
    var doneCount = total - rem.length;
    var near = nearestRemaining(cat, state.cursorLocal.x, state.cursorLocal.y);
    var arrived = currentArrivedTarget();
    var catObj = cat==="all" ? {label:"All places", color:"#5f7a5a"} : (CATMAP[cat] || {label:cat,color:"#888"});

    qs("phoneCat").textContent = catObj.label;
    qs("phoneDot").style.background = catObj.color || "#888";
    qs("phoneProg").textContent = total ? (Math.min(doneCount+ (arrived?1:0), total) + " of " + total) : "0 of 0";
    qs("phoneCompass").textContent = "N is up on this map";

    if(cat !== "all" && total === 0){
      qs("phoneDist").textContent = "--";
      qs("phoneDir").textContent = "No places for this";
      qs("phoneMsg").textContent = "None found in this survey.";
      setArrow(null);
      announce("None found in this survey for " + catObj.label);
      positionPhone();
      return;
    }

    if(arrived){
      var t = arrived.target; var tcat = CATMAP[t.category] || catObj;
      qs("phoneCat").textContent = tcat.label;
      qs("phoneDot").style.background = tcat.color || "#888";
      qs("phoneDist").textContent = "0 m";
      qs("phoneDir").textContent = "You are here";
      qs("phoneMsg").textContent = (tcat.arrival_text || "You are here.") + " (" + (tcat.action_text||"Click") + ")";
      setArrow(null);
      state.arrivedId = t.id;
      announce("Arrived. " + (tcat.arrival_text||"You are here."));
      positionPhone();
      return;
    }
    state.arrivedId = null;
    if(near){
      var d = near.distance_m;
      qs("phoneDist").textContent = (d < 10 ? d.toFixed(1) : Math.round(d).toString()) + " m";
      qs("phoneDir").textContent = dirText(near.bearing_deg);
      var msg = "Follow the arrow.";
      if(cat==="all") msg = "Nearest place: " + ((CATMAP[near.target.category]||{}).label || near.target.category) + ".";
      else msg = "Go to the next place.";
      qs("phoneMsg").textContent = msg;
      setArrowToward(near.target);
      announce(qs("phoneDir").textContent + ", " + qs("phoneDist").textContent + ".");
    } else {
      qs("phoneDist").textContent = "Done";
      qs("phoneDir").textContent = "All places done";
      qs("phoneMsg").textContent = total? "All places done." : "Select a category.";
      setArrow(null);
      announce("All places done.");
    }
    positionPhone();
  }

  function setArrow(angleDeg){
    var line = qs("phoneArrowLine");
    if(angleDeg == null){ line.setAttribute("opacity","0.15"); line.setAttribute("transform","rotate(0 50 50)"); return; }
    line.setAttribute("opacity","1");
    // phone arrow: 0 deg means up on phone screen. screenArrowDeg 0=right,90=down.
    // convert screen angle to phone-up angle: up = -90 in screen coords
    var rot = angleDeg + 90;
    line.setAttribute("transform","rotate("+rot+" 50 50)");
  }

  function setArrowToward(target){
    if(!state.cursorLocal || !GROUND) { setArrow(null); return; }
    // compute in screen space of the current 2D view for accuracy
    if(state.mode === "3d" && state.three && state.three.projectToScreen){
      var p1 = state.three.projectToScreen(state.cursorLocal.x, state.cursorLocal.y);
      var p2 = state.three.projectToScreen(Number(target.x), Number(target.y));
      if(p1 && p2){ setArrow(screenArrowDeg(p1.x,p1.y,p2.x,p2.y)); return; }
    }
    var c = localToScreen(state.cursorLocal.x, state.cursorLocal.y, GROUND);
    var t = localToScreen(Number(target.x), Number(target.y), GROUND);
    setArrow(screenArrowDeg(c[0],c[1],t[0],t[1]));
  }

  function positionPhone(){
    if(!state.cursorScreen) return;
    var shellR = shell.getBoundingClientRect();
    var pw = 140, ph = 230;
    var x = state.cursorScreen.x + PHONE_OFFSET;
    var y = state.cursorScreen.y + PHONE_OFFSET;
    if(x + pw > shellR.width - 8) x = state.cursorScreen.x - pw - 10;
    if(y + ph > shellR.height - 8) y = state.cursorScreen.y - ph - 10;
    if(x < 8) x = 8; if(y < 8) y = 8;
    // ease
    state.phonePos.x += (x - state.phonePos.x) * EASE;
    state.phonePos.y += (y - state.phonePos.y) * EASE;
    phone.style.left = Math.round(state.phonePos.x) + "px";
    phone.style.top = Math.round(state.phonePos.y) + "px";
  }

  var lastAnnounce = "";
  function announce(msg){ if(msg===lastAnnounce) return; lastAnnounce=msg; statusEl.textContent = msg; }

  // ---------- interaction / state machine ----------
  function selectCategory(cat){
    state.category = cat;
    catsEl.querySelectorAll(".guide-btn[data-cat]").forEach(function(b){ b.setAttribute("aria-pressed", b.dataset.cat===cat?"true":"false"); b.classList.toggle("active", b.dataset.cat===cat); });
    updatePhone(); draw();
  }

  function getLocalFromEvent(e){
    var r = mapEl.getBoundingClientRect();
    var vx = e.clientX - r.left; var vy = e.clientY - r.top;
    state.cursorScreen = {x:vx, y:vy};
    if(state.mode === "3d" && state.three && state.three.pickLocal){
      var loc = state.three.pickLocal(vx, vy, r.width, r.height);
      if(loc) return {x:loc.x, y:loc.y};
      return null;
    }
    var w = viewToWorld(vx, vy);
    if(!GROUND) return null;
    return {x: GROUND.origin_x_m + w[0]/GROUND.px_per_m, y: GROUND.origin_y_m - w[1]/GROUND.px_per_m};
  }

  function handleMove(e){
    state.hover = true;
    var loc = getLocalFromEvent(e);
    if(loc) state.cursorLocal = loc;
    updatePhone();
    // do not redraw heavily on move except 3D hover marker
    if(state.mode === "2d") draw();
  }

  function handleLeave(){ state.hover=false; phone.classList.add("hidden"); draw(); }

  function handleClick(e){
    if(state.view.didDrag) { state.view.didDrag=false; return; }
    var loc = getLocalFromEvent(e);
    if(loc) state.cursorLocal = loc;
    if(!state.cursorLocal) return;
    var arrived = currentArrivedTarget();
    if(!arrived){
      var cat = state.category;
      if(cat !== "all" && remaining(cat).length > 0){
        qs("phoneMsg").textContent = "Move closer to the place first.";
        announce("Move closer to the place first.");
        updatePhone();
      }
      return;
    }
    activateTarget(arrived.target);
  }

  function activateTarget(t){
    if(state.done[t.id]) return;
    var cat = CATMAP[t.category] || {action_text:"Mark as done", done_text:"Marked done", animation:"seen_ring"};
    // animation
    state.anim = {targetId:t.id, type:cat.animation||"seen_ring", start:Date.now(), duration: prefersReduced()?250:1200, phase:"acting"};
    state.lastAction = {type:"done", targetId:t.id};
    // log row
    var row = {
      time: fmtTime(new Date()),
      category: t.category,
      label: cat.label || t.category,
      place_id: t.id,
      action: cat.done_text || "Marked done",
      x: Number(t.x).toFixed(2),
      y: Number(t.y).toFixed(2),
      position_error_m: (t.position_error_m == null ? "unknown" : Number(t.position_error_m).toFixed(1))
    };
    state.log.push(row);
    state.done[t.id] = row;
    renderLog();
    updateCounts();
    // after animation mark done visually and go next
    var finish = function(){
      state.anim = null;
      state.arrivedId = null;
      updatePhone(); draw();
      // auto-select next by keeping category; nearestRemaining handles it
      var rem = remaining(state.category);
      if(rem.length===0) { announce("All places done."); updatePhone(); }
      else { announce("Done. Next place."); updatePhone(); }
    };
    if(prefersReduced()) { setTimeout(finish, 250); }
    else { animateUntil(finish); }
    draw(); updatePhone();
  }

  function animateUntil(done){
    var step = function(){
      draw(); updatePhone();
      if(!state.anim) return;
      if(Date.now() - state.anim.start >= state.anim.duration){ done(); return; }
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  function undoLast(){
    var last = state.lastAction;
    if(!last || last.type!=="done") return;
    var id = last.targetId;
    delete state.done[id];
    // remove last matching log row
    for(var i=state.log.length-1;i>=0;i--){ if(state.log[i].place_id===id){ state.log.splice(i,1); break; } }
    state.lastAction = null;
    renderLog(); updateCounts(); updatePhone(); draw();
  }

  function resetAll(){
    state.done = {}; state.log = []; state.lastAction=null; state.anim=null; state.arrivedId=null;
    renderLog(); updateCounts(); updatePhone(); draw();
  }

  function renderLog(){
    if(state.log.length===0){ logEl.innerHTML = '<div class="guide-empty">No actions yet.</div>'; return; }
    var h = '<div class="table-wrap"><table><thead><tr><th>Time</th><th>Category</th><th>Place</th><th>Action</th><th>Position error (m)</th></tr></thead><tbody>';
    for(var i=0;i<state.log.length;i++){ var r=state.log[i]; h += '<tr><td>'+esc(r.time)+'</td><td>'+esc(r.label)+'</td><td>'+esc(r.place_id)+'</td><td>'+esc(r.action)+'</td><td class="num">'+esc(r.position_error_m)+'</td></tr>'; }
    h += '</tbody></table></div>';
    logEl.innerHTML = h;
  }

  function downloadBlob(name, mime, content){
    var blob = new Blob([content], {type:mime});
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function(){ URL.revokeObjectURL(a.href); }, 1000);
  }
  function exportCsv(){
    var cols = ["time","category","place_id","action","x_m","y_m","position_error_m"];
    var lines = [cols.join(",")];
    state.log.forEach(function(r){
      var vals = [r.time,r.category,r.place_id,r.action,r.x,r.y,r.position_error_m];
      lines.push(vals.map(function(v){ v=String(v==null?"":v); return /[",\n]/.test(v)? '"'+v.replace(/"/g,'""')+'"' : v; }).join(","));
    });
    downloadBlob("walkthrough_log.csv","text/csv;charset=utf-8", lines.join("\n"));
  }
  function exportJson(){
    downloadBlob("walkthrough_log.json","application/json;charset=utf-8", JSON.stringify({log:state.log, exported_at:new Date().toISOString(), note:"On-screen task ticks only. No equipment was operated."}, null, 2));
  }

  // keyboard
  mapEl.addEventListener("keydown", function(e){
    if(!state.cursorLocal && GROUND && GROUND.polygon_frame_m && GROUND.polygon_frame_m.length){
      // start at polygon centroid
      var xs=0,ys=0,n=GROUND.polygon_frame_m.length; for(var i=0;i<n;i++){xs+=GROUND.polygon_frame_m[i][0]; ys+=GROUND.polygon_frame_m[i][1];}
      state.cursorLocal = {x:xs/n,y:ys/n};
    }
    if(!state.cursorLocal) return;
    var step = Math.max(0.5, (1.0/(GROUND.px_per_m||20))*40);
    if(e.key==="ArrowUp"){ state.cursorLocal.y += step; e.preventDefault(); }
    else if(e.key==="ArrowDown"){ state.cursorLocal.y -= step; e.preventDefault(); }
    else if(e.key==="ArrowLeft"){ state.cursorLocal.x -= step; e.preventDefault(); }
    else if(e.key==="ArrowRight"){ state.cursorLocal.x += step; e.preventDefault(); }
    else if(e.key==="Enter" || e.key===" "){
      var arrived = currentArrivedTarget(); if(arrived) activateTarget(arrived.target); else { announce("Move closer to the place first."); updatePhone(); }
      e.preventDefault();
      return;
    } else { return; }
    state.hover = true;
    // update screen pos approx for phone placement
    if(state.mode==="2d"){
      var sp = localToScreen(state.cursorLocal.x, state.cursorLocal.y, GROUND);
      var v = worldToView(sp[0], sp[1]);
      state.cursorScreen = {x:v[0], y:v[1]};
    }
    updatePhone(); draw();
  });

  // mouse pan/zoom 2D
  mapEl.addEventListener("pointerdown", function(e){
    if(state.mode!=="2d") return;
    mapEl.setPointerCapture(e.pointerId);
    state.view.dragging=true; state.view.didDrag=false;
    state.view.dragStart={x:e.clientX,y:e.clientY}; state.view.panStart={x:state.view.panX,y:state.view.panY};
  });
  mapEl.addEventListener("pointermove", function(e){
    if(state.mode==="2d" && state.view.dragging){
      var dx=e.clientX-state.view.dragStart.x, dy=e.clientY-state.view.dragStart.y;
      if(Math.abs(dx)>3 || Math.abs(dy)>3) state.view.didDrag=true;
      state.view.panX = state.view.panStart.x + dx;
      state.view.panY = state.view.panStart.y + dy;
      draw();
      // also update hover position
      handleMove(e);
      return;
    }
    handleMove(e);
  });
  mapEl.addEventListener("pointerup", function(e){
    if(state.mode==="2d" && state.view.dragging){
      state.view.dragging=false;
    }
  });
  mapEl.addEventListener("click", handleClick);
  mapEl.addEventListener("mouseleave", handleLeave);
  mapEl.addEventListener("wheel", function(e){
    if(state.mode!=="2d") return;
    e.preventDefault();
    var r = mapEl.getBoundingClientRect();
    var mx=e.clientX-r.left, my=e.clientY-r.top;
    var before = viewToWorld(mx,my);
    var factor = Math.exp(-e.deltaY * 0.0015);
    state.view.zoom = clamp(state.view.zoom * factor, 0.05, 30);
    state.view.panX = mx - before[0]*state.view.zoom;
    state.view.panY = my - before[1]*state.view.zoom;
    draw();
  }, {passive:false});

  // buttons
  qs("guide2d").addEventListener("click", function(){ setMode("2d"); });
  qs("guide3d").addEventListener("click", function(){ setMode("3d"); });
  var gt=qs("guideTop"); var gr=qs("guide3dReset");
  if(gt) gt.addEventListener("click",function(){ if(state.three){ state.three.orbit.panX=0; state.three.orbit.panY=0; state.three.orbit.phi=0.35; state.three.updateCamera(); state.three.render(); }});
  if(gr) gr.addEventListener("click",function(){ if(state.three){ state.three.orbit.panX=0; state.three.orbit.panY=0; state.three.orbit.radius=state.three.span*Number(CFG.camera_distance_factor||1.6); state.three.orbit.phi=Number(CFG.camera_tilt_deg||45)*Math.PI/180; state.three.updateCamera(); state.three.render(); }});
  qs("guideReset").addEventListener("click", resetAll);
  qs("guideUndo").addEventListener("click", undoLast);
  qs("guideExportCsv").addEventListener("click", exportCsv);
  qs("guideExportJson").addEventListener("click", exportJson);

  // ---------- 3D (optional) ----------
  function setMode(mode){
    if(mode === "3d" && !can3d()){
      announce("3D view is not available here.");
      return;
    }
    state.mode = mode; var gt=qs('guideTop'); var gr=qs('guide3dReset'); if(gt) gt.style.display = mode==='3d'?'':'none'; if(gr) gr.style.display = mode==='3d'?'':'none';
    qs("guide2d").setAttribute("aria-pressed", mode==="2d"?"true":"false");
    qs("guide3d").setAttribute("aria-pressed", mode==="3d"?"true":"false");
    if(mode==="3d"){ enable3d(); } else { disable3d(); }
    draw(); updatePhone();
  }

  function can3d(){
    if(!window.THREE) return false;
    try {
      var c = document.createElement("canvas");
      return !!(window.WebGLRenderingContext && (c.getContext("webgl") || c.getContext("experimental-webgl")));
    } catch(e){ return false; }
  }

  function disable3d(){
    if(state.three && state.three.dom){ state.three.dom.style.display="none"; }
    canvas.style.display="block";
  }

  function enable3d(){
    canvas.style.display="none";
    if(state.three){ state.three.dom.style.display="block"; state.three.render(); return; }
    if(!window.THREE || !GROUND) return;
    var THREE = window.THREE;
    var r = mapEl.getBoundingClientRect();
    var renderer = new THREE.WebGLRenderer({antialias:true, alpha:false});
    renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));
    renderer.setSize(r.width, r.height);
    renderer.domElement.className = "guide-three";
    renderer.domElement.style.display="block";
    mapEl.appendChild(renderer.domElement);

    var scene = new THREE.Scene();
    scene.background = new THREE.Color(0xdfe7d8);
    var camera = new THREE.PerspectiveCamera(50, r.width/r.height, 0.1, 5000);
    var cxm = (GROUND.extent_m[0]+GROUND.extent_m[2])/2;
    var cym = (GROUND.extent_m[1]+GROUND.extent_m[3])/2;
    var span = Math.max(GROUND.extent_m[2]-GROUND.extent_m[0], GROUND.extent_m[3]-GROUND.extent_m[1]);
    var distCam = span * Number(CFG.camera_distance_factor||1.6);
    var tiltDeg = Number(CFG.camera_tilt_deg==null?0:CFG.camera_tilt_deg);
    var tilt = tiltDeg * Math.PI/180;
    if (tiltDeg <= 1) { camera.position.set(cxm, cym, distCam); camera.up.set(0,1,0); }
    else { camera.position.set(cxm, cym - Math.cos(tilt)*distCam, Math.sin(tilt)*distCam); camera.up.set(0,0,1); }
    camera.lookAt(cxm, cym, 0);

    var amb = new THREE.AmbientLight(0xffffff, 0.85); scene.add(amb);
    var dir = new THREE.DirectionalLight(0xffffff, 0.65); dir.position.set(cxm-20,cym-20,80); scene.add(dir);

    // ground
    var gw = GROUND.extent_m[2]-GROUND.extent_m[0];
    var gh = GROUND.extent_m[3]-GROUND.extent_m[1];
    var ggeo = new THREE.PlaneGeometry(gw, gh);
    var tex = null;
    if(groundImg && groundReady){
      tex = new THREE.Texture(groundImg); tex.needsUpdate = true; tex.colorSpace = THREE.SRGBColorSpace;
    }
    var gmat = new THREE.MeshLambertMaterial({map:tex, color: tex?0xffffff:0xdce8cf});
    var groundMesh = new THREE.Mesh(ggeo, gmat);
    groundMesh.position.set(cxm, cym, -0.01);
    scene.add(groundMesh);

    // boundary line
    var poly = GROUND.polygon_frame_m || [];
    if(poly.length>=3){
      var pts = [];
      for(var i=0;i<poly.length;i++) pts.push(new THREE.Vector3(poly[i][0], poly[i][1], 0.05));
      pts.push(new THREE.Vector3(poly[0][0], poly[0][1], 0.05));
      var lgeo = new THREE.BufferGeometry().setFromPoints(pts);
      var lmat = new THREE.LineBasicMaterial({color:0x5f7a5a});
      scene.add(new THREE.Line(lgeo, lmat));
    }

    // plants from cells
    addPlants(scene, THREE, cxm, cym);

    // raycaster
    var raycaster = new THREE.Raycaster();
    var pointer = new THREE.Vector2();
    var groundPlane = new THREE.Plane(new THREE.Vector3(0,0,1), 0);

    function pickLocal(vx,vy,w,h){
      pointer.x = (vx/w)*2 - 1; pointer.y = -(vy/h)*2 + 1;
      raycaster.setFromCamera(pointer, camera);
      var hit = new THREE.Vector3();
      var ok = raycaster.ray.intersectPlane(groundPlane, hit);
      if(!ok) return null;
      // only inside rough extent
      if(hit.x < GROUND.extent_m[0]-5 || hit.x > GROUND.extent_m[2]+5 || hit.y < GROUND.extent_m[1]-5 || hit.y > GROUND.extent_m[3]+5) return null;
      return {x:hit.x, y:hit.y};
    }
    function projectToScreen(xm,ym){
      var v = new THREE.Vector3(xm,ym,0).project(camera);
      var rr = mapEl.getBoundingClientRect();
      return {x:(v.x*0.5+0.5)*rr.width, y:(-v.y*0.5+0.5)*rr.height};
    }

    // simple orbit controls
    var orbit = {dragging:false, button:0, startX:0,startY:0, theta:Math.atan2(camera.position.y-cym, camera.position.x-cxm), phi:tilt, radius:distCam, panX:0, panY:0};
    function updateCamera(){
      camera.position.set(cxm + orbit.panX + Math.sin(orbit.theta)*Math.sin(orbit.phi)*orbit.radius,
                          cym + orbit.panY - Math.cos(orbit.theta)*Math.sin(orbit.phi)*orbit.radius,
                          Math.cos(orbit.phi)*orbit.radius);
      camera.lookAt(cxm+orbit.panX, cym+orbit.panY, 0);
    }
    renderer.domElement.addEventListener("pointerdown", function(e){ orbit.dragging=true; orbit.button=e.button; orbit.startX=e.clientX; orbit.startY=e.clientY; renderer.domElement.setPointerCapture(e.pointerId); });
    renderer.domElement.addEventListener("pointermove", function(e){
      if(orbit.dragging){
        var dx=e.clientX-orbit.startX, dy=e.clientY-orbit.startY; orbit.startX=e.clientX; orbit.startY=e.clientY;
        if(orbit.button===2 || e.shiftKey){
          orbit.panX -= dx*orbit.radius*0.0015; orbit.panY += dy*orbit.radius*0.0015;
        } else {
          orbit.theta -= dx*0.005;
          orbit.phi = clamp(orbit.phi - dy*0.005, 0.25, 1.35);
        }
        updateCamera(); render3d();
      } else {
        handleMove(e);
      }
    });
    renderer.domElement.addEventListener("pointerup", function(){ orbit.dragging=false; });
    renderer.domElement.addEventListener("wheel", function(e){ e.preventDefault(); orbit.radius = clamp(orbit.radius * Math.exp(e.deltaY*0.001), span*0.3, span*5); updateCamera(); render3d(); }, {passive:false});
    renderer.domElement.addEventListener("contextmenu", function(e){ e.preventDefault(); });
    renderer.domElement.addEventListener("click", handleClick);
    renderer.domElement.addEventListener("mouseleave", handleLeave);

    function render3d(){ renderer.render(scene, camera); }
    state.three = {renderer:renderer, scene:scene, camera:camera, dom:renderer.domElement, pickLocal:pickLocal, projectToScreen:projectToScreen, render:render3d, updateCamera:updateCamera, orbit:orbit, cxm:cxm, cym:cym, span:span};
    render3d();
  }

  function addPlants(scene, THREE, cxm, cym){
    var cells = DATA.cells_3d || [];
    if(!cells.length) return;
    var maxN = Number(CFG.max_3d_instances || 20000);
    // estimate count
    var spacingR = Number(CFG.plant_row_spacing_m || 0.75);
    var spacingA = Number(CFG.plant_spacing_along_row_m || 0.30);
    var rowDir = detectRowDir();
    var cosR=Math.cos(rowDir), sinR=Math.sin(rowDir);
    // build points
    var pts = [];
    for(var i=0;i<cells.length;i++){
      var c=cells[i]; var g=Number(c.g||0); if(g < 5) continue;
      var density = clamp(g/80, 0.05, 1.0);
      // place 1-2 plants per cell based on density
      var n = density > 0.5 ? 2 : 1;
      for(var k=0;k<n;k++){
        var ox = (k===0? -spacingA*0.2 : spacingA*0.2);
        var oy = (k===0? -spacingR*0.2 : spacingR*0.2);
        pts.push({x:Number(c.x)+ox, y:Number(c.y)+oy, g:g, d:Number(c.d||0), s:Number(c.s||0)});
        if(pts.length>=maxN) break;
      }
      if(pts.length>=maxN) break;
    }
    // instanced mesh
    var geo = new THREE.ConeGeometry(0.18, 0.45, 5);
    geo.translate(0,0,0.225);
    geo.rotateX(Math.PI/2); // point up Z
    var mat = new THREE.MeshLambertMaterial({color:0x5ea34f});
    var mesh = new THREE.InstancedMesh(geo, mat, pts.length);
    var tmpObj = new THREE.Object3D();
    var color = new THREE.Color();
    for(var i=0;i<pts.length;i++){
      var p=pts[i];
      var scale = Number(CFG.plant_min_scale||0.35) + (Number(CFG.plant_max_scale||1.0)-Number(CFG.plant_min_scale||0.35)) * clamp(p.g/85,0,1);
      var h = Number(CFG.plant_base_height_m||0.45) * scale;
      tmpObj.position.set(p.x, p.y, 0);
      tmpObj.scale.set(scale, scale, h/0.45);
      tmpObj.rotation.set(0,0,(i*2.39996)); // golden angle
      tmpObj.updateMatrix();
      mesh.setMatrixAt(i, tmpObj.matrix);
      // color by health: greener -> green, drier -> yellow/brown
      var dry = clamp(p.d/60,0,1);
      color.setRGB(0.25 + dry*0.45, 0.55 + (1-dry)*0.25 - dry*0.15, 0.18 + (1-dry)*0.1);
      mesh.setColorAt(i, color);
    }
    mesh.instanceMatrix.needsUpdate = true;
    if(mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    scene.add(mesh);
  }

  function detectRowDir(){
    // simple fallback: use longer polygon edge direction
    var poly = GROUND.polygon_frame_m || [];
    if(poly.length < 2) return 0;
    var best=0, bestLen=-1;
    for(var i=0;i<poly.length;i++){ var j=(i+1)%poly.length; var dx=poly[j][0]-poly[i][0], dy=poly[j][1]-poly[i][1]; var len=Math.hypot(dx,dy); if(len>bestLen){bestLen=len; best=Math.atan2(dy,dx);} }
    return best;
  }

  // ---------- init ----------
  function init(){
    updateCounts();
    renderLog();
    if(!can3d()){ qs("guide3d").disabled = true; qs("guide3d").title = "3D view needs WebGL."; }
    loadGround();
    resizeCanvas();
    window.addEventListener("resize", function(){ resizeCanvas(); if(state.three){ var r=mapEl.getBoundingClientRect(); state.three.renderer.setSize(r.width,r.height); state.three.camera.aspect=r.width/r.height; state.three.camera.updateProjectionMatrix(); state.three.render(); }});
    // smooth phone follow
    function tick(){
      if(state.hover && state.cursorScreen){
        positionPhone();
      }
      requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
    selectCategory("all");
    announce("Select a category to start.");
  }

  if(document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
