#!/usr/bin/env python3
"""Shared "suite" shell for Skyler's apps: Kitchen, Grocery, Lift, DishLog, Protocol, Rail, Game Log, Playback.

One top bar, one set of app colors, one set of layout tokens. This script writes
the identical block into every app between <!-- suite:css --> ... <!-- /suite:css -->
and <!-- suite:bar --> ... <!-- /suite:bar --> markers, so a change made here lands
everywhere at once.

    python3 tools/suite.py ../kitchen ../daily_schedule ../the-rail ../gamelog ../playback

The first run places the markers (replacing each app's old .applinks nav); later
runs only replace what sits between them.
"""
import io, re, sys, os

SUITE_VERSION = "12"

APPS = [  # key, label, kitchen-repo file, svg body
    ("kitchen", "Kitchen", "index.html",
     '<path d="M4 11h13v4a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4z"/><path d="M17 12.5h3M8 4.5c0 1.5 1.5 1.5 1.5 3M12 4.5c0 1.5 1.5 1.5 1.5 3"/>'),
    ("grocery", "Grocery", "grocery.html",
     '<path d="M3 4h2.2l2.2 11h10.4l2-7.5H6.4"/><circle cx="9.5" cy="19.5" r="1.4"/><circle cx="16.5" cy="19.5" r="1.4"/>'),
    ("lift", "Lift", "workout.html",
     '<path d="M8.6 11.2V8.5a3.4 3.4 0 0 1 6.8 0v2.7"/><path d="M7.6 20a6 6 0 1 1 8.8 0z"/>'),
    ("dishlog", "DishLog", "dishlog.html",
     '<path d="M5 3v5a2 2 0 0 0 4 0V3M7 10v11M17 21V3c-2 0-3.5 2.5-3.5 6s1.5 4 3.5 4"/>'),
    ("protocol", "Protocol", None,
     '<rect x="4.5" y="3.5" width="15" height="17" rx="2.5"/><path d="M8 9l1.5 1.5L12 8M8 15l1.5 1.5L12 14M14.5 9.5H16M14.5 15.5H16"/>'),
    ("rail", "Rail", None,
     '<path d="M12 8.2V7.4c0-.5.3-.9.8-1.1.6-.3 1.2-.7 1.2-1.6a2 2 0 0 0-4 0"/><path d="M12 8.2 3.6 14.4c-.9.7-.5 2.1.7 2.1h15.4c1.2 0 1.6-1.4.7-2.1z"/><path d="M8 16.5v3.5h8v-3.5"/>'),
    ("gamelog", "Game Log", None,
     '<path d="M7.5 7.5h9a4.5 4.5 0 0 1 4.5 4.5v2.6a2.9 2.9 0 0 1-5.3 1.6l-1-1.7h-5.4l-1 1.7A2.9 2.9 0 0 1 3 14.6V12a4.5 4.5 0 0 1 4.5-4.5z"/><path d="M7.5 10.5v3M6 12h3M15.5 11h.01M17.5 13h.01"/>'),
    ("playback", "Playback", None,
     '<rect x="3" y="5.5" width="18" height="13" rx="2.2"/><circle cx="8.5" cy="11" r="1.7"/><circle cx="15.5" cy="11" r="1.7"/><path d="M10.2 11h3.6M7.2 18.5l1.3-3h7l1.3 3"/>'),
]
KITCHEN_BASE = "https://frostie4life9.github.io/kitchen/"
PROTOCOL_URL = "https://frostie4life9.github.io/daily_schedule/"
# The phone grid shows each app's real home-screen icon, so the menu looks
# like a little home screen. Kitchen-repo icons live in kitchen/icons/;
# Protocol's lives at the root of its own repo (keep its ?v= in step with
# the apple-touch-icon link in daily_schedule/index.html).
PROTOCOL_ICON = "apple-touch-icon.png?v=20261210c"
# The Rail (wardrobe) is its own repo too; its icons live in the-rail/icons/.
RAIL_URL = "https://frostie4life9.github.io/the-rail/"
RAIL_ICON = "icons/rail-180.png?v=1"
# Game Log is its own repo; icons at its root (keep ?v= in step with gamelog/index.html).
GAMELOG_URL = "https://frostie4life9.github.io/gamelog/"
GAMELOG_ICON = "apple-touch-icon.png?v=20261021a"
# Playback (music + TV/film log) is its own repo; icons at its root (keep ?v= in step with playback/index.html).
PLAYBACK_URL = "https://frostie4life9.github.io/playback/"
PLAYBACK_ICON = "apple-touch-icon.png?v=20261123h"
# Bump an entry when a kitchen-repo icon is redrawn, so every app's grid (and
# browsers holding the old PNG) fetch the new one. Keep in step with the icon
# links in that app's page and .webmanifest.
KITCHEN_ICON_V = {"lift": "20261021b", "grocery": "20261212a"}


# ---- The bar, tucked away ------------------------------------------------------
# Every app starts with the bar hidden. A small tab hangs from the top edge of the
# window (tinted in the app's own color); tapping it slides the bar down over the
# page, and the tab, a tap anywhere else or Esc slides it back up. The bar no longer
# takes room at the top, so each app gets that space back. Apps in NO_TUCK keep the
# bar showing because it carries their own navigation (Game Log puts its sections
# in the bar and already keeps the other apps behind the grid button).
NO_TUCK = {"gamelog"}
PULL_BTN = ('<button class="sx-pull" id="sx-pull" type="button" aria-label="Show your apps" title="Your apps" aria-expanded="false">'
            '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 9.5l5.5 5.5 5.5-5.5"/></svg></button>')

