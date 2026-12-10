// Download page: works out which computer the visitor uses, and links the
// right file from the newest GitHub release. Without JavaScript the links
// still go to the releases page.

const REPO = "antwnakys/pocket-agent";
const RELEASES = `https://github.com/${REPO}/releases/latest`;

// The files that .github/workflows/app.yml attaches to every release.
const ASSETS = {
  windows: {file: "pocket-agent-windows.zip", label: "Download for Windows", name: "Windows"},
  macos: {file: "pocket-agent-macos.dmg", label: "Download for Mac", name: "macOS"},
  linux: {file: "pocket-agent-linux.tar.gz", label: "Download for Linux", name: "Linux"},
};

function detectSystem() {
  const hint = (navigator.userAgentData && navigator.userAgentData.platform) || "";
  const agent = navigator.userAgent;
  if (/android|iphone|ipad|ipod/i.test(agent) || /android|ios/i.test(hint)) return "mobile";
  // iPads say "Macintosh" but have a touch screen.
  if (/mac/i.test(hint || agent) && navigator.maxTouchPoints > 1) return "mobile";
  if (/win/i.test(hint || agent)) return "windows";
  if (/mac/i.test(hint || agent)) return "macos";
  if (/linux|x11|cros/i.test(hint || agent)) return "linux";
  return "unknown";
}

function megabytes(bytes) {
  return `${Math.round(bytes / 1e6)} MB`;
}

function showSteps(system) {
  document.querySelectorAll(".os-tabs button").forEach((tab) => {
    tab.setAttribute("aria-selected", String(tab.dataset.os === system));
  });
  document.querySelectorAll(".first-run").forEach((list) => {
    list.hidden = list.dataset.steps !== system;
  });
}

async function newestRelease() {
  try {
    const response = await fetch(`https://api.github.com/repos/${REPO}/releases/latest`, {
      headers: {Accept: "application/vnd.github+json"},
    });
    if (!response.ok) return null; // 404 = nothing released yet
    return await response.json();
  } catch {
    return null; // offline, or GitHub's rate limit
  }
}

async function main() {
  const system = detectSystem();
  const primary = document.getElementById("primary");
  const primaryLabel = document.getElementById("primary-label");
  const primaryMeta = document.getElementById("primary-meta");

  showSteps(ASSETS[system] ? system : "windows");
  document.querySelectorAll(".os-tabs button").forEach((tab) => {
    tab.addEventListener("click", () => showSteps(tab.dataset.os));
  });

  if (system === "mobile") {
    document.getElementById("mobile").hidden = false;
    primary.hidden = true;
    primaryMeta.hidden = true;
  } else if (ASSETS[system]) {
    document.getElementById("title").textContent = `pocket-agent for ${ASSETS[system].name}.`;
    primaryLabel.textContent = ASSETS[system].label;
    primaryMeta.textContent = system === "macos"
      ? "For Macs with Apple Silicon (M1 and newer). Intel Mac? Use Python, below."
      : "Not your system? All versions are listed below.";
  }

  const release = await newestRelease();
  if (!release) {
    // Can't tell what's published. If GitHub says there is no release at all,
    // say so; otherwise keep the links to the releases page.
    const check = await fetch(`https://api.github.com/repos/${REPO}/releases?per_page=1`)
      .then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (Array.isArray(check) && check.length === 0) {
      document.getElementById("no-release").hidden = false;
      primary.classList.add("ghost");
      primaryLabel.textContent = "Not released yet";
      primary.href = `https://github.com/${REPO}`;
      document.querySelectorAll("[data-asset]").forEach((link) => {
        link.textContent = "Coming soon";
        link.removeAttribute("href");
      });
    }
    return;
  }

  const files = {};
  for (const asset of release.assets || []) files[asset.name] = asset;

  document.querySelectorAll("[data-asset]").forEach((link) => {
    const asset = files[ASSETS[link.dataset.asset].file];
    if (asset) {
      link.href = asset.browser_download_url;
      link.textContent = `${link.textContent} · ${megabytes(asset.size)}`;
    }
  });

  if (ASSETS[system]) {
    const asset = files[ASSETS[system].file];
    if (asset) {
      primary.href = asset.browser_download_url;
      primaryMeta.textContent = `Version ${release.tag_name.replace(/^v/, "")} · ${megabytes(asset.size)} · `
        + primaryMeta.textContent;
    }
  }

  const date = new Date(release.published_at).toLocaleDateString(undefined,
    {year: "numeric", month: "long", day: "numeric"});
  document.getElementById("version-line").textContent =
    `Newest version: ${release.tag_name}, published ${date}. `;
  const notes = document.createElement("a");
  notes.href = release.html_url || RELEASES;
  notes.textContent = "What's new";
  document.getElementById("version-line").appendChild(notes);
}

main();
