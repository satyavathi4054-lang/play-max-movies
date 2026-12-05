#!/usr/bin/env python3
from pathlib import Path
import re, sys

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
s = s.replace(
    '<script src="https://www.gstatic.com/firebasejs/10.12.2/firebase-database-compat.js"></script>',
    '<script src="https://www.gstatic.com/firebasejs/10.14.1/firebase-firestore-compat.js"></script>'
)
s = s.replace('let currentStreamUrl = CATALOG[0].videoUrl;', 'let currentStreamUrl = "";')
s = s.replace('function renderHome() {\n  const list =', '''function renderHome() {
  if (!CATALOG.length) {
    document.getElementById('mainContent').innerHTML = '<div class="section"><div class="sec-title">PLAY MAX</div><p style="padding:24px;color:#aaa">Loading movies from Firestore…</p></div>';
    return;
  }
  const list =''')
start = s.index('/* =========================================================\n   FIREBASE CONFIG PLACEHOLDER')
end = s.index('\nlet currentProfile =', start)
replacement = r'''/* PLAY MAX Admin app shares this Firebase project and Firestore schema. */
const FIREBASE_CONFIG = {
  apiKey: "AIzaSyCj3S6RQ6wXwsIOKnyOwPeNnDCM-xNB_SI",
  authDomain: "play-max-admin.firebaseapp.com",
  projectId: "play-max-admin",
  storageBucket: "play-max-admin.firebasestorage.app",
  messagingSenderId: "522414568243",
  appId: "1:522414568243:web:1157739854ab465be78446"
};

let CATALOG = [];
let catalogLoadError = "";
const FALLBACK_POSTER = "https://images.unsplash.com/photo-1485846234645-a62644f84728?w=600&q=80";
const FALLBACK_PERSON = "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=300&q=80";

function textValue(v, fallback = "") {
  return v == null ? fallback : String(v);
}
function peopleList(v, role) {
  const values = Array.isArray(v) ? v : textValue(v).split(",");
  return values.map(x => typeof x === "object" ? x : ({name:String(x).trim(), role, photo:FALLBACK_PERSON}))
    .filter(x => x && (x.name || x.director || x.cast))
    .map(x => ({name:textValue(x.name || x.director || x.cast), role:textValue(x.role, role), photo:textValue(x.photo, FALLBACK_PERSON)}));
}
function normalizeContent(doc, episodes = []) {
  const d = doc.data() || {};
  const series = d.type === "series" || d.type === "webseries";
  const languages = Array.isArray(d.languages) ? d.languages : [];
  const genres = Array.isArray(d.genres) ? d.genres : [];
  const audioLanguages = Array.isArray(d.audioLanguages) ? d.audioLanguages : [];
  const subtitleLanguages = Array.isArray(d.subtitleLanguages) ? d.subtitleLanguages : [];
  const cast = peopleList(d.cast, "Cast");
  const director = peopleList(d.director, "Director")[0] || {name:"Not listed", photo:FALLBACK_PERSON};
  const normalizedEpisodes = episodes.map(ep => ({
    id: ep.id,
    number: Number(ep.number) || 1,
    ep: "E" + (Number(ep.number) || 1) + " • " + textValue(ep.title, "Episode"),
    title: textValue(ep.title, "Episode"),
    season: Number(ep.season) || Number(d.season) || 1,
    dur: "",
    url: textValue(ep.url),
    thumb: textValue(d.poster, FALLBACK_POSTER)
  }));
  return {
    id: doc.id,
    title: textValue(d.title, "Untitled"),
    year: textValue(d.year, ""),
    type: series ? "Web Series" : "Movies",
    genre: genres[0] || "Drama",
    genres,
    lang: languages[0] || "Not specified",
    languages,
    imdb: textValue(d.imdbRating, "N/A"),
    imdbVotes: textValue(d.imdbVotes, ""),
    quality: textValue(d.posterLabel, "HD"),
    videoUrl: textValue(d.url, normalizedEpisodes[0]?.url || ""),
    poster: textValue(d.poster, FALLBACK_POSTER),
    banner: textValue(d.banner || d.poster, FALLBACK_POSTER),
    director,
    cast,
    synopsis: textValue(d.description, ""),
    audioLanguages,
    audioTrackCount: Number(d.audioTrackCount) || audioLanguages.length,
    subtitleLanguages,
    subtitleTrackCount: Number(d.subtitleTrackCount) || subtitleLanguages.length,
    downloadQualities: Array.isArray(d.downloadQualities) ? d.downloadQualities : [],
    episodes: series && normalizedEpisodes.length ? normalizedEpisodes : null
  };
}

async function initFirebaseCatalog() {
  try {
    if (!firebase.apps.length) firebase.initializeApp(FIREBASE_CONFIG);
    const db = firebase.firestore();
    const snap = await db.collection("content").get();
    const docs = snap.docs.filter(doc => {
      const t = (doc.data() || {}).type;
      return t === "movie" || t === "series" || t === "webseries";
    });
    const loaded = [];
    for (const doc of docs) {
      const d = doc.data() || {};
      let eps = [];
      if (d.type === "series" || d.type === "webseries") {
        const epSnap = await db.collection("content").doc(doc.id).collection("episodes").orderBy("number").get();
        eps = epSnap.docs.map(ep => ({id:ep.id, ...ep.data()}));
        if (!eps.length && d.url) eps = [{id:"legacy", number:Number(d.episodeNumber)||1, title:d.episodeTitle||"Episode 1", url:d.url, season:Number(d.season)||1}];
      }
      loaded.push(normalizeContent(doc, eps));
    }
    CATALOG = loaded;
    if (CATALOG.length) {
      currentStreamUrl = CATALOG.find(x => x.videoUrl)?.videoUrl || "";
      if (activeTab === "home") renderHome();
      else if (activeTab === "movies") renderGrid("Movies");
      else if (activeTab === "series") renderGrid("Web Series");
    } else {
      catalogLoadError = "No Movies or Web Series found in Firestore content collection.";
      toast(catalogLoadError);
      if (activeTab === "home") renderHome();
    }
    console.log("PLAY MAX Firestore catalog loaded:", CATALOG.length);
  } catch (e) {
    catalogLoadError = e?.code === "permission-denied"
      ? "Firestore read permission denied. Check public read rules for content and episodes."
      : "Firestore catalog load failed: " + (e?.message || e);
    console.error(catalogLoadError, e);
    toast(catalogLoadError);
  }
}
'''
s = s[:start] + replacement + s[end:]
s = s.replace('  const m = CATALOG.find(x => x.id === id) || CATALOG[0];\n  currentStreamUrl = m.videoUrl || CATALOG[0].videoUrl;',
'''  const m = CATALOG.find(x => x.id === id);
  if (!m) { toast("Movie not found in Firestore catalog."); return; }
  currentStreamUrl = m.videoUrl || m.episodes?.[0]?.url || "";
  if (!currentStreamUrl) { toast("No direct video URL is saved for this title."); return; }''')