TUCK_CSS = r"""
/* ---- tucked bar: hidden behind a pull-out tab (bar.sx-tuck) ---- */
.sx-pull{display:none}
/* the bar keeps only the phone's status-bar strip in the page; the row itself becomes a drawer */
:root:has(.sx-bar.sx-tuck){ --sx-barh:env(safe-area-inset-top,0px); }
.sx-bar.sx-tuck{position:relative!important;top:auto!important;z-index:80;height:env(safe-area-inset-top,0px);min-height:0;
  background:transparent!important;border-bottom:0!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;
  box-shadow:none!important;view-transition-name:none}
/* 24px of extra paper above the row, so the springy drop never shows a gap at the top */
.sx-tuck .sx-in{position:fixed;top:-24px;left:0;right:0;max-width:none;min-height:0;z-index:1;
  padding-top:calc(32px + env(safe-area-inset-top,0px));
  background:color-mix(in srgb,var(--sx-paper) 90%,transparent);
  -webkit-backdrop-filter:saturate(1.4) blur(16px);backdrop-filter:saturate(1.4) blur(16px);
  border-bottom:1px solid var(--sx-line);box-shadow:0 16px 40px -18px rgba(0,0,0,0);
  transform:translateY(-101%);visibility:hidden;
  transition:transform .34s var(--sx-ease-in),box-shadow .34s ease,visibility 0s linear .34s}
@media (min-width:900px){ .sx-tuck .sx-in{padding-bottom:10px} }
.sx-tuck.sx-open .sx-in{transform:none;visibility:visible;box-shadow:0 16px 40px -18px rgba(0,0,0,.5);
  transition:transform .46s cubic-bezier(.2,.9,.25,1.08),box-shadow .46s ease,visibility 0s}
/* the tab: a little glass lip hanging from the top edge, the arrow in the app's color */
.sx-tuck .sx-pull{display:grid;place-items:center;position:fixed;left:50%;top:env(safe-area-inset-top,0px);z-index:2;
  width:46px;height:20px;margin:0 0 0 -23px;padding:0;box-sizing:border-box;
  border:1px solid var(--sx-line);border-top:0;border-radius:0 0 13px 13px;
  background:color-mix(in srgb,var(--sx-paper) 80%,transparent);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);
  color:var(--app);cursor:pointer;opacity:.78;-webkit-tap-highlight-color:transparent;view-transition-name:sx-pull;
  transform:translateY(var(--sx-py,0px));
  transition:transform .34s var(--sx-ease-in),opacity .2s var(--sx-ease),background-color .2s var(--sx-ease)}
.sx-tuck .sx-pull::before{content:"";position:absolute;inset:-6px -18px -14px}   /* a bigger target than it looks */
.sx-tuck .sx-pull svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:2.6;stroke-linecap:round;stroke-linejoin:round;
  transition:rotate .36s var(--sx-ease)}
.sx-tuck .sx-pull:hover,.sx-tuck .sx-pull:focus-visible,.sx-tuck.sx-open .sx-pull{opacity:1}
.sx-tuck .sx-pull:focus-visible{outline:2px solid var(--app);outline-offset:2px}
.sx-tuck.sx-open .sx-pull{background:var(--sx-paper);transition:transform .46s cubic-bezier(.2,.9,.25,1.08),opacity .2s,background-color .2s}
.sx-tuck.sx-open .sx-pull svg{rotate:180deg}
@media (prefers-reduced-motion:reduce){ .sx-tuck .sx-in,.sx-tuck .sx-pull,.sx-tuck .sx-pull svg{transition:none!important} }
@media print{ .sx-pull{display:none!important} }
"""

TUCK_JS = r"""<script>
(function(){ /* suite: the bar hides behind a pull-out tab */
  var bar=document.querySelector('.sx-bar.sx-tuck'), pull=document.getElementById('sx-pull');
  var row=bar&&bar.querySelector('.sx-in'); if(!bar||!pull||!row) return;
  function open(){ return bar.classList.contains('sx-open'); }
  function drop(){ /* the tab rides down to sit just under the open bar */
    pull.style.setProperty('--sx-py',Math.max(0,row.offsetTop+row.offsetHeight-pull.offsetTop-1)+'px'); }
  function set(o){
    if(o===open()) return;
    if(o) drop(); else pull.style.removeProperty('--sx-py');
    bar.classList.toggle('sx-open',o); row.inert=!o;
    if(o) row.removeAttribute('aria-hidden'); else row.setAttribute('aria-hidden','true');
    pull.setAttribute('aria-expanded',o?'true':'false'); pull.setAttribute('aria-label',o?'Hide your apps':'Show your apps');
    if(!o){ /* anything the bar had open goes away with it */
      ['sx-gbtn','sx-ibtn'].forEach(function(id){ var b=document.getElementById(id); if(b && b.getAttribute('aria-expanded')==='true') b.click(); });
    }
  }
  row.inert=true; row.setAttribute('aria-hidden','true');
  pull.addEventListener('click',function(e){ e.stopPropagation(); set(!open()); });
  document.addEventListener('pointerdown',function(e){
    if(!open()) return; var t=e.target;
    if(t.closest && t.closest('.sx-in,.sx-pull,#sx-menu,#sx-ideas')) return;
    set(false);
  },true);
  /* Esc closes the app grid or Ideas first, then the bar */
  document.addEventListener('keydown',function(e){
    if(e.key!=='Escape' || !open()) return;
    var m=document.getElementById('sx-menu'), i=document.getElementById('sx-ideas');
    if((m && !m.hidden) || (i && !i.hidden)) return;
    set(false); pull.focus();
  },true);
  window.addEventListener('resize',function(){ if(open()) drop(); });
  window.addEventListener('pageshow',function(e){ if(e.persisted) set(false); });
})();
</script>"""


def icon_src(key, repo):
    if key == "protocol":
        return PROTOCOL_ICON if repo == "daily_schedule" else PROTOCOL_URL + PROTOCOL_ICON
    if key == "rail":
        return RAIL_ICON if repo == "the-rail" else RAIL_URL + RAIL_ICON
    if key == "gamelog":
        return GAMELOG_ICON if repo == "gamelog" else GAMELOG_URL + GAMELOG_ICON
    if key == "playback":
        return PLAYBACK_ICON if repo == "playback" else PLAYBACK_URL + PLAYBACK_ICON
    rel = "icons/%s-180.png" % key + (("?v=" + KITCHEN_ICON_V[key]) if key in KITCHEN_ICON_V else "")
    return rel if repo == "kitchen" else KITCHEN_BASE + rel

# ---- Ideas: a tiny wish list for each app, in the bar --------------------------
# One lightbulb button opens a small panel: a text box and a list you can tick
# off or delete, plus Copy list. Every app has its own list. Ideas are saved on
# the device first, then synced in the background to the ideas Worker
# (tools/ideas-worker.js, backed by the "app-ideas" D1 database) so they follow
# you between devices and Claude can read and update them. Offline just means
# "saved here, will sync".
IDEAS_WORKER = "https://ideas-sync.skyfro04.workers.dev"   # the Worker's address
# Must equal the Worker's WRITE_KEY secret. It sits in every app's page, so it
# only keeps strangers' scanners out; the Worker holds nothing but a wish list.
IDEAS_KEY = "omakJuBdO4ZE2rXXPBuWuxRRnt920iqn"

BULB_ICON = '<path d="M9.5 18h5M10.5 21h3M12 3a6 6 0 0 0-3.6 10.8c.7.6 1.1 1.4 1.1 2.2h5c0-.8.4-1.6 1.1-2.2A6 6 0 0 0 12 3z"/>'
IDEAS_BTN = ('<button class="sx-ibtn" id="sx-ibtn" type="button" aria-label="Ideas" title="Ideas" aria-haspopup="dialog" '
             'aria-expanded="false" aria-controls="sx-ideas"><svg viewBox="0 0 24 24" aria-hidden="true">' + BULB_ICON + '</svg></button>')
IDEAS_PANEL = """<div class="sx-ideas" id="sx-ideas" hidden><div class="sx-ipop" role="dialog" aria-label="Ideas">
  <div class="sx-ih"><b>Ideas</b><span class="sx-ist" id="sx-ist" role="status" aria-live="polite"></span></div>
  <form class="sx-iadd" id="sx-iform" autocomplete="off"><input id="sx-iin" type="text" maxlength="280" placeholder="Add a feature idea" aria-label="New idea" enterkeyhint="done"><button type="submit">Add</button></form>
  <ul class="sx-ilist" id="sx-ilist"></ul>
  <div class="sx-if"><button type="button" id="sx-icopy">Copy list</button><button type="button" id="sx-iclr">Clear done</button></div>
</div></div>"""

