#!/usr/bin/env python3
from pathlib import Path
import re, sys
p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")

def once(old, new, label):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 match, found {n}")
    s = s.replace(old, new, 1)

dollar = "$"
def expr(name):
    return dollar + "{" + name + "}"

s, n = re.subn(
    r'<video id="nfVideo" playsinline loop src="https://commondatastorage\.googleapis\.com/gtv-videos-bucket/sample/ForBiggerBlazes\.mp4"></video>',
    '<video id="nfVideo" playsinline></video>', s, count=1
)
if n != 1:
    raise SystemExit("Sample player video URL was not found")

anchor = "function posterCardHTML(m) {"
if anchor not in s:
    raise SystemExit("posterCardHTML anchor missing")
s = s.replace(anchor, """function jsId(value) {
  return JSON.stringify(String(value)).replace(/'/g, "\\\\u0027");
}

""" + anchor, 1)

pairs = [
    ('onclick="openDetails(' + expr("m.id") + ')"', "onclick='openDetails(" + expr("jsId(m.id)") + ")'"),
    ('onclick="openPlayer(' + expr("hero.id") + ')"', "onclick='openPlayer(" + expr("jsId(hero.id)") + ")'"),
    ('onclick="openDetails(' + expr("hero.id") + ')"', "onclick='openDetails(" + expr("jsId(hero.id)") + ")'"),
    ('onclick="openPlayer(' + expr("m.id") + ')"', "onclick='openPlayer(" + expr("jsId(m.id)") + ")'"),
    ('onclick="toggleMyList(' + expr("m.id") + ')"', "onclick='toggleMyList(" + expr("jsId(m.id)") + ")'"),
    ('onclick="addDownload(' + expr("m.id") + ')"', "onclick='addDownload(" + expr("jsId(m.id)") + ")'"),
]
for old, new in pairs:
    s = s.replace(old, new)

old_ep = '<div class="ep-card" onclick=\'openPlayer(' + expr("jsId(m.id)") + ')\'>'
new_ep = '<div class="ep-card" onclick=\'openPlayer(' + expr("jsId(m.id)") + ', ' + expr('JSON.stringify(String(e.url || ""))') + ')\'>'
if old_ep not in s:
    raise SystemExit("Episode card handler not found")
s = s.replace(old_ep, new_ep, 1)

once(
    "let myList = [1, 2];",
    """let myList = (() => {
  try {
    const saved = JSON.parse(localStorage.getItem("playmax_my_list") || "[]");
    return Array.isArray(saved) ? saved.map(String) : [];
  } catch (_) { return []; }
})();""",
    "remove demo My List IDs"
)
once(
    'let downloads = [{ id: 1, quality: "720p • 1.4 GB", progress: 68, paused: false }];',
    "let downloads = [];",
    "remove demo download queue"
)
once(
    """  myList = exists ? myList.filter(x => x !== id) : [...myList, id];
  toast(exists ? "Removed from My List" : "Added to My List!");""",
    """  myList = exists ? myList.filter(x => x !== String(id)) : [...myList, String(id)];
  try { localStorage.setItem("playmax_my_list", JSON.stringify(myList)); } catch (_) {}
  toast(exists ? "Removed from My List" : "Added to My List!");""",
    "persist My List"
)

start = s.find("function addDownload(id) {")
end = s.find("function renderMyList() {", start)
if start < 0 or end < 0:
    raise SystemExit("Download functions block not found")
download_block = r'''function directDownloadUrl(item) {
  if (typeof item === "string") return item;
  if (!item || typeof item !== "object") return "";
  return String(item.directDownloadUrl || item.downloadUrl || item.directUrl || item.url || item.link || "");
}

function addDownload(id, qualityIndex = 0) {
  const movie = CATALOG.find(x => String(x.id) === String(id));
  if (!movie) { toast("Movie not found in Firestore catalog."); return; }
  const qualities = Array.isArray(movie.downloadQualities) ? movie.downloadQualities : [];
  const url = directDownloadUrl(qualities[qualityIndex]);
  if (!/^https?:\/\//i.test(url)) {
    toast("No direct download URL is saved for this title.");
    return;
  }
  if (window.PlayMaxPlayer && typeof window.PlayMaxPlayer.openDownload === "function") {
    window.PlayMaxPlayer.openDownload(url);
  } else {
    window.open(url, "_blank", "noopener");
  }
}

function renderDownloads() {
  const rows = CATALOG.flatMap(movie =>
    (Array.isArray(movie.downloadQualities) ? movie.downloadQualities : [])
      .map((quality, index) => ({ movie, quality, index, url: directDownloadUrl(quality) }))
      .filter(item => /^https?:\/\//i.test(item.url))
  );
  const html = rows.map(item => {
    const label = typeof item.quality === "object"
      ? (item.quality.quality || item.quality.label || item.quality.name || "Download")
      : "Download";
    const id = encodeURIComponent(String(item.movie.id)).replace(/'/g, "%27");
    return '<div class="list-row"><img src="' + item.movie.poster + '" alt="' + item.movie.title + '">' +
      '<div style="flex:1;"><h4 style="font-size:14px;font-weight:700;">' + item.movie.title + '</h4>' +
      '<p style="font-size:11px;color:var(--muted);margin:3px 0;">' + label + '</p></div>' +
      '<button class="icon-btn" onclick=\'addDownload(decodeURIComponent("' + id + '"), ' + item.index + ')\'>⬇</button></div>';
  }).join("");
  document.getElementById("mainContent").innerHTML =
    '<div class="section"><div class="sec-title"><span class="sec-heading-3d">Direct Downloads</span></div>' +
    (html || '<p style="padding:20px;color:var(--muted);">No direct download links are available yet.</p>') +
    '</div>';
}

'''
s = s[:start] + download_block + s[end:]

once(
    """function openDetails(id) {
  const m = CATALOG.find(x => x.id === id);
  const inList = myList.includes(id);""",
    """function openDetails(id) {
  const m = CATALOG.find(x => String(x.id) === String(id));
  if (!m) { toast("Movie not found in Firestore catalog."); return; }
  const inList = myList.includes(String(id));""",
    "guard openDetails"
)
once(
    """function openPlayer(id) {
  const m = CATALOG.find(x => x.id === id);
  if (!m) { toast("Movie not found in Firestore catalog."); return; }
  currentStreamUrl = m.videoUrl || m.episodes?.[0]?.url || "";""",
    """function openPlayer(id, episodeUrl = "") {
  const m = CATALOG.find(x => String(x.id) === String(id));
  if (!m) { toast("Movie not found in Firestore catalog."); return; }
  currentStreamUrl = String(episodeUrl || m.videoUrl || m.episodes?.[0]?.url || "");""",
    "string-safe player lookup and episode URL"
)
s = s.replace("Firebase RTDB Ready", "Firebase Firestore Ready")
p.write_text(s, encoding="utf-8")
print("PLAY MAX runtime fixes applied")