# If content catalog is empty, do not silently play demo sample data.
# Remove hard-coded sample notifications and demo Continue Watching cards.
notif_start = s.find('  <!-- NOTIFICATION DRAWER -->')
if notif_start >= 0:
    notif_end = s.find('  <main id="mainContent">', notif_start)
    if notif_end >= 0:
        s = s[:notif_start] + s[notif_end:]
cw_start = s.find('    <div class="section">\n      <div class="sec-title"><span class="sec-heading-3d">Continue Watching</span></div>')
if cw_start >= 0:
    cw_end = s.find('    <div class="section">\n      <div class="sec-title"><span class="sec-heading-3d">Trending Now</span></div>', cw_start)
    if cw_end >= 0:
        s = s[:cw_start] + s[cw_end:]
# Keep Top 10 and Trending tied to Firestore CATALOG only; no sample array remains.
# Deterministic splash -> onboarding -> profile -> home visibility.
boot_patch = """
/* PLAY MAX startup screen visibility fix */
body.booting #app > header,
body.booting #app > #mainContent,
body.booting #app > #detailsView,
body.booting #app > #playerView,
body.booting #app > .bottom-nav,
body.booting #app > #notifPanel { display: none !important; }
body.booting #splash { display: flex !important; opacity: 1 !important; z-index: 1200 !important; }
body.onboarding #splash, body.profile-gate #splash { display: none !important; }
body.onboarding #onboarding { display: flex !important; z-index: 1100 !important; }
body.onboarding #profileGate { display: none !important; }
body.profile-gate #onboarding { display: none !important; }
body.profile-gate #profileGate { display: flex !important; z-index: 1100 !important; }
"""
if "PLAY MAX startup screen visibility fix" not in s:
    s = s.replace("</style>", boot_patch + "\\n</style>", 1)