IDEAS_CSS = r"""
/* ---- Ideas ---- */
.sx-ibtn{margin-left:auto;flex:0 0 auto;width:40px;height:40px;border-radius:12px;border:1px solid var(--sx-line);background:transparent;
  color:var(--sx-dim);display:grid;place-items:center;cursor:pointer;padding:0;-webkit-tap-highlight-color:transparent;
  transition:background-color .18s var(--sx-ease),color .18s var(--sx-ease),scale .22s var(--sx-spring)}
.sx-ibtn svg{width:19px;height:19px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.sx-ibtn:hover,.sx-ibtn[aria-expanded="true"]{background:var(--sx-hover);color:var(--sx-ink)}
.sx-ibtn:active{scale:.96;transition-duration:.06s}
.sx-ibtn:focus-visible{outline:2px solid var(--app);outline-offset:2px}
.sx-ibtn + .sx-gbtn{margin-left:0}
@media (min-width:900px){ .sx-ibtn{margin-left:0} }
/* when the tabs would run into the button, every tab but the current one shows just its icon (see fit() below) */
.sx-compact .sx-t:not([aria-current="page"]){font-size:0;gap:0;padding:0 11px}

.sx-ideas{position:fixed;inset:0;z-index:310;font-family:'Manrope',system-ui,-apple-system,'Segoe UI',sans-serif;-webkit-font-smoothing:antialiased;color:var(--sx-ink,#1F1A14)}
.sx-ideas[hidden]{display:none}
.sx-ideas *{box-sizing:border-box}
.sx-ipop{position:absolute;top:calc(60px + env(safe-area-inset-top,0px));right:var(--sx-gut,16px);width:min(380px,calc(100vw - 2 * var(--sx-gut,16px)));
  max-height:calc(100dvh - 84px - env(safe-area-inset-top,0px));display:flex;flex-direction:column;padding:14px;border-radius:22px;
  background:var(--sx-paper,#FAF6F0);border:1px solid var(--sx-line,#DDD3C2);box-shadow:0 24px 60px -18px rgba(0,0,0,.45);
  transform-origin:top right;animation:sx-pop .2s cubic-bezier(.2,.9,.3,1.2)}
.sx-ih{display:flex;align-items:baseline;justify-content:space-between;gap:10px;margin:0 2px 10px}
.sx-ih b{font-family:'Fraunces',Georgia,serif;font-style:italic;font-weight:600;font-size:20px;letter-spacing:-.01em;line-height:1}
.sx-ist{color:var(--sx-dim);font:700 11.5px/1 'Manrope',system-ui,sans-serif;white-space:nowrap}
.sx-iadd{display:flex;gap:8px;margin:0 0 8px}
.sx-iadd input{flex:1;min-width:0;height:42px;padding:0 12px;border-radius:12px;border:1px solid var(--sx-line);background:transparent;
  color:var(--sx-ink);font:600 16px/1 'Manrope',system-ui,sans-serif}
.sx-iadd input::placeholder{color:var(--sx-dim)}
.sx-iadd input:focus{outline:2px solid var(--sx-ac,#1E3550);outline-offset:1px}
.sx-iadd button{height:42px;padding:0 16px;border-radius:12px;border:0;background:var(--sx-ac,#1E3550);color:var(--sx-on,#FFF8EF);cursor:pointer;
  font:800 13px/1 'Manrope',system-ui,sans-serif}
.sx-ilist{list-style:none;margin:0;padding:0;overflow-y:auto;overscroll-behavior:contain;min-height:0;flex:1 1 auto}
.sx-ii{display:flex;align-items:flex-start;gap:10px;padding:10px 4px;border-top:1px solid var(--sx-line)}
.sx-ii:first-child{border-top:0}
.sx-ick{flex:0 0 auto;width:22px;height:22px;margin-top:1px;border-radius:50%;border:1.8px solid var(--sx-dim);background:transparent;padding:0;
  cursor:pointer;display:grid;place-items:center;color:var(--sx-on,#FFF8EF)}
.sx-ick svg{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:3;stroke-linecap:round;stroke-linejoin:round;opacity:0}
.sx-ii.sx-done .sx-ick{background:var(--sx-ac,#1E3550);border-color:var(--sx-ac,#1E3550)}
.sx-ii.sx-done .sx-ick svg{opacity:1}
.sx-itx{flex:1;min-width:0;font:600 14.5px/1.35 'Manrope',system-ui,sans-serif;overflow-wrap:anywhere}
.sx-ii.sx-done .sx-itx{color:var(--sx-dim);text-decoration:line-through}
.sx-idel{flex:0 0 auto;width:28px;height:28px;margin:-2px -4px 0 0;padding:0;border:0;border-radius:8px;background:transparent;color:var(--sx-dim);
  cursor:pointer;display:grid;place-items:center}
.sx-idel svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round}
.sx-idel:hover{background:var(--sx-hover);color:var(--sx-ink)}
.sx-iempty{list-style:none;margin:6px 2px 4px;color:var(--sx-dim);font:600 13.5px/1.45 'Manrope',system-ui,sans-serif}
.sx-if{display:flex;gap:8px;margin-top:10px;padding-top:10px;border-top:1px solid var(--sx-line)}
.sx-if button{flex:1;height:36px;border-radius:10px;border:1px solid var(--sx-line);background:transparent;color:var(--sx-ink);cursor:pointer;
  font:700 12.5px/1 'Manrope',system-ui,sans-serif}
.sx-if button:hover:not(:disabled){background:var(--sx-hover)}
.sx-if button:disabled{opacity:.45;cursor:default}
.sx-ideas button:focus-visible{outline:2px solid var(--sx-ac,#1E3550);outline-offset:2px}
@media (prefers-reduced-motion:reduce){ .sx-ipop{animation:none} }
@media print{ .sx-ideas{display:none} }
"""

