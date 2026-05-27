const token = localStorage.getItem("token");

if (!token) {
  window.location.href = "/static/login.html";
}

const params = new URLSearchParams(window.location.search);
const trackId = params.get("id");

const trackTitle = document.getElementById("trackTitle");
const trackMainInfo = document.getElementById("trackMainInfo");
const structureSummary = document.getElementById("structureSummary");
const baseStructureBox = document.getElementById("baseStructureBox");
const arrangedStructureBox = document.getElementById("arrangedStructureBox");
const downloadBaseJsonBtn = document.getElementById("downloadBaseJsonBtn");
const downloadArrangedJsonBtn = document.getElementById(
  "downloadArrangedJsonBtn",
);
const toggleBaseJsonBtn = document.getElementById("toggleBaseJsonBtn");
const toggleArrangedJsonBtn = document.getElementById("toggleArrangedJsonBtn");
const baseJsonWrapper = document.getElementById("baseJsonWrapper");
const arrangedJsonWrapper = document.getElementById("arrangedJsonWrapper");

let currentBaseStructure = null;
let currentArrangedStructure = null;

function downloadJson(data, filename) {
  if (!data) return;

  const blob = new Blob([JSON.stringify(data, null, 2)], {
    type: "application/json;charset=utf-8",
  });

  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function renderTrackInfo(data) {
  trackTitle.innerText = data.title || `Трек ID ${data.id}`;

  const prompt =
    data.prompt ?? data.track?.prompt ?? data.base_structure?.prompt ?? "—";

  const genre = data.genre ?? data.track?.genre ?? "—";

  const mood = data.mood ?? data.track?.mood ?? "—";

  const tempo =
    data.tempo ??
    data.base_structure?.tempo ??
    data.arranged_structure?.tempo ??
    "—";

  const durationBars =
    data.duration_bars ??
    data.base_structure?.duration_bars ??
    data.arranged_structure?.duration_bars ??
    "—";

  const midiFilename = data.midi_filename ?? data.track?.midi_filename ?? "—";

  const audioFilename =
    data.audio_filename ?? data.track?.audio_filename ?? "—";

  trackMainInfo.innerHTML = `
    <div class="meta-card"><strong>ID</strong><span>${data.id ?? "—"}</span></div>
    <div class="meta-card"><strong>Жанр</strong><span>${genre}</span></div>
    <div class="meta-card"><strong>Настроение</strong><span>${mood}</span></div>
    <div class="meta-card"><strong>Темп</strong><span>${tempo} BPM</span></div>
    <div class="meta-card"><strong>Длина</strong><span>${durationBars} тактов</span></div>
    <div class="meta-card"><strong>MIDI</strong><span>${midiFilename}</span></div>
    <div class="meta-card"><strong>WAV</strong><span>${audioFilename}</span></div>
    <div class="meta-card meta-card-wide"><strong>Описание</strong><span>${prompt}</span></div>
  `;
}

function renderStructureSummary(data) {
  const arranged = data.arranged_structure || {};
  const base = data.base_structure || {};

  const sections = arranged.sections || base.sections || [];
  const tracks = arranged.tracks || base.tracks || [];

  const sectionsHtml = sections.length
    ? sections
        .map(
          (section) => `
            <div class="section-chip">
              <strong>${section.name}</strong>
              <span>${section.start_bar}–${section.start_bar + section.bars - 1} такт</span>
            </div>
          `,
        )
        .join("")
    : "<p>Секции не найдены.</p>";

  const tracksHtml = tracks.length
    ? tracks
        .map((track) => {
          const noteCount = Array.isArray(track.notes) ? track.notes.length : 0;
          return `
            <div class="track-layer-card">
              <strong>${track.name || "track"}</strong>
              <span>role: ${track.role || "—"}</span>
              <span>channel: ${track.channel ?? "—"}</span>
              <span>program: ${track.program ?? "—"}</span>
              <span>notes: ${noteCount}</span>
            </div>
          `;
        })
        .join("")
    : "<p>Дорожки не найдены.</p>";

  structureSummary.innerHTML = `
    <div class="summary-block">
      <h3>Секции</h3>
      <div class="section-chip-list">${sectionsHtml}</div>
    </div>

    <div class="summary-block">
      <h3 class="summary-title-with-tip">
        Дорожки
        <span class="tooltip">?
          <span class="tooltip-text">
            lead — основная мелодия<br>
            counter — дополнительная линия<br>
            harmony — гармоническая основа<br>
            bass — басовая линия<br>
            ostinato — повторяющийся ритмический слой<br>
            drums — ударные
          </span>
        </span>
      </h3>
      <div class="track-layer-list">${tracksHtml}</div>
    </div>
  `;
}

if (toggleBaseJsonBtn && baseJsonWrapper) {
  toggleBaseJsonBtn.addEventListener("click", () => {
    const isHidden = baseJsonWrapper.style.display === "none";
    baseJsonWrapper.style.display = isHidden ? "block" : "none";
    toggleBaseJsonBtn.innerText = isHidden
      ? "Скрыть base JSON"
      : "Показать base JSON";
  });
}

if (toggleArrangedJsonBtn && arrangedJsonWrapper) {
  toggleArrangedJsonBtn.addEventListener("click", () => {
    const isHidden = arrangedJsonWrapper.style.display === "none";
    arrangedJsonWrapper.style.display = isHidden ? "block" : "none";
    toggleArrangedJsonBtn.innerText = isHidden
      ? "Скрыть arranged JSON"
      : "Показать arranged JSON";
  });
}

async function loadTrackStructure() {
  if (!trackId) {
    trackTitle.innerText = "Не указан ID трека";
    return;
  }

  try {
    const response = await fetch(`/api/tracks/${trackId}/structure`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    const data = await response.json();

    if (!response.ok) {
      trackTitle.innerText = "Ошибка загрузки";
      trackMainInfo.innerHTML = `<p>${data.detail || "Не удалось загрузить структуру"}</p>`;
      return;
    }

    currentBaseStructure = data.base_structure || null;
    currentArrangedStructure = data.arranged_structure || null;

    renderTrackInfo(data);
    renderStructureSummary(data);

    baseStructureBox.textContent = JSON.stringify(
      currentBaseStructure,
      null,
      2,
    );
    arrangedStructureBox.textContent = JSON.stringify(
      currentArrangedStructure,
      null,
      2,
    );
  } catch (error) {
    trackTitle.innerText = "Ошибка сети";
    trackMainInfo.innerHTML = `<p>${error.message}</p>`;
  }
}

if (downloadBaseJsonBtn) {
  downloadBaseJsonBtn.addEventListener("click", () => {
    downloadJson(currentBaseStructure, `track_${trackId}_base_structure.json`);
  });
}

if (downloadArrangedJsonBtn) {
  downloadArrangedJsonBtn.addEventListener("click", () => {
    downloadJson(
      currentArrangedStructure,
      `track_${trackId}_arranged_structure.json`,
    );
  });
}

loadTrackStructure();
