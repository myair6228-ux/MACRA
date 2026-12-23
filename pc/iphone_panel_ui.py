# -*- coding: utf-8 -*-
"""Interfaz web (PWA) del Panel iPhone de MACRA. Se sirve desde iphone_panel.py."""

HTML = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover">
<title>MACRA Panel</title>
<meta name="theme-color" content="#05070f">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="MACRA">
<link rel="apple-touch-icon" href="/icon.png?s=180">
<link rel="icon" href="/icon.png?s=180">
<link rel="manifest" href="/manifest.webmanifest">
<style>
:root{
  --bg:#05070f; --card:rgba(17,24,48,.82); --card2:rgba(11,17,36,.75);
  --line:rgba(0,229,255,.16); --line2:rgba(124,77,255,.25);
  --cyan:#00e5ff; --purple:#7c4dff; --amber:#ffb300; --red:#ff4d6d; --green:#22e3a0;
  --txt:#eaf2ff; --muted:#8ea2c4;
}
*{box-sizing:border-box; -webkit-tap-highlight-color:transparent;}
html,body{margin:0; padding:0; background:var(--bg); color:var(--txt); min-height:100%;}
body{
  font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  background:
    radial-gradient(120% 60% at 100% 0%, rgba(124,77,255,.28) 0%, transparent 55%),
    radial-gradient(110% 55% at 0% 8%, rgba(0,229,255,.20) 0%, transparent 52%),
    radial-gradient(90% 50% at 50% 110%, rgba(0,120,255,.16) 0%, transparent 60%),
    linear-gradient(180deg,#060a16 0%, #05070f 60%, #04060c 100%);
  background-attachment:fixed;
  padding: calc(env(safe-area-inset-top, 0px) + 10px) calc(env(safe-area-inset-right, 0px) + 14px) calc(env(safe-area-inset-bottom, 0px) + 22px) calc(env(safe-area-inset-left, 0px) + 14px);
  -webkit-user-select:none; user-select:none;
}
.wrap{max-width:760px; margin:0 auto;}
.top{display:flex; align-items:center; gap:11px; padding:6px 2px 12px;}
.logo{width:44px; height:44px; border-radius:13px; flex:0 0 auto; display:flex; align-items:center; justify-content:center;
  background:linear-gradient(145deg,#0b1b3a,#271b5e); border:1px solid rgba(0,229,255,.45);
  box-shadow:0 0 22px rgba(0,229,255,.28), inset 0 0 14px rgba(124,77,255,.35); font-size:23px;}
.brand b{display:block; font-size:20px; letter-spacing:.06em; line-height:1.05;}
.brand b i{font-style:normal; color:var(--cyan);}
.brand span{display:block; font-size:10.5px; letter-spacing:.18em; color:var(--muted); margin-top:3px; text-transform:uppercase;}
.top .live{margin-left:auto; text-align:right; font-size:11px; color:var(--muted); line-height:1.35;}
.dot{display:inline-block; width:8px; height:8px; border-radius:50%; background:var(--red); margin-right:5px; vertical-align:middle; box-shadow:0 0 8px currentColor;}
.dot.on{background:var(--green); box-shadow:0 0 10px var(--green);}
.dot.off{background:var(--red); box-shadow:0 0 8px var(--red);}
.card{background:var(--card); border:1px solid var(--line); border-radius:22px; padding:14px; margin-bottom:14px;
  box-shadow:0 10px 30px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.04); backdrop-filter:blur(14px); -webkit-backdrop-filter:blur(14px);}
h2{font-size:12px; letter-spacing:.16em; text-transform:uppercase; color:var(--cyan); margin:0 0 11px 2px; font-weight:800; display:flex; align-items:center; gap:7px;}
h2 small{color:var(--muted); letter-spacing:.04em; text-transform:none; font-weight:600; font-size:11px; margin-left:auto;}

/* ---- hero temperatura ---- */
.hero{display:flex; gap:14px; align-items:center;}
.gauge{position:relative; width:148px; height:148px; flex:0 0 auto;}
.gauge svg{width:100%; height:100%; transform:rotate(-90deg);}
.gauge .trk{fill:none; stroke:rgba(255,255,255,.08); stroke-width:9;}
.gauge .val{fill:none; stroke:var(--cyan); stroke-width:9; stroke-linecap:round; transition:stroke-dashoffset .7s ease, stroke .4s;}
.gauge .glow{fill:none; stroke:var(--cyan); stroke-width:16; stroke-linecap:round; opacity:.18; filter:blur(5px); transition:stroke-dashoffset .7s ease, stroke .4s;}
.gauge .mid{position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center;}
.gauge .mid b{font-size:38px; font-weight:800; letter-spacing:-.02em; line-height:1;}
.gauge .mid b span{font-size:17px; font-weight:700; color:var(--muted); margin-left:1px;}
.gauge .mid em{font-style:normal; font-size:9.5px; letter-spacing:.14em; color:var(--muted); text-transform:uppercase; margin-top:5px; text-align:center; max-width:100px; line-height:1.25;}
.hero .info{flex:1 1 auto; min-width:0;}
.hero .info .t{font-size:16px; font-weight:800; margin-bottom:2px;}
.hero .info .s{font-size:11.5px; color:var(--muted); line-height:1.35; margin-bottom:9px; min-height:30px;}
.mini{display:grid; grid-template-columns:1fr 1fr; gap:7px;}
.mini div{background:var(--card2); border:1px solid rgba(255,255,255,.06); border-radius:12px; padding:7px 9px; min-width:0;}
.mini small{display:block; font-size:9px; letter-spacing:.12em; text-transform:uppercase; color:var(--muted); white-space:nowrap;}
.mini b{display:block; font-size:15px; font-weight:800; margin-top:1px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
.mini b i{font-style:normal; font-size:10.5px; color:var(--muted); font-weight:600;}
.temps{display:flex; flex-wrap:wrap; gap:6px; margin-top:10px;}
.temps span{font-size:10.5px; color:var(--muted); background:rgba(255,255,255,.05); border-radius:20px; padding:4px 9px; border:1px solid rgba(255,255,255,.06);}

/* ---- iphone ---- */
.ip{display:flex; align-items:center; gap:11px;}
.ip .ic{width:42px; height:42px; border-radius:13px; flex:0 0 auto; display:flex; align-items:center; justify-content:center; font-size:21px; background:linear-gradient(145deg,#141b36,#1d2550); border:1px solid rgba(124,77,255,.45);}
.ip .tx{flex:1 1 auto; min-width:0;}
.ip .tx b{display:block; font-size:14.5px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
.ip .tx span{display:block; font-size:11px; color:var(--muted); margin-top:2px; line-height:1.35;}
.pill{font-size:10px; font-weight:800; letter-spacing:.08em; text-transform:uppercase; padding:5px 9px; border-radius:20px; flex:0 0 auto; border:1px solid rgba(255,255,255,.12); color:var(--muted);}
.pill.on{color:#03130d; background:var(--green); border-color:transparent;}
.pill.off{color:#ffd6de; background:rgba(255,77,109,.18); border-color:rgba(255,77,109,.4);}
.ipdatos{display:grid; grid-template-columns:repeat(2,1fr); gap:7px; margin-top:11px;}
.ipdatos div{background:var(--card2); border-radius:12px; padding:7px 9px; border:1px solid rgba(255,255,255,.06); min-width:0;}
.ipdatos small{display:block; font-size:9px; letter-spacing:.12em; text-transform:uppercase; color:var(--muted);}
.ipdatos b{display:block; font-size:13px; margin-top:1px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
.nota{font-size:10.5px; color:var(--muted); line-height:1.45; margin-top:10px; padding-top:9px; border-top:1px dashed rgba(255,255,255,.09);}
.nota b{color:#cfe0ff;}

/* ---- botones ---- */
.btn{border:0; outline:0; color:#fff; font-family:inherit; font-weight:800; border-radius:16px; cursor:pointer;
  display:flex; align-items:center; justify-content:center; gap:7px; padding:13px 10px; font-size:13.5px; line-height:1.15; text-align:center;
  background:linear-gradient(160deg,#1a2445,#111830); border:1px solid rgba(255,255,255,.09);
  box-shadow:0 4px 14px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.07); transition:transform .07s ease, filter .15s ease, box-shadow .2s;}
.btn:active{transform:scale(.95); filter:brightness(1.25);}
.btn .e{font-size:18px; line-height:1;}
.btn.cyan{background:linear-gradient(160deg,rgba(0,229,255,.28),rgba(0,110,255,.18)); border-color:rgba(0,229,255,.45);}
.btn.purp{background:linear-gradient(160deg,rgba(124,77,255,.42),rgba(76,29,149,.45)); border-color:rgba(124,77,255,.55);}
.btn.grn{background:linear-gradient(160deg,rgba(34,227,160,.30),rgba(6,120,90,.35)); border-color:rgba(34,227,160,.45);}
.btn.red{background:linear-gradient(160deg,rgba(255,77,109,.34),rgba(140,20,50,.40)); border-color:rgba(255,77,109,.5);}
.btn.warn{background:linear-gradient(160deg,rgba(255,179,0,.32),rgba(140,90,0,.35)); border-color:rgba(255,179,0,.5); color:#fff3d6;}
.btn:disabled{opacity:.4;}

/* click rapido */
.clickbox{display:flex; gap:10px; align-items:stretch;}
.bigclick{flex:1 1 auto; min-height:86px; font-size:17px; letter-spacing:.02em; flex-direction:column; gap:3px; border-radius:22px;}
.bigclick small{font-size:10.5px; font-weight:700; color:rgba(255,255,255,.75); letter-spacing:.04em;}
.bigclick.on{background:linear-gradient(160deg,#ff4d6d,#b3123f); border-color:rgba(255,255,255,.35); animation:pulse 1s infinite;}
@keyframes pulse{0%,100%{box-shadow:0 0 0 0 rgba(255,77,109,.55), 0 8px 24px rgba(0,0,0,.4);}50%{box-shadow:0 0 0 9px rgba(255,77,109,0), 0 8px 24px rgba(0,0,0,.4);}}
.onec{flex:0 0 104px; flex-direction:column; gap:2px; font-size:12px;}
.onec .e{font-size:26px;}
.cpsrow{display:flex; align-items:center; gap:8px; margin-top:11px; flex-wrap:wrap;}
.stepper{display:flex; align-items:center; background:var(--card2); border:1px solid rgba(255,255,255,.09); border-radius:14px; overflow:hidden; flex:0 0 auto;}
.stepper button{width:40px; height:38px; border:0; background:transparent; color:var(--cyan); font-size:21px; font-weight:800; cursor:pointer;}
.stepper button:active{background:rgba(0,229,255,.15);}
.stepper b{min-width:58px; text-align:center; font-size:13.5px;}
.chips{display:flex; gap:6px; flex:1 1 auto; justify-content:flex-end;}
.chip{border:1px solid rgba(255,255,255,.12); background:rgba(255,255,255,.04); color:var(--muted); font-family:inherit; font-weight:800; font-size:12px; border-radius:12px; padding:9px 11px; cursor:pointer;}
.chip.sel{color:#03131a; background:var(--cyan); border-color:var(--cyan);}
.clickst{font-size:11.5px; color:var(--muted); margin-top:9px; min-height:17px; line-height:1.4;}
.clickst.act{color:#ffb3c1; font-weight:700;}

.grid3{display:grid; grid-template-columns:repeat(3,1fr); gap:8px;}
.grid4{display:grid; grid-template-columns:repeat(4,1fr); gap:8px;}
.grid4 .btn{padding:11px 4px; font-size:12px; border-radius:14px;}
.grid4 .btn .e{font-size:19px;}
.gap{margin-top:8px;}
@media (max-width:380px){
  .gauge{width:128px; height:128px;} .gauge .mid b{font-size:32px;} .hero{gap:10px;}
  .grid4{grid-template-columns:repeat(3,1fr);} .grid3{grid-template-columns:repeat(2,1fr);} .chips{justify-content:flex-start;}
}

.hint{font-size:11px; color:var(--muted); line-height:1.45; margin-top:9px;}
.foot{text-align:center; font-size:10.5px; color:#5f7292; line-height:1.6; margin-top:6px; padding-bottom:4px;}
.foot b{color:#9fb4d8;}
#toast{position:fixed; left:50%; bottom:calc(env(safe-area-inset-bottom,0px) + 18px); transform:translate(-50%, 24px); opacity:0; pointer-events:none;
  background:rgba(12,20,42,.96); border:1px solid rgba(0,229,255,.45); color:#eaf2ff; font-size:13px; font-weight:700; padding:11px 18px; border-radius:16px;
  box-shadow:0 10px 30px rgba(0,0,0,.5); transition:all .22s ease; max-width:86vw; text-align:center; z-index:50;}
#toast.show{opacity:1; transform:translate(-50%,0);}
#toast.err{border-color:rgba(255,77,109,.65); color:#ffd6de;}
#aviso{display:none; background:rgba(124,77,255,.20); border:1px solid rgba(124,77,255,.45); color:#e6dcff; font-size:12px; line-height:1.45; border-radius:16px; padding:10px 13px; margin-bottom:12px;}
#vinculo{display:none; text-align:center;}
#vinculo input{width:100%; background:#0a1126; border:1px solid rgba(0,229,255,.3); color:#fff; border-radius:12px; padding:11px; font-size:15px; margin:8px 0; text-align:center;-webkit-user-select:text;user-select:text;}
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <div class="logo">⚡</div>
    <div class="brand"><b>MACRA<i>.</i> PANEL</b><span>tu celular en control de tu PC</span></div>
    <div class="live"><span id="dot" class="dot"></span><span id="online">Conectando…</span><br><span id="reloj">--:--</span></div>
  </div>

  <div id="aviso">📲 <b>Tip:</b> en Chrome toca el menú <b>⋮</b> → <b>Añadir a pantalla de inicio</b> y se abre como app. En iPhone: <b>Compartir</b> → <b>Añadir a pantalla de inicio</b>.</div>

  <div class="card" id="vinculo">
    <h2>Vincular este celular con la PC</h2>
    <div class="hint">Abre <b>MACRA PC → Panel Celular</b> y copia el enlace (o escanea el QR con la cámara del celular). También puedes pegar aquí la clave que aparece en el enlace después de <b>?k=</b>.</div>
    <input id="clave" placeholder="clave de MACRA PC" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false">
    <button class="btn cyan" onclick="vincular()">Vincular</button>
  </div>

  <!-- Temperatura y estado de la PC -->
  <div class="card">
    <h2>🖥️ Estado de tu PC <small id="pcname">—</small></h2>
    <div class="hero">
      <div class="gauge">
        <svg viewBox="0 0 120 120" aria-hidden="true">
          <circle class="trk" cx="60" cy="60" r="50"></circle>
          <circle id="gGlow" class="glow" cx="60" cy="60" r="50" stroke-dasharray="314.16" stroke-dashoffset="314.16"></circle>
          <circle id="gVal" class="val" cx="60" cy="60" r="50" stroke-dasharray="314.16" stroke-dashoffset="314.16"></circle>
        </svg>
        <div class="mid"><b><span id="tempN">—</span><span>°C</span></b><em id="tempL">temperatura</em></div>
      </div>
      <div class="info">
        <div class="t" id="tempTit">Leyendo sensores…</div>
        <div class="s" id="tempSub">Temperatura del equipo (sensor de Windows)</div>
        <div class="mini">
          <div><small>CPU</small><b id="mCpu">—</b></div>
          <div><small>Memoria RAM</small><b id="mRam">—</b></div>
          <div><small>Disco C:</small><b id="mDisk">—</b></div>
          <div><small>Batería PC</small><b id="mBat">—</b></div>
        </div>
      </div>
    </div>
    <div class="temps" id="temps"></div>
  </div>

  <!-- iPhone conectado por iTunes -->
  <div class="card">
    <h2>📱 iPhone por USB <small>opcional · por iTunes</small></h2>
    <div class="ip">
      <div class="ic">📱</div>
      <div class="tx"><b id="ipNom">Buscando iPhone…</b><span id="ipSub">—</span></div>
      <div id="ipPill" class="pill off">Sin conectar</div>
    </div>
    <div class="ipdatos">
      <div><small>Modelo</small><b id="ipMod">—</b></div>
      <div><small>iOS</small><b id="ipIos">—</b></div>
      <div><small>Batería del iPhone</small><b id="ipBat">—</b></div>
      <div><small>Energía</small><b id="ipCar">—</b></div>
    </div>
    <div class="nota" id="ipNota"></div>
  </div>

  <!-- Click rápido -->
  <div class="card">
    <h2>⚡ Click rápido en la PC <small id="cpsLbl">—</small></h2>
    <div class="clickbox">
      <button id="btnClick" class="btn purp bigclick" onclick="toggleClick()"><span id="btnClickT">⚡ Click rápido</span><small id="btnClickS">toca para empezar</small></button>
      <button class="btn cyan onec" onclick="accion('click_uno')"><span class="e">👆</span>1 clic</button>
    </div>
    <div class="cpsrow">
      <div class="stepper">
        <button onclick="cambiarCps(-1)" aria-label="menos">−</button>
        <b id="cpsVal">10 c/s</b>
        <button onclick="cambiarCps(1)" aria-label="más">+</button>
      </div>
      <div class="chips" id="chips">
        <button class="chip" data-s="5" onclick="setDur(5)">5 s</button>
        <button class="chip sel" data-s="10" onclick="setDur(10)">10 s</button>
        <button class="chip" data-s="30" onclick="setDur(30)">30 s</button>
        <button class="chip" data-s="120" onclick="setDur(120)">120 s</button>
      </div>
    </div>
    <div class="clickst" id="clickSt">Hace clic izquierdo donde esté el cursor de la PC.</div>
    <div class="hint">Se ejecuta en la PC, aunque bloquees el celular. Máximo 25 clics por segundo y 120 s por tanda. No lo uses en juegos con anti-cheat.</div>
  </div>

  <!-- Controles -->
  <div class="card">
    <h2>🎛️ Controles de la PC</h2>
    <div class="grid3">
      <button class="btn warn" onclick="accion('boost_pc')"><span class="e">🚀</span>Boost PC</button>
      <button class="btn grn" onclick="accion('limpiar_sistema')"><span class="e">🧹</span>Limpiar sistema</button>
      <button class="btn red" onclick="accion('bloquear')"><span class="e">🔒</span>Bloquear</button>
    </div>
    <div class="grid4 gap">
      <button class="btn" onclick="accion('media','v=prev')"><span class="e">⏮️</span></button>
      <button class="btn cyan" onclick="accion('media','v=play_pause')"><span class="e">⏯️</span></button>
      <button class="btn" onclick="accion('media','v=next')"><span class="e">⏭️</span></button>
      <button class="btn" onclick="accion('vol','v=mute')"><span class="e">🔇</span></button>
      <button class="btn" onclick="accion('vol','v=down')"><span class="e">🔉</span></button>
      <button class="btn" onclick="accion('vol','v=up')"><span class="e">🔊</span></button>
      <button class="btn" onclick="accion('hotkey','combo=win+shift+s')"><span class="e">📸</span>Captura</button>
      <button class="btn" onclick="accion('hotkey','combo=win+d')"><span class="e">🖥️</span>Escritorio</button>
    </div>
  </div>

  <!-- Atajos -->
  <div class="card">
    <h2>⌨️ Atajos rápidos <small>se envían a la PC</small></h2>
    <div class="grid4" id="atajos">
      <button class="btn" onclick="accion('hotkey','combo=ctrl+c')"><span class="e">📋</span>Copiar</button>
      <button class="btn" onclick="accion('hotkey','combo=ctrl+v')"><span class="e">📥</span>Pegar</button>
      <button class="btn" onclick="accion('hotkey','combo=ctrl+z')"><span class="e">↩️</span>Deshacer</button>
      <button class="btn" onclick="accion('hotkey','combo=ctrl+s')"><span class="e">💾</span>Guardar</button>
      <button class="btn" onclick="accion('hotkey','combo=enter')"><span class="e">⏎</span>Enter</button>
      <button class="btn" onclick="accion('hotkey','combo=esc')"><span class="e">✖️</span>Esc</button>
      <button class="btn" onclick="accion('hotkey','combo=alt+tab')"><span class="e">🔀</span>Alt+Tab</button>
      <button class="btn" onclick="accion('hotkey','combo=ctrl+w')"><span class="e">❌</span>Cerrar pestaña</button>
      <button class="btn" onclick="accion('hotkey','combo=f5')"><span class="e">🔄</span>F5</button>
      <button class="btn" onclick="accion('hotkey','combo=f11')"><span class="e">⛶</span>Pantalla completa</button>
      <button class="btn" onclick="accion('hotkey','combo=backspace')"><span class="e">⌫</span>Borrar</button>
      <button class="btn" onclick="accion('hotkey','combo=ctrl+shift+n')"><span class="e">📁</span>Nueva carpeta</button>
    </div>
  </div>

  <!-- Abrir apps -->
  <div class="card">
    <h2>🚀 Abrir en la PC</h2>
    <div class="grid3" id="abrir">
      <button class="btn" data-app="explorador"><span class="e">📁</span>Explorador</button>
      <button class="btn" data-app="calculadora"><span class="e">🧮</span>Calculadora</button>
      <button class="btn" data-app="notas"><span class="e">📝</span>Notas</button>
      <button class="btn" data-app="navegador"><span class="e">🌐</span>Navegador</button>
      <button class="btn" data-app="configuracion"><span class="e">⚙️</span>Configuración</button>
      <button class="btn" data-app="spotify"><span class="e">🎵</span>Spotify</button>
      <button class="btn" data-app="whatsapp"><span class="e">💬</span>WhatsApp</button>
      <button class="btn" data-app="itunes"><span class="e">🎧</span>iTunes</button>
    </div>
  </div>

  <div class="foot"><b>MACRA</b> · hecho por <b>PGAMPLEYS</b> · @pgampleys<br>Funciona en Chrome (Android) y Safari (iPhone). El celular no permite que una web lea su propia temperatura: este panel muestra la temperatura y el estado de tu PC.</div>
</div>
<div id="toast"></div>

<script>
(function(){
  "use strict";
  var $ = function(id){ return document.getElementById(id); };
  var params = new URLSearchParams(location.search);
  var K = params.get("k") || "";
  try { if(K) localStorage.setItem("macra_k", K); else K = localStorage.getItem("macra_k") || ""; } catch(e){}
  if(!K){ $("vinculo").style.display = "block"; }
  var CPS = 10, DUR = 10, clickActivo = false, abiertosFirma = "", ocupado = false, ultimoOk = 0;
  var CIRC = 2 * Math.PI * 50;

  window.vincular = function(){
    var v = ($("clave").value || "").trim();
    if(v.indexOf("k=") >= 0) v = v.split("k=")[1].split("&")[0];
    if(!v){ toast("Escribe la clave", true); return; }
    K = v; try { localStorage.setItem("macra_k", K); } catch(e){}
    $("vinculo").style.display = "none";
    pedir();
  };

  function toast(txt, err){
    var t = $("toast");
    t.textContent = txt || "";
    t.className = "show" + (err ? " err" : "");
    clearTimeout(toast._t);
    toast._t = setTimeout(function(){ t.className = ""; }, 2300);
  }

  function api(ruta, opts){
    opts = opts || {};
    var h = { "X-MACRA-Key": K };
    if(opts.body) h["Content-Type"] = "application/json";
    opts.headers = Object.assign(h, opts.headers || {});
    return fetch(ruta, opts).then(function(r){
      if(r.status === 403) throw new Error("clave");
      return r.json();
    });
  }

  window.accion = function(accion, extra){
    if(!K){ toast("Falta vincular el panel", true); return; }
    var body = { accion: accion };
    if(extra){ extra.split("&").forEach(function(p){ var kv = p.split("="); body[kv[0]] = kv[1]; }); }
    api("/api/accion", { method:"POST", body: JSON.stringify(body) }).then(function(r){
      toast(r.msg || (r.ok ? "Listo" : "No se pudo"), !r.ok);
      if(accion.indexOf("click") === 0) setTimeout(pedir, 150);
    }).catch(function(e){ toast(e.message === "clave" ? "Clave incorrecta: vuelve a abrir el enlace de MACRA PC" : "Sin conexión con la PC", true); });
  };

  window.cambiarCps = function(d){
    CPS = Math.max(1, Math.min(25, CPS + d));
    $("cpsVal").textContent = CPS + " c/s";
    $("cpsLbl").textContent = CPS + " clics/s · " + DUR + " s";
  };
  window.setDur = function(s){
    DUR = s;
    var cs = document.querySelectorAll("#chips .chip");
    for(var i = 0; i < cs.length; i++) cs[i].className = "chip" + (parseInt(cs[i].getAttribute("data-s"), 10) === s ? " sel" : "");
    $("cpsLbl").textContent = CPS + " clics/s · " + DUR + " s";
  };
  window.toggleClick = function(){
    if(clickActivo){ accion("click_parar"); }
    else { accion("click_inicio", "cps=" + CPS + "&segundos=" + DUR); }
  };

  // ---- pintar estado ----
  function pct(v){ return (v === null || v === undefined) ? "—" : Math.round(v) + "%"; }
  function pintarTemp(e){
    var ts = e.temperaturas || [];
    var val = $("gVal"), glo = $("gGlow");
    if(ts.length){
      var t = ts[0];
      var c = t.c, col = c <= 65 ? "#00e5ff" : (c <= 80 ? "#ffb300" : "#ff4d6d");
      $("tempN").textContent = Math.round(c);
      $("tempTit").textContent = c <= 65 ? "Temperatura normal" : (c <= 80 ? "Temperatura tibia" : "Temperatura alta");
      $("tempSub").textContent = (t.nombre || "Sensor") + " · se actualiza cada pocos segundos";
      $("tempL").textContent = "temperatura PC";
      var frac = Math.max(0, Math.min(1, c / 105));
      val.style.stroke = col; glo.style.stroke = col;
      val.setAttribute("stroke-dashoffset", String(CIRC * (1 - frac)));
      glo.setAttribute("stroke-dashoffset", String(CIRC * (1 - frac)));
      var extra = "";
      for(var i = 1; i < ts.length; i++) extra += "<span>" + esc(ts[i].nombre) + ": " + Math.round(ts[i].c) + " °C</span>";
      $("temps").innerHTML = extra;
    } else {
      $("tempN").textContent = "—"; $("tempL").textContent = "sin sensor";
      $("tempTit").textContent = "Sin sensor de temperatura";
      $("tempSub").textContent = "Windows no expone la temperatura en este equipo. Instala LibreHardwareMonitor y este panel la leerá automáticamente.";
      val.style.stroke = "#3a4a6a"; glo.style.stroke = "#3a4a6a";
      val.setAttribute("stroke-dashoffset", String(CIRC)); glo.setAttribute("stroke-dashoffset", String(CIRC));
      $("temps").innerHTML = "";
    }
  }
  function esc(s){ return String(s).replace(/[&<>"]/g, function(c){ return ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"})[c]; }); }

  function pintar(e){
    $("online").textContent = "EN LÍNEA";
    $("dot").className = "dot on";
    $("pcname").textContent = (e.pc && e.pc.nombre) ? e.pc.nombre : "";
    $("reloj").textContent = (e.pc && e.pc.hora) ? e.pc.hora : "--:--";
    pintarTemp(e);
    var c = e.cpu || {}, r = e.ram || {}, d = e.disco || {}, b = e.bateria || {};
    $("mCpu").innerHTML = pct(c.pct) + " <i>" + (c.nucleos || "") + " hilos</i>";
    $("mRam").innerHTML = pct(r.pct) + " <i>" + (r.libre_gb != null ? r.libre_gb + " GB libres" : "") + "</i>";
    $("mDisk").innerHTML = pct(d.pct) + " <i>" + (d.libre_gb != null ? d.libre_gb + " GB libres" : "") + "</i>";
    $("mBat").innerHTML = (b.pct != null && b.pct >= 0 ? b.pct + "% " : "— ") + "<i>" + (b.conectado ? (b.cargando ? "cargando" : "conectada") : "batería") + "</i>";

    var ip = e.iphone || {};
    if(ip.conectado){
      $("ipPill").className = "pill on"; $("ipPill").textContent = "Conectado";
      $("ipNom").textContent = ip.nombre || "iPhone";
      $("ipSub").textContent = (ip.fuente || "USB") + (ip.serial ? " · " + String(ip.serial).slice(-6) : "");
      $("ipMod").textContent = ip.modelo || "—";
      $("ipIos").textContent = ip.ios ? "iOS " + ip.ios : "—";
      $("ipBat").textContent = (ip.bateria_pct != null) ? ip.bateria_pct + "%" : "—";
      $("ipCar").textContent = (ip.cargando === true) ? "Cargando ⚡" : (ip.cargando === false ? (ip.externo === false ? "Con batería" : "Conectado") : "—");
      $("ipNota").innerHTML = (ip.nota ? esc(ip.nota) + "<br>" : "") + "Datos leídos del iPhone por USB (iTunes). El iPhone no permite leer su propia temperatura desde una web: la temperatura de arriba es la de la PC.";
    } else {
      $("ipPill").className = "pill off"; $("ipPill").textContent = "Sin conectar";
      $("ipNom").textContent = "iPhone no detectado";
      $("ipSub").textContent = "Conéctalo por USB y abre iTunes";
      $("ipMod").textContent = "—"; $("ipIos").textContent = "—"; $("ipBat").textContent = "—"; $("ipCar").textContent = "—";
      $("ipNota").innerHTML = "Conecta el iPhone por USB, abre <b>iTunes</b> y toca <b>Confiar</b> en el iPhone. Aquí verás su nombre, modelo, versión de iOS y batería. La temperatura que muestra arriba es la de la PC.";
    }

    var cl = e.click || {};
    clickActivo = !!cl.activo;
    var btn = $("btnClick");
    if(clickActivo){
      btn.className = "btn red bigclick on";
      $("btnClickT").textContent = "⏹ DETENER";
      $("btnClickS").textContent = "haciendo clic…";
      $("clickSt").className = "clickst act";
      $("clickSt").textContent = "Haciendo clic a " + cl.cps + "/s en la PC · quedan " + Math.ceil(cl.restante || 0) + " s · " + (cl.hechos || 0) + " clics hechos";
    } else {
      btn.className = "btn purp bigclick";
      $("btnClickT").textContent = "⚡ Click rápido";
      $("btnClickS").textContent = CPS + " clics/s durante " + DUR + " s";
      $("clickSt").className = "clickst";
      $("clickSt").textContent = "Hace clic izquierdo donde esté el cursor de la PC.";
    }

    var disp = e.abrir_disponibles || [];
    var firma = disp.join(",");
    if(firma !== abiertosFirma){
      abiertosFirma = firma;
      $("abrir").innerHTML = disp.map(function(id){
        var m = ({explorador:["📁","Explorador"],calculadora:["🧮","Calculadora"],notas:["📝","Notas"],navegador:["🌐","Navegador"],configuracion:["⚙️","Configuración"],spotify:["🎵","Spotify"],whatsapp:["💬","WhatsApp"],itunes:["🎧","iTunes"]})[id] || ["▶️", id];
        return '<button class="btn" onclick="accion(\'abrir\',\'app=' + id + '\')"><span class="e">' + m[0] + "</span>" + m[1] + "</button>";
      }).join("");
    }
    $("cpsLbl").textContent = CPS + " clics/s · " + DUR + " s";
  }

  function caido(){
    $("online").textContent = "SIN CONEXIÓN";
    $("dot").className = "dot off";
  }

  function pedir(){
    if(ocupado || !K) return;
    ocupado = true;
    api("/api/estado").then(function(e){
      if(e && e.ok){ pintar(e); ultimoOk = Date.now(); }
      else caido();
    }).catch(function(err){
      caido();
      if(err && err.message === "clave" && $("vinculo").style.display !== "block"){
        $("vinculo").style.display = "block";
        toast("La clave cambió: copia el enlace nuevo de MACRA PC", true);
      }
    }).then(function(){ ocupado = false; });
  }

  setInterval(pedir, 1500);
  setInterval(function(){
    if(ultimoOk && Date.now() - ultimoOk > 6000) caido();
  }, 2500);
  // aviso "Añadir a inicio" solo en Android/iOS y si no está instalada
  try {
    var standalone = window.navigator.standalone === true || (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches);
    var isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent);
    var isAndroid = /android/i.test(navigator.userAgent);
    if(K && !standalone && isIOS){
      $("aviso").innerHTML = "📲 <b>Tip:</b> toca <b>Compartir</b> en Safari → <b>Añadir a pantalla de inicio</b> y se abre como app a pantalla completa.";
      $("aviso").style.display = "block";
    } else if(K && !standalone && isAndroid){
      $("aviso").innerHTML = "📲 <b>Tip:</b> en Chrome toca el menú <b>⋮</b> → <b>Añadir a pantalla de inicio</b> → <b>Instalar</b> (o <b>Crear acceso directo</b>) y se abre como app. Si ya la instalaste, ignora este aviso.";
      $("aviso").style.display = "block";
    }
  } catch(e){}
  cambiarCps(0);
  pedir();
})();
</script>
</body>
</html>
"""

MANIFEST = {
    "name": "MACRA Panel",
    "short_name": "MACRA Panel",
    "description": "Panel en tu iPhone para ver la temperatura/estado de tu PC y lanzar clics y atajos.",
    "display": "standalone",
    "orientation": "portrait",
    "background_color": "#05070f",
    "theme_color": "#05070f",
    "icons": [
        {"src": "/icon.png?s=192", "sizes": "192x192", "type": "image/png"},
        {"src": "/icon.png?s=512", "sizes": "512x512", "type": "image/png"},
    ],
}