IDEAS_JS = r"""<script>
(function(){ /* suite: Ideas, a small wish list for this app. Saved on this device, synced to the ideas Worker so Claude can read it */
  var bar=document.querySelector('.sx-bar'), btn=document.getElementById('sx-ibtn'), pan=document.getElementById('sx-ideas');
  if(!bar||!btn||!pan) return;
  var APP=bar.getAttribute('data-app')||'', KEY='suite_ideas_v2_'+APP, URLKEY='suite_ideas_url', DAY=86400000,
      WORKER='@@IDEAS_WORKER@@', TOKEN='@@IDEAS_KEY@@', mem=[];
  var NAMES={kitchen:'Kitchen',grocery:'Grocery',lift:'Lift',dishlog:'DishLog',protocol:'Protocol',rail:'Rail',gamelog:'Game Log',playback:'Playback'};
  var LABEL=NAMES[APP]||'this app';
  var VARS=['--sx-kitchen','--sx-grocery','--sx-lift','--sx-dishlog','--sx-protocol','--sx-rail','--sx-gamelog','--sx-playback',
            '--sx-on','--sx-paper','--sx-ink','--sx-dim','--sx-line','--sx-hover'];
  var form=pan.querySelector('#sx-iform'), input=pan.querySelector('#sx-iin'), list=pan.querySelector('#sx-ilist'),
      copyB=pan.querySelector('#sx-icopy'), clrB=pan.querySelector('#sx-iclr'), stat=pan.querySelector('#sx-ist');
  input.placeholder='Add an idea for '+LABEL;

  /* On narrower windows the tabs and this button don't both fit. Measure the real thing (fonts included) and, only if they
     would touch, let every tab but the current one show just its icon. */
  function fit(){
    bar.classList.remove('sx-compact');
    var tabs=bar.querySelector('.sx-tabs'); if(!tabs || getComputedStyle(tabs).display==='none' || !tabs.lastElementChild) return;
    if(tabs.lastElementChild.getBoundingClientRect().right > btn.getBoundingClientRect().left - 10) bar.classList.add('sx-compact');
  }
  fit(); window.addEventListener('resize',fit);
  if(document.fonts && document.fonts.ready) document.fonts.ready.then(fit);

  /* ---- storage: every idea is {id,text,done,deleted,t (made),u (last changed)}. A deleted idea stays as a small marker for
     30 days so another device can't bring it back. ---- */
  function good(x){ return x && typeof x.id==='string' && typeof x.text==='string'; }
  function load(){
    var a; try{ var r=localStorage.getItem(KEY); a=r?JSON.parse(r):[]; }catch(e){ a=mem; }
    return Array.isArray(a)?a.filter(good):[];
  }
  function put(a){ mem=a; try{ localStorage.setItem(KEY,JSON.stringify(a)); }catch(e){} }
  function live(a){ return a.filter(function(x){ return !x.deleted; }); }
  function merge(a,b){   /* same idea on two sides: the one changed last wins */
    var m={}; a.concat(b).forEach(function(x){ if(!good(x)) return; var o=m[x.id]; if(!o || (x.u||0)>(o.u||0)) m[x.id]=x; });
    var cut=Date.now()-30*DAY;
    return Object.keys(m).map(function(k){ return m[k]; }).filter(function(x){ return !(x.deleted && (x.u||0)<cut); });
  }
  function plain(){
    var rows=live(load()).filter(function(x){ return !x.done; }).sort(function(a,b){ return (a.t||0)-(b.t||0); });
    if(!rows.length) return '';
    return ['## '+LABEL].concat(rows.map(function(x){ return '- '+x.text; })).join(String.fromCharCode(10));
  }

  /* ---- sync: saved here first, then sent in the background. Failing is fine; it tries again on the next change. ---- */
  var busy=false, again=false, timer=null;
  function say(s){ stat.textContent=s; }
  function endpoint(){ var u=''; try{ u=localStorage.getItem(URLKEY)||''; }catch(e){} return (u||WORKER).replace(/\/+$/,''); }
  function schedule(ms){ clearTimeout(timer); timer=setTimeout(sync, ms==null?600:ms); }
  function sync(){
    if(!window.fetch) return;
    if(navigator.onLine===false){ say('Offline · saved here'); return; }
    if(busy){ again=true; return; }
    busy=true; again=false; say('Syncing…');
    fetch(endpoint()+'/sync/'+APP,{method:'POST',headers:{'content-type':'application/json','x-ideas-key':TOKEN},body:JSON.stringify({items:load()})})
      .then(function(r){ if(!r.ok) throw new Error('http '+r.status); return r.json(); })
      .then(function(j){ put(merge(load(), j.items||[])); say('Synced'); if(!pan.hidden) render(); })
      .catch(function(){ say('Not synced yet'); })
      .then(function(){ busy=false; if(again) schedule(300); });
  }
  schedule(1500);
  window.addEventListener('online',function(){ schedule(300); });
  document.addEventListener('visibilitychange',function(){ if(!document.hidden && !pan.hidden) schedule(300); });

  /* ---- panel ---- */
  function mk(tag,cls,txt){ var e=document.createElement(tag); if(cls) e.className=cls; if(txt!=null) e.textContent=txt; return e; }
  var SVG_CK='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
  var SVG_X='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';

  function render(){
    var pool=live(load()).sort(function(a,b){ return (a.done?1:0)-(b.done?1:0) || (b.t||0)-(a.t||0); });
    list.textContent='';
    if(!pool.length) list.appendChild(mk('li','sx-iempty','Nothing yet. Jot down anything you wish '+LABEL+' did.'));
    pool.forEach(function(x){
      var li=mk('li','sx-ii'+(x.done?' sx-done':'')); li.setAttribute('data-id',x.id);
      var ck=mk('button','sx-ick'); ck.type='button'; ck.setAttribute('role','checkbox'); ck.setAttribute('aria-checked',x.done?'true':'false');
      ck.setAttribute('aria-label',(x.done?'Mark not done: ':'Mark done: ')+x.text); ck.innerHTML=SVG_CK;
      li.appendChild(ck); li.appendChild(mk('span','sx-itx',x.text));
      var dl=mk('button','sx-idel'); dl.type='button'; dl.setAttribute('aria-label','Delete idea: '+x.text); dl.innerHTML=SVG_X;
      li.appendChild(dl); list.appendChild(li);
    });
    copyB.disabled=!plain();
    clrB.disabled=!pool.some(function(x){ return x.done; });
  }
  function paint(){ /* the panel lives on <body>, so hand it the bar's current colors */
    var cs=getComputedStyle(bar);
    VARS.forEach(function(v){ pan.style.setProperty(v,cs.getPropertyValue(v)); });
    pan.style.setProperty('--sx-ac',cs.getPropertyValue('--app'));
  }
  function set(o){
    btn.setAttribute('aria-expanded',o?'true':'false');
    if(!o){ pan.hidden=true; return; }
    var g=document.getElementById('sx-gbtn'); if(g && g.getAttribute('aria-expanded')==='true') g.click();
    if(pan.parentNode!==document.body) document.body.appendChild(pan);
    paint(); pan.hidden=false; render(); input.focus({preventScroll:true}); schedule(0);
  }

  btn.addEventListener('click',function(e){ e.stopPropagation(); set(pan.hidden); });
  pan.addEventListener('click',function(e){ if(e.target===pan) set(false); });
  document.addEventListener('keydown',function(e){ if(e.key==='Escape' && !pan.hidden){ set(false); btn.focus(); } });
  window.addEventListener('pageshow',function(e){ if(e.persisted){ pan.hidden=true; btn.setAttribute('aria-expanded','false'); } });  /* only when the page comes back from the back/forward cache */
  window.addEventListener('storage',function(e){ if(e.key===KEY && !pan.hidden) render(); });

  form.addEventListener('submit',function(e){
    e.preventDefault();
    var v=input.value.replace(/\s+/g,' ').trim(); if(!v){ input.value=''; return; }
    var n=Date.now(), a=load(); a.push({id:n.toString(36)+Math.random().toString(36).slice(2,6), text:v.slice(0,280), done:0, deleted:0, t:n, u:n});
    put(a); input.value=''; render(); schedule(); input.focus({preventScroll:true});
  });
  list.addEventListener('click',function(e){
    var li=e.target.closest('.sx-ii'); if(!li) return;
    var id=li.getAttribute('data-id'), a=load(), n=Date.now();
    if(e.target.closest('.sx-ick')){ a.forEach(function(x){ if(x.id===id){ x.done=x.done?0:1; x.u=n; } }); }
    else if(e.target.closest('.sx-idel')){ a.forEach(function(x){ if(x.id===id){ x.deleted=1; x.text=''; x.u=n; } }); }
    else return;
    put(a); render(); schedule();
  });
  clrB.addEventListener('click',function(){
    var n=Date.now(), a=load(); a.forEach(function(x){ if(x.done && !x.deleted){ x.deleted=1; x.text=''; x.u=n; } });
    put(a); render(); schedule();
  });
  copyB.addEventListener('click',function(){
    var t=plain(); if(!t) return;
    function ok(){ copyB.textContent='Copied'; setTimeout(function(){ copyB.textContent='Copy list'; },1400); }
    function fallback(){
      var ta=document.createElement('textarea'); ta.value=t; ta.setAttribute('readonly',''); ta.style.cssText='position:fixed;top:0;left:0;opacity:0';
      document.body.appendChild(ta); ta.select();
      try{ document.execCommand('copy'); ok(); }catch(err){ copyB.textContent='Copy failed'; }
      document.body.removeChild(ta);
    }
    if(navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(ok,fallback); else fallback();
  });
})();
</script>"""
IDEAS_JS = IDEAS_JS.replace("@@IDEAS_WORKER@@", IDEAS_WORKER).replace("@@IDEAS_KEY@@", IDEAS_KEY)