s = s.replace('<body>', '<body class="booting">', 1)
s = s.replace(
    "function toOnboarding() {",
    """function toOnboarding() {
  document.body.classList.remove('booting');
  document.body.classList.add('onboarding');"""
)
s = s.replace(
    "function openProfileGate() {",
    """function openProfileGate() {
  document.body.classList.remove('onboarding');
  document.body.classList.add('profile-gate');"""
)
s = s.replace(
    "function selectProfile(name, kids) {",
    """function selectProfile(name, kids) {
  document.body.classList.remove('profile-gate');"""
)
# Replace the three real startup transition functions; do not rely on CSS state only.
old_to = """function toOnboarding() {
  const sp = document.getElementById('splash');
  if (!sp || sp.style.display === 'none') return;
  sp.style.opacity = '0';
  setTimeout(() => {
    sp.style.display = 'none';
    document.getElementById('onboarding').style.display = 'flex';
  }, 420);
}"""
new_to = """function toOnboarding() {
  const sp = document.getElementById('splash');
  const ob = document.getElementById('onboarding');
  const pg = document.getElementById('profileGate');
  if (sp) { sp.style.display = 'none'; sp.style.opacity = '0'; }
  if (pg) pg.style.display = 'none';
  if (ob) { ob.style.display = 'flex'; ob.style.visibility = 'visible'; }
  document.body.classList.remove('booting', 'profile-gate');
  document.body.classList.add('onboarding');
}"""
old_gate = """function openProfileGate() {
  document.getElementById('onboarding').style.display = 'none';
  document.getElementById('profileGate').style.display = 'flex';
}"""
new_gate = """function openProfileGate() {
  const sp = document.getElementById('splash');
  const ob = document.getElementById('onboarding');
  const pg = document.getElementById('profileGate');
  if (sp) sp.style.display = 'none';
  if (ob) ob.style.display = 'none';
  if (pg) { pg.style.display = 'flex'; pg.style.visibility = 'visible'; }
  document.body.classList.remove('booting', 'onboarding');
  document.body.classList.add('profile-gate');
}"""
old_select = """function selectProfile(name, kids) {
  currentProfile = { name, kids };
  document.getElementById('profileGate').style.display = 'none';
  toast(`Welcome, ${name}!`);
  renderHome();
}"""
new_select = """function selectProfile(name, kids) {
  currentProfile = { name, kids };
  ['splash', 'onboarding', 'profileGate'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.style.display = 'none';
  });
  document.body.classList.remove('booting', 'onboarding', 'profile-gate');
  toast(`Welcome, ${name}!`);
  renderHome();
}"""
for old,new in [(old_to,new_to),(old_gate,new_gate),(old_select,new_select)]:
    if old in s:
        s=s.replace(old,new)
s=s.replace("setTimeout(toOnboarding, 1400);", "setTimeout(toOnboarding, 1400);")

# Force profile picker layout with inline styles so it remains usable even if
# a WebView stylesheet fails to apply.
profile_js = r"""
function openProfileGate() {
  const splash = document.getElementById('splash');
  const onboarding = document.getElementById('onboarding');
  const gate = document.getElementById('profileGate');
  if (splash) splash.style.display = 'none';
  if (onboarding) onboarding.style.display = 'none';
  if (!gate) return;
  gate.style.cssText = 'position:fixed;inset:0;z-index:2000;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:24px;background:#08090d;color:#fff;text-align:center;box-sizing:border-box;overflow:auto;';
  const grid = gate.querySelector('.profiles-grid');
  if (grid) grid.style.cssText = 'display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;width:100%;max-width:300px;margin:24px auto 0;box-sizing:border-box;';
  gate.querySelectorAll('.profile-card').forEach(card => {
    card.style.cssText = 'display:flex;flex-direction:column;align-items:center;justify-content:center;min-width:0;padding:16px 10px;background:#17171d;border:1px solid #444;border-radius:18px;color:#fff;text-align:center;box-sizing:border-box;';
    const avatar = card.querySelector('.profile-avatar');
    if (avatar) avatar.style.cssText = 'display:block;width:68px;height:68px;max-width:68px;max-height:68px;border-radius:20px;object-fit:cover;margin:0 auto 10px;border:2px solid rgba(255,255,255,.4);';
  });
  document.body.classList.remove('booting', 'onboarding');
  document.body.classList.add('profile-gate');
}
"""
import re
s, n = re.subn(r'function openProfileGate\(\)\s*\{.*?\n\}', lambda m: profile_js.strip(), s, count=1, flags=re.S)
if n == 0:
    s = s.replace('</script>', profile_js + '\n</script>', 1)
p.write_text(s, encoding="utf-8")