CSS = """<!-- suite:css vVERSION · shared by Kitchen, Grocery, Lift, DishLog, Protocol, Rail, Game Log, Playback — edit tools/suite.py in the kitchen repo, not here -->
<style id="suite-css">
/* App colors come from each app's home-screen icon, so the bar, the icon and
   the page all agree. The tab for every app carries its own color, so the
   whole set reads as one color-coded system wherever you are in it. */
.sx-bar{
  --sx-kitchen:#7A2E1E; --sx-grocery:#2D5840; --sx-lift:#A8522B; --sx-dishlog:#6A2347; --sx-protocol:#1E3550; --sx-rail:#3A2A63; --sx-gamelog:#242B5C; --sx-playback:#7B2482;
  --sx-on:#FFF8EF;
  --sx-paper:#FAF6F0; --sx-ink:#1F1A14; --sx-dim:#7D7262; --sx-line:#DDD3C2; --sx-hover:#EFE7DA;
}
@media (prefers-color-scheme:dark){ .sx-bar:not(.sx-light){
  --sx-kitchen:#E8987C; --sx-grocery:#7CC39A; --sx-lift:#EE9C66; --sx-dishlog:#DD8DB2; --sx-protocol:#5FE6B0; --sx-rail:#B9A6F2; --sx-gamelog:#F5B63F; --sx-playback:#E58AE8;
  --sx-on:#15120E;
  --sx-paper:#17140F; --sx-ink:#F1EADF; --sx-dim:#A0947F; --sx-line:#3B342B; --sx-hover:#2A251E;
}}
.sx-bar.sx-dark{
  --sx-kitchen:#E8987C; --sx-grocery:#7CC39A; --sx-lift:#EE9C66; --sx-dishlog:#DD8DB2; --sx-protocol:#5FE6B0; --sx-rail:#B9A6F2; --sx-gamelog:#F5B63F; --sx-playback:#E58AE8;
  --sx-on:#15120E;
}
/* layout tokens every app's own layout lines up with. No width cap: on a
   computer the apps use the whole window; each app decides how many columns. */
:root{ --sx-max:100000px; --sx-gut:clamp(16px,2vw,40px); --sx-barh:56px; }

.sx-bar{position:relative;z-index:40;background:var(--sx-paper);border-bottom:1px solid var(--sx-line);
  font-family:'Manrope',system-ui,-apple-system,'Segoe UI',sans-serif;-webkit-font-smoothing:antialiased;color:var(--sx-ink)}
.sx-in{max-width:var(--sx-max);margin:0 auto;box-sizing:border-box;min-height:52px;
  padding:calc(8px + env(safe-area-inset-top,0px)) var(--sx-gut) 8px;display:flex;align-items:center;gap:18px}
.sx-id{display:flex;align-items:center;gap:10px;flex:0 1 auto;min-width:0}
.sx-tile{width:32px;height:32px;border-radius:7.5px;display:block;background:var(--app);flex:0 0 auto;
  box-shadow:0 0 0 .5px rgba(0,0,0,.12),0 2px 6px -2px rgba(0,0,0,.3)}
.sx-name{font-family:'Fraunces',Georgia,serif;font-style:italic;font-weight:600;font-size:21px;letter-spacing:-.01em;line-height:1;color:var(--sx-ink);white-space:nowrap}
.sx-t svg,.sx-gbtn svg{fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}

/* phone: app name on the left, the grid button on the right */
.sx-gbtn{margin-left:auto;flex:0 0 auto;width:40px;height:40px;border-radius:12px;border:1px solid var(--sx-line);background:transparent;
  color:var(--sx-dim);display:grid;place-items:center;cursor:pointer;padding:0;-webkit-tap-highlight-color:transparent;transition:background .15s,color .15s,scale .22s var(--sx-spring)}
.sx-gbtn svg{width:19px;height:19px}
.sx-gbtn[aria-expanded="true"]{background:var(--sx-hover);color:var(--sx-ink)}
.sx-menu{position:fixed;inset:0;z-index:300}
.sx-menu[hidden]{display:none}
.sx-pop{position:absolute;top:calc(56px + env(safe-area-inset-top,0px));right:var(--sx-gut);width:min(340px,calc(100vw - 2 * var(--sx-gut)));
  box-sizing:border-box;padding:10px;border-radius:22px;background:var(--sx-paper);border:1px solid var(--sx-line);
  box-shadow:0 24px 60px -18px rgba(0,0,0,.45);display:grid;grid-template-columns:repeat(4,1fr);gap:4px;
  transform-origin:top right;animation:sx-pop .2s cubic-bezier(.2,.9,.3,1.2)}
@keyframes sx-pop{from{opacity:0;transform:scale(.9)}to{opacity:1;transform:none}}
.sx-cell{display:flex;flex-direction:column;align-items:center;gap:7px;padding:12px 4px 10px;border-radius:16px;text-decoration:none;
  color:var(--sx-ink);font:700 12px/1.1 'Manrope',system-ui,sans-serif;-webkit-tap-highlight-color:transparent}
.sx-cell img{width:54px;height:54px;border-radius:12.5px;display:block;background:var(--c);
  box-shadow:0 0 0 .5px rgba(0,0,0,.12),0 3px 8px -3px rgba(0,0,0,.35)}
.sx-cell:active{background:var(--sx-hover)}
.sx-cell[aria-current="page"]{background:var(--sx-hover)}
.sx-cell[aria-current="page"] b{color:var(--sx-dim);font-weight:700}
.sx-cell b{font-weight:700}
.sx-tabs{display:none}
@media (prefers-reduced-motion:reduce){.sx-pop{animation:none}}

/* computer and tablet: the full bar of tabs */
.sx-t{flex:0 0 auto;display:inline-flex;align-items:center;gap:7px;height:36px;padding:0 14px 0 11px;box-sizing:border-box;
  border-radius:999px;border:1px solid transparent;background:transparent;color:var(--sx-dim);text-decoration:none;
  font:700 12.5px/1 'Manrope',system-ui,sans-serif;letter-spacing:.02em;white-space:nowrap;transition:background .15s,color .15s,border-color .15s,scale .22s var(--sx-spring)}
.sx-t svg{width:16px;height:16px;color:var(--c);flex:0 0 auto}
.sx-t:hover{background:var(--sx-hover);color:var(--sx-ink)}
.sx-t:focus-visible,.sx-gbtn:focus-visible,.sx-cell:focus-visible{outline:2px solid var(--app);outline-offset:2px}
.sx-t[aria-current="page"]{background:var(--c);border-color:var(--c);color:var(--sx-on)}
.sx-t[aria-current="page"] svg{color:inherit}
@media (min-width:900px){
  .sx-bar{position:sticky;top:0;z-index:70;background:color-mix(in srgb,var(--sx-paper) 88%,transparent);
    -webkit-backdrop-filter:saturate(1.4) blur(14px);backdrop-filter:saturate(1.4) blur(14px)}
  .sx-in{min-height:var(--sx-barh)}
  .sx-tabs{display:flex;gap:6px;margin-left:auto;flex:0 1 auto;min-width:0}
  .sx-gbtn,.sx-menu{display:none!important}
}
@media print{.sx-bar{display:none}}

/* Moving between apps: they all live on frostie4life9.github.io, so the
   browser can cross-fade one page into the next instead of cutting. The bar
   is its own layer, so it holds still and just changes color and name,
   while the page underneath settles in. Safari 18.2+ and Chrome; anything
   older just navigates as before. */
@view-transition{navigation:auto}
.sx-bar{view-transition-name:sx-bar}
::view-transition-group(sx-bar){animation-duration:.4s;animation-timing-function:cubic-bezier(.2,.8,.2,1)}
::view-transition-old(root){animation:sx-leave .2s ease-in both}
::view-transition-new(root){animation:sx-arrive .42s cubic-bezier(.2,.8,.2,1) .06s both}
@keyframes sx-leave{to{opacity:0;transform:scale(.985)}}
@keyframes sx-arrive{from{opacity:0;transform:translateY(14px)}}
@media (prefers-reduced-motion:reduce){
  ::view-transition-group(*),::view-transition-old(*),::view-transition-new(*){animation:none!important}
}

/* ---- motion: one feel across every app ----
   Shared curves, a soft press under the finger on anything tappable, and
   colors that ease instead of flipping. Everything here has zero
   specificity (:where), so any app rule that says otherwise wins. The press
   uses the separate `scale` property, so it stacks with whatever transform
   an element already has instead of fighting it. */
:root{ --sx-ease:cubic-bezier(.2,.8,.2,1); --sx-ease-in:cubic-bezier(.4,0,.9,.5); --sx-spring:cubic-bezier(.3,1.35,.5,1); }
:where(button,[role=button],[role=tab],[role=checkbox],summary,select,a.sx-t,.sx-cell,.sx-gbtn){
  transition:background-color .18s var(--sx-ease),color .18s var(--sx-ease),border-color .18s var(--sx-ease),
             box-shadow .22s var(--sx-ease),opacity .2s var(--sx-ease),scale .22s var(--sx-spring)}
:where(button:not(:disabled),[role=button],[role=tab],summary,a.sx-t,.sx-cell,.sx-gbtn):active{scale:.96;transition-duration:.06s}
:where(input,textarea,select){transition:border-color .18s var(--sx-ease),background-color .18s var(--sx-ease),box-shadow .2s var(--sx-ease)}
/* the sliding highlight behind segmented controls and tab rows (SX.pill) */
.sx-pill{position:absolute;left:0;top:0;z-index:0;pointer-events:none;border-radius:10px;will-change:transform,width}
.sx-pilled > :not(.sx-pill){position:relative;z-index:1}
.sx-menu.sx-out .sx-pop{animation:sx-pop-out .14s var(--sx-ease-in) both}
@keyframes sx-pop-out{to{opacity:0;transform:scale(.94)}}
@media (prefers-reduced-motion:reduce){
  :where(*){scale:none!important}
  .sx-menu.sx-out .sx-pop{animation:none}
}
/*IDEAS_CSS*/
</style>
<!-- /suite:css -->"""
CSS = CSS.replace("/*IDEAS_CSS*/", IDEAS_CSS + TUCK_CSS)


GRID_ICON = '<rect x="4" y="4" width="6" height="6" rx="1.6"/><rect x="14" y="4" width="6" height="6" rx="1.6"/><rect x="4" y="14" width="6" height="6" rx="1.6"/><rect x="14" y="14" width="6" height="6" rx="1.6"/>'

MENU_JS = """<script>
(function(){ /* suite: open/close the app grid on phones */
  var b=document.getElementById('sx-gbtn'), m=document.getElementById('sx-menu'); if(!b||!m) return;
  var t=null;
  function set(o){ b.setAttribute('aria-expanded',o?'true':'false'); clearTimeout(t); m.classList.remove('sx-out');
    if(o){ m.hidden=false; var f=m.querySelector('.sx-cell'); if(f) f.focus({preventScroll:true}); return; }
    if(m.hidden) return;
    /* let the grid shrink away instead of vanishing */
    if(window.SX && !SX.still()){ m.classList.add('sx-out'); t=setTimeout(function(){ m.hidden=true; m.classList.remove('sx-out'); },140); }
    else m.hidden=true; }
  /* a grid that is on its way out counts as closed, so tapping the button
     again mid-close reopens it rather than closing it a second time */
  function shut(){ return m.hidden || m.classList.contains('sx-out'); }
  b.addEventListener('click',function(e){ e.stopPropagation(); set(shut()); });
  m.addEventListener('click',function(e){ if(!e.target.closest('.sx-cell')||e.target.closest('[aria-current]')) set(false); });
  document.addEventListener('keydown',function(e){ if(e.key==='Escape'&&!shut()){ set(false); b.focus(); } });
  window.addEventListener('pageshow',function(){ clearTimeout(t); m.classList.remove('sx-out'); m.hidden=true; b.setAttribute('aria-expanded','false'); });
})();
</script>"""

MOTION_JS = """<script>
/* suite motion helpers (window.SX), shared by every app. Each one is a
   no-op extra: if the browser can't animate or you've asked for reduced
   motion, the change just happens, exactly as it did before.
     SX.flip(root, sel, change)  redraw a list and let the items that stay
                                 glide to their new spots; new ones fade in
     SX.enter(root, sel, dir)    play a short staggered entrance on fresh content
     SX.pill(row, activeSel)     slide a highlight to the selected tab/chip
     SX.expand(el, open, apply)  open or close a block by its height
     SX.morph(root, sel, prop, change)  bars and meters ease to their new size
     SX.bump(el)                 a small pop for a value that just changed */
(function(){
  if(window.SX) return;
  var mq=window.matchMedia?matchMedia('(prefers-reduced-motion: reduce)'):null;
  var E='cubic-bezier(.2,.8,.2,1)', SPRING='cubic-bezier(.3,1.25,.5,1)';
  function still(){ return !!(mq&&mq.matches) || typeof Element.prototype.animate!=='function'; }
  function q(x){ return typeof x==='string'?document.querySelector(x):x; }
  function keyOf(el,kf){ return kf?kf(el):(el.getAttribute('data-sx-key')||el.getAttribute('data-id')||el.getAttribute('data-k')||el.id||null); }
  function quietCss(el){ /* a redraw should not replay an entrance the item already did */
    try{ el.getAnimations({subtree:true}).forEach(function(a){ if(a.animationName) a.cancel(); }); }catch(e){} }

  function flip(root,sel,change,o){
    o=o||{}; root=q(root);
    if(!root || still()){ change(); return; }
    var before={}, vh=window.innerHeight;
    root.querySelectorAll(sel).forEach(function(el){
      var k=keyOf(el,o.key); if(k==null || before[k]) return;
      var r=el.getBoundingClientRect(); if(!r.width && !r.height) return;
      before[k]=r;
    });
    change();
    var seen={}, n=0;
    root.querySelectorAll(sel).forEach(function(el){
      var k=keyOf(el,o.key); if(k==null || seen[k]) return; seen[k]=1;
      var b=before[k], r=el.getBoundingClientRect();
      if(!r.width && !r.height) return;
      if(r.bottom<-40 || r.top>vh+40){ if(b) quietCss(el); return; }
      if(b){
        quietCss(el);
        var dx=b.left-r.left, dy=b.top-r.top;
        if(Math.abs(dx)<1 && Math.abs(dy)<1) return;
        if(Math.abs(dy)>vh) dy=dy>0?vh*.5:-vh*.5;
        el.animate([{translate:dx+'px '+dy+'px'},{translate:'0 0'}],{duration:o.dur||340,easing:E});
      } else if(o.enter!==false){
        quietCss(el);
        el.animate([{opacity:0,translate:'0 6px',scale:.985},{opacity:1,translate:'0 0',scale:1}],
                   {duration:260,delay:Math.min(n++,8)*24,easing:E,fill:'backwards'});
      }
    });
  }

  function enter(root,sel,dir,o){
    o=o||{}; root=q(root); if(!root || still()) return;
    var els=sel?root.querySelectorAll(sel):root.children, vh=window.innerHeight, i=0;
    var from=dir==='left'?'-18px 0':dir==='right'?'18px 0':dir==='none'?'0 0':'0 8px';
    Array.prototype.forEach.call(els,function(el){
      if(el.classList && el.classList.contains('sx-pill')) return;
      var r=el.getBoundingClientRect(); if(r.bottom<0 || r.top>vh || !r.height) return;
      quietCss(el);
      el.animate([{opacity:0,translate:from},{opacity:1,translate:'0 0'}],
                 {duration:o.dur||300,delay:Math.min(i++,10)*(o.step==null?30:o.step),easing:E,fill:'backwards'});
    });
  }

  var rows=[];
  function pill(row,activeSel,o){
    row=q(row); if(!row) return;
    var rec=null; rows.forEach(function(x){ if(x.row===row) rec=x; });
    if(!rec){ rec={row:row, sel:activeSel, last:null, o:o||{}}; rows.push(rec); watch(rec); }
    rec.sel=activeSel||rec.sel; place(rec,true);
  }
  function place(rec,animate){
    var row=rec.row, p=row.querySelector(':scope > .sx-pill');
    if(!p){ p=document.createElement('span'); p.className='sx-pill'+(rec.o.cls?' '+rec.o.cls:''); p.setAttribute('aria-hidden','true'); row.insertBefore(p,row.firstChild); }
    if(!row.classList.contains('sx-pilled')){ row.classList.add('sx-pilled');
      if(getComputedStyle(row).position==='static') row.style.position='relative'; }
    var a=row.querySelector(rec.sel);
    if(!a || !a.offsetWidth){ p.style.opacity='0'; rec.last=null; return; }
    var now={x:a.offsetLeft, y:a.offsetTop, w:a.offsetWidth, h:a.offsetHeight}, last=rec.last;
    rec.last=now;
    p.style.opacity='1'; p.style.width=now.w+'px'; p.style.height=now.h+'px';
    p.style.transform='translate('+now.x+'px,'+now.y+'px)';
    if(animate && last && !still() && (last.x!==now.x || last.y!==now.y || last.w!==now.w)){
      p.animate([{transform:'translate('+last.x+'px,'+last.y+'px)',width:last.w+'px',height:last.h+'px'},
                 {transform:'translate('+now.x+'px,'+now.y+'px)',width:now.w+'px',height:now.h+'px'}],
                {duration:360,easing:SPRING});
    }
  }
  function watch(rec){ if(window.ResizeObserver){ new ResizeObserver(function(){ place(rec,false); }).observe(rec.row); } }
  window.addEventListener('resize',function(){ rows.forEach(function(r){ place(r,false); }); });

  function expand(el,open,apply){
    el=q(el); if(!el){ apply(open); return; }
    if(el._sx){ el._sx.cancel(); el._sx=null; }
    if(still()){ apply(open); return; }
    var cs, h, f, a;
    if(open){
      apply(true); cs=getComputedStyle(el); h=el.offsetHeight; if(!h) return;
      f={height:h+'px',paddingTop:cs.paddingTop,paddingBottom:cs.paddingBottom,marginTop:cs.marginTop,marginBottom:cs.marginBottom,opacity:1};
      el.style.overflow='hidden';
      a=el.animate([{height:'0px',paddingTop:'0px',paddingBottom:'0px',marginTop:'0px',marginBottom:'0px',opacity:0},f],{duration:300,easing:E});
    } else {
      cs=getComputedStyle(el); h=el.offsetHeight; if(!h){ apply(false); return; }
      f={height:h+'px',paddingTop:cs.paddingTop,paddingBottom:cs.paddingBottom,marginTop:cs.marginTop,marginBottom:cs.marginBottom,opacity:1};
      el.style.overflow='hidden';
      a=el.animate([f,{height:'0px',paddingTop:'0px',paddingBottom:'0px',marginTop:'0px',marginBottom:'0px',opacity:0}],{duration:240,easing:E});
    }
    el._sx=a;
    a.onfinish=function(){ el._sx=null; el.style.overflow=''; if(!open) apply(false); };
    a.oncancel=function(){ el.style.overflow=''; };
  }

  /* redraw something whose bars or meters are set inline (width:40%), and
     let each one ease from where it was instead of snapping */
  function morph(host,sel,prop,change){
    host=q(host); if(!host){ change(); return; }
    var old=Array.prototype.map.call(host.querySelectorAll(sel),function(e){ return e.style[prop]; });
    change();
    if(still()) return;
    var now=host.querySelectorAll(sel), to=Array.prototype.map.call(now,function(e){ return e.style[prop]; });
    Array.prototype.forEach.call(now,function(e,i){ if(old[i]===to[i]) return; e.style.transition='none'; e.style[prop]=old[i]!=null&&old[i]!==''?old[i]:'0'; });
    void host.offsetWidth;
    Array.prototype.forEach.call(now,function(e,i){ e.style.transition=''; e.style[prop]=to[i]; });
  }

  function bump(el){
    el=q(el); if(!el || still()) return;
    el.animate([{scale:1},{scale:1.08},{scale:1}],{duration:320,easing:SPRING});
  }

  /* <details> sections open and close by height instead of snapping.
     The toggle still happens for real, so anything listening for it works. */
  document.addEventListener('click',function(e){
    var sm=e.target.closest && e.target.closest('summary'); if(!sm || e.defaultPrevented) return;
    var d=sm.parentElement; if(!d || d.tagName!=='DETAILS' || d.hasAttribute('data-sx-still') || still()) return;
    e.preventDefault();
    if(d._sx){ d._sx.cancel(); d._sx=null; }
    var from=d.offsetHeight, opening=!d.open, to;
    d.style.overflow='hidden';
    if(opening){ d.open=true; to=d.offsetHeight; }
    else { d.open=false; to=d.offsetHeight; d.open=true; }
    var a=d.animate([{height:from+'px'},{height:to+'px'}],{duration:opening?320:240,easing:E});
    d._sx=a;
    a.onfinish=function(){ d._sx=null; d.style.overflow=''; if(!opening) d.open=false; };
    a.oncancel=function(){ d.style.overflow=''; };
    if(opening){ Array.prototype.forEach.call(d.children,function(c){ if(c!==sm) c.animate([{opacity:0},{opacity:1}],{duration:260,delay:60,easing:E,fill:'backwards'}); }); }
  });

  window.SX={still:still, flip:flip, enter:enter, pill:pill, expand:expand, morph:morph, bump:bump};
})();
</script>"""


def bar(here, repo):
    tabs, cells = [], []
    cur = None
    for key, label, fname, svg in APPS:
        if key == "protocol":
            href = "./" if repo == "daily_schedule" else PROTOCOL_URL
        elif key == "rail":
            href = "./" if repo == "the-rail" else RAIL_URL
        elif key == "gamelog":
            href = "./" if repo == "gamelog" else GAMELOG_URL
        elif key == "playback":
            href = "./" if repo == "playback" else PLAYBACK_URL
        else:
            href = fname if repo == "kitchen" else KITCHEN_BASE + fname
        attr = ' aria-current="page"' if key == here else ""
        if key == here:
            cur = (label, svg)
        tabs.append('<a class="sx-t" style="--c:var(--sx-%s)" href="%s" title="%s"%s><svg viewBox="0 0 24 24" aria-hidden="true">%s</svg>%s</a>'
                    % (key, href, label, attr, svg, label))
        cells.append('<a class="sx-cell" style="--c:var(--sx-%s)" href="%s"%s><img src="%s" alt="" width="54" height="54" decoding="async"><b>%s</b></a>'
                     % (key, href, attr, icon_src(key, repo), label))
    extra = " sx-dark" if here in ("protocol", "gamelog", "lift") else ""
    tuck = here not in NO_TUCK
    if tuck:
        extra += " sx-tuck"
    return ('<!-- suite:bar -->\n<nav class="sx-bar%(extra)s" style="--app:var(--sx-%(here)s)" data-app="%(here)s" aria-label="Your apps">%(pull)s<div class="sx-in">\n'
            '  <div class="sx-id"><img class="sx-tile" src="%(icon)s" alt="" width="32" height="32"><span class="sx-name">%(label)s</span></div>\n'
            '  <div class="sx-tabs">\n    %(tabs)s\n  </div>\n'
            '  %(ibtn)s\n'
            '  <button class="sx-gbtn" id="sx-gbtn" type="button" aria-label="Your apps" aria-haspopup="true" aria-expanded="false" aria-controls="sx-menu">'
            '<svg viewBox="0 0 24 24" aria-hidden="true">%(grid)s</svg></button>\n'
            '</div>\n<div class="sx-menu" id="sx-menu" hidden><div class="sx-pop">\n    %(cells)s\n</div></div>\n%(panel)s\n</nav>\n%(js)s\n<!-- /suite:bar -->'
            % dict(extra=extra, here=here, pull=(PULL_BTN if tuck else ""), icon=icon_src(here, repo), label=cur[0], tabs="\n    ".join(tabs),
                   ibtn=IDEAS_BTN, grid=GRID_ICON, cells="\n    ".join(cells), panel=IDEAS_PANEL,
                   js=MENU_JS + "\n" + IDEAS_JS + "\n" + (TUCK_JS + "\n" if tuck else "") + MOTION_JS))


TARGETS = {  # (repo, file) -> app key
    ("kitchen", "index.html"): "kitchen",
    ("kitchen", "grocery.html"): "grocery",
    ("kitchen", "workout.html"): "lift",
    ("kitchen", "dishlog.html"): "dishlog",
    ("daily_schedule", "index.html"): "protocol",
    ("the-rail", "index.html"): "rail",
    ("gamelog", "index.html"): "gamelog",
    ("playback", "index.html"): "playback",
}


def apply(path, repo, here):
    with io.open(path, encoding="utf-8") as f:
        s = f.read()
    css = CSS.replace("VERSION", SUITE_VERSION)
    b = bar(here, repo)
    # CSS: replace between markers, or insert just before </head>
    if "<!-- suite:css" in s:
        s = re.sub(r"<!-- suite:css.*?<!-- /suite:css -->", lambda m: css, s, flags=re.S)
    else:
        i = s.index("</head>")
        s = s[:i] + css + "\n" + s[i:]
    # bar: replace between markers, or place as the first thing in <body>
    if "<!-- suite:bar -->" in s:
        s = re.sub(r"<!-- suite:bar -->.*?<!-- /suite:bar -->", lambda m: b, s, flags=re.S)
    else:
        s = re.sub(r'\s*<nav class="applinks"[^>]*>.*?</nav>\n?', "\n", s, count=1, flags=re.S)
        m = re.search(r"<body[^>]*>", s)
        s = s[:m.end()] + "\n" + b + "\n" + s[m.end():]
    # the old per-app switcher styles are dead once the bar is in
    s = re.sub(r"[ \t]*\.applinks[^{}]*\{[^{}]*\}[ \t]*\n?", "", s)
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(s)


if __name__ == "__main__":
    roots = sys.argv[1:] or ["."]
    for root in roots:
        repo = os.path.basename(os.path.abspath(root))
        for (r, fn), key in TARGETS.items():
            if r == repo and os.path.exists(os.path.join(root, fn)):
                apply(os.path.join(root, fn), repo, key)
                print("suite v%s ->" % SUITE_VERSION, repo + "/" + fn)
