const token = localStorage.getItem("token");

if (!token) {
  window.location.href = "/static/login.html";
}

const form = document.getElementById("trackForm");
const resultDiv = document.getElementById("result");
const historyList = document.getElementById("history");
const loadHistoryBtn = document.getElementById("loadHistory");
const trackCount = document.getElementById("trackCount");
const playerTrackTitle = document.getElementById("playerTrackTitle");
const playerTrackMeta = document.getElementById("playerTrackMeta");
const playerModeBadge = document.getElementById("playerModeBadge");
const clearPlayerBtn = document.getElementById("clearPlayerBtn");
const logoutBtn = document.getElementById("logoutBtn");
const userInfo = document.getElementById("userInfo");
const historySearchInput = document.getElementById("historySearch");
const playerStatus = document.getElementById("playerStatus");
const audioPlayer = document.getElementById("audioPlayer");
const downloadCurrentBtn = document.getElementById("downloadCurrentBtn");
const submitBtn = document.getElementById("submitBtn");
const cancelEditBtn = document.getElementById("cancelEditBtn");
const editStatus = document.getElementById("editStatus");
const downloadCurrentAudioBtn = document.getElementById(
  "downloadCurrentAudioBtn",
);

let currentMidiUrl = null;
let currentAudioUrl = null;
let editingTrackId = null;
let allTracks = [];

if (logoutBtn) {
  logoutBtn.addEventListener("click", () => {
    localStorage.removeItem("token");
    window.location.href = "/static/login.html";
  });
}

async function loadCurrentUser() {
  try {
    const response = await fetch("/api/me", {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    const data = await response.json();

    if (!response.ok) {
      userInfo.innerText = "Не удалось загрузить данные пользователя.";
      return;
    }

    userInfo.innerHTML = `
      <div class="user-name">${data.username}</div>
      <div class="user-email">${data.email}</div>
      <div class="user-auth-note">Вы авторизованы и можете создавать, редактировать и сохранять треки.</div>
    `;
  } catch (error) {
    userInfo.innerText = `Ошибка: ${error.message}`;
  }
}

function setCurrentTrack(
  midiUrl,
  midiFilename,
  audioUrl,
  audioFilename,
  extra = {},
) {
  currentMidiUrl = midiUrl;
  currentAudioUrl = audioUrl;

  const title =
    extra.title || audioFilename || midiFilename || "Выбранный трек";
  const genre = extra.genre || "—";
  const mood = extra.mood || "—";
  const tempo = extra.tempo || "—";

  playerStatus.innerText = `Выбран трек для прослушивания`;
  playerTrackTitle.innerText = title;
  playerTrackMeta.innerText = `${genre} • ${mood} • ${tempo} BPM`;

  if (playerModeBadge) {
    playerModeBadge.innerText = "Готов";
    playerModeBadge.className = "status-badge";
  }

  if (audioPlayer) {
    audioPlayer.pause();
    audioPlayer.currentTime = 0;
    audioPlayer.removeAttribute("src");
    audioPlayer.load();
  }

  if (downloadCurrentBtn) {
    downloadCurrentBtn.href = midiUrl;
    downloadCurrentBtn.style.display = "inline-block";
    downloadCurrentBtn.innerText = "Скачать MIDI";
  }

  if (downloadCurrentAudioBtn && audioUrl) {
    downloadCurrentAudioBtn.href = audioUrl;
    downloadCurrentAudioBtn.style.display = "inline-block";
    downloadCurrentAudioBtn.innerText = "Скачать WAV";
  }

  if (clearPlayerBtn) {
    clearPlayerBtn.style.display = "inline-block";
  }

  if (audioPlayer && audioUrl) {
    audioPlayer.src = `${audioUrl}?t=${Date.now()}`;
    audioPlayer.style.display = "block";
    audioPlayer.load();
  }
}

function enterEditMode(track) {
  editingTrackId = track.id;

  document.getElementById("prompt").value = track.prompt || "";
  document.getElementById("genre").value = track.genre || "";
  document.getElementById("mood").value = track.mood || "";
  document.getElementById("tempo").value = track.tempo || 120;
  document.getElementById("duration_bars").value = track.duration_bars || 8;

  if (submitBtn) {
    submitBtn.innerText = "Сохранить изменения";
  }

  if (cancelEditBtn) {
    cancelEditBtn.style.display = "inline-block";
  }

  if (editStatus) {
    editStatus.style.display = "block";
    editStatus.innerText = `Редактирование трека ID ${track.id}`;
  }

  window.scrollTo({ top: 0, behavior: "smooth" });
}

function exitEditMode() {
  editingTrackId = null;

  if (submitBtn) {
    submitBtn.innerText = "Сгенерировать";
  }

  if (cancelEditBtn) {
    cancelEditBtn.style.display = "none";
  }

  if (editStatus) {
    editStatus.style.display = "none";
    editStatus.innerText = "";
  }

  form.reset();
  document.getElementById("genre").value = "electronic";
  document.getElementById("mood").value = "energetic";
  document.getElementById("tempo").value = 120;
  document.getElementById("duration_bars").value = 8;
}

if (cancelEditBtn) {
  cancelEditBtn.addEventListener("click", () => {
    exitEditMode();
  });
}

if (form) {
  form.addEventListener("submit", async (e) => {
    e.preventDefault();

    const payload = {
      prompt: document.getElementById("prompt").value,
      genre: document.getElementById("genre").value,
      mood: document.getElementById("mood").value,
      tempo: Number(document.getElementById("tempo").value),
      duration_bars: Number(document.getElementById("duration_bars").value),
    };

    resultDiv.innerHTML = editingTrackId
      ? "Обновление трека..."
      : "Генерация...";

    try {
      const url = editingTrackId
        ? `/api/tracks/${editingTrackId}`
        : "/api/generate";
      const method = editingTrackId ? "PUT" : "POST";

      const response = await fetch(url, {
        method,
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      });

      const data = await response.json();

      if (!response.ok) {
        if (Array.isArray(data.detail)) {
          resultDiv.innerHTML = data.detail.map((err) => err.msg).join(" | ");
        } else {
          resultDiv.innerHTML = data.detail;
        }
        return;
      }

      resultDiv.innerHTML = `
        <p><strong>ID:</strong> ${data.id}</p>
        <p><strong>MIDI:</strong> ${data.midi_filename}</p>
        <p><strong>WAV:</strong> ${data.audio_filename}</p>
        <a href="${data.download_url}" download>Скачать MIDI</a><br>
        <a href="${data.audio_url}" download>Скачать WAV</a>
      `;

      setCurrentTrack(
        data.download_url,
        data.midi_filename,
        data.audio_url,
        data.audio_filename,
        {
          title:
            document.getElementById("prompt").value.slice(0, 40) ||
            "Новый трек",
          genre: document.getElementById("genre").value,
          mood: document.getElementById("mood").value,
          tempo: document.getElementById("tempo").value,
        },
      );

      exitEditMode();
      loadHistory();
    } catch (error) {
      resultDiv.innerHTML = `Ошибка сети: ${error.message}`;
    }
  });
}

if (loadHistoryBtn) {
  loadHistoryBtn.addEventListener("click", loadHistory);
}

function formatDate(dateString) {
  if (!dateString) return "—";

  const date = new Date(dateString);
  if (isNaN(date.getTime())) return dateString;

  return date.toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function getGenreBadgeClass(genre) {
  const g = (genre || "").toLowerCase();

  if (g.includes("rock") || g.includes("рок") || g.includes("punk")) {
    return "genre-badge genre-rock";
  }

  if (g.includes("ambient") || g.includes("эмбиент") || g.includes("lullaby")) {
    return "genre-badge genre-ambient";
  }

  if (
    g.includes("electronic") ||
    g.includes("electro") ||
    g.includes("edm") ||
    g.includes("электро")
  ) {
    return "genre-badge genre-electronic";
  }

  if (g.includes("dark") || g.includes("dramatic") || g.includes("cinematic")) {
    return "genre-badge genre-dark";
  }

  return "genre-badge genre-default";
}

function renderHistory(tracks) {
  historyList.innerHTML = "";

  if (!tracks.length) {
    historyList.innerHTML = "<li>Ничего не найдено.</li>";
    return;
  }

  tracks.forEach((track) => {
    const li = document.createElement("li");
    li.className = "history-card";

    const genreBadgeClass = getGenreBadgeClass(track.genre);
    const trackTitle = track.title || `Трек ID ${track.id}`;
    const createdAt = formatDate(track.created_at);

    li.innerHTML = `
      <div class="history-card-header">
        <div>
          <div class="history-title">${trackTitle}</div>
          <div class="history-meta">
            <span class="${genreBadgeClass}">${track.genre || "без жанра"}</span>
            <span class="history-meta-text">${track.mood || "—"}</span>
            <span class="history-meta-text">${track.tempo || "—"} BPM</span>
            <span class="history-meta-text">${track.duration_bars || "—"} тактов</span>
          </div>
        </div>
        <div class="history-date">${createdAt}</div>
      </div>

      <div class="history-prompt">${track.prompt || "Без описания"}</div>

      ${
        track.midi_filename
          ? `
            <div class="history-actions">
              <button
                type="button"
                class="history-play-btn"
                data-midi="/midis/${track.midi_filename}"
                data-midifile="${track.midi_filename}"
                data-audio="${track.audio_filename ? `/audio/${track.audio_filename}` : ""}"
                data-audiofile="${track.audio_filename || ""}"
                data-title="${(track.title || `Трек ID ${track.id}`).replace(/"/g, "&quot;")}"
                data-genre="${track.genre || ""}"
                data-mood="${track.mood || ""}"
                data-tempo="${track.tempo || ""}"
              >
                Выбрать для прослушивания
              </button>

              <button
                type="button"
                class="history-edit-btn"
                data-id="${track.id}"
                data-prompt="${(track.prompt || "").replace(/"/g, "&quot;")}"
                data-genre="${track.genre || ""}"
                data-mood="${track.mood || ""}"
                data-tempo="${track.tempo || 120}"
                data-duration="${track.duration_bars || 8}"
              >
                Редактировать
              </button>

              <button
                type="button"
                class="history-duplicate-btn"
                data-id="${track.id}"
                data-prompt="${(track.prompt || "").replace(/"/g, "&quot;")}"
                data-genre="${track.genre || ""}"
                data-mood="${track.mood || ""}"
                data-tempo="${track.tempo || 120}"
                data-duration="${track.duration_bars || 8}"
              >
                Дублировать параметры
              </button>

              <button
                type="button"
                class="history-structure-btn"
                data-id="${track.id}"
              >
                Посмотреть структуру
              </button>

              <button
                type="button"
                class="history-delete-btn"
                data-id="${track.id}"
              >
                Удалить
              </button>
            </div>

            <div class="history-downloads">
              <a href="/midis/${track.midi_filename}" download>Скачать MIDI</a>
              ${track.audio_filename ? `<a href="/audio/${track.audio_filename}" download>Скачать WAV</a>` : ""}
            </div>
          `
          : "Файл не создан"
      }
    `;

    historyList.appendChild(li);
  });

  bindHistoryButtons();
}

function bindHistoryButtons() {
  document.querySelectorAll(".history-play-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      setCurrentTrack(
        btn.dataset.midi,
        btn.dataset.midifile,
        btn.dataset.audio,
        btn.dataset.audiofile,
        {
          title: btn.dataset.title,
          genre: btn.dataset.genre,
          mood: btn.dataset.mood,
          tempo: btn.dataset.tempo,
        },
      );
    });
  });

  document.querySelectorAll(".history-edit-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      enterEditMode({
        id: Number(btn.dataset.id),
        prompt: btn.dataset.prompt,
        genre: btn.dataset.genre,
        mood: btn.dataset.mood,
        tempo: Number(btn.dataset.tempo),
        duration_bars: Number(btn.dataset.duration),
      });
    });
  });

  document.querySelectorAll(".history-duplicate-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      exitEditMode();

      document.getElementById("prompt").value = btn.dataset.prompt || "";
      document.getElementById("genre").value = btn.dataset.genre || "";
      document.getElementById("mood").value = btn.dataset.mood || "";
      document.getElementById("tempo").value = btn.dataset.tempo || 120;
      document.getElementById("duration_bars").value =
        btn.dataset.duration || 8;

      if (editStatus) {
        editStatus.style.display = "block";
        editStatus.innerText = `Параметры трека ID ${btn.dataset.id} загружены для новой генерации`;
      }

      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  });

  document.querySelectorAll(".history-structure-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      window.location.href = `/static/track.html?id=${btn.dataset.id}`;
    });
  });

  document.querySelectorAll(".history-delete-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const trackId = btn.dataset.id;
      const confirmed = confirm(`Удалить трек ID ${trackId}?`);
      if (!confirmed) return;

      try {
        const response = await fetch(`/api/tracks/${trackId}`, {
          method: "DELETE",
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });

        const data = await response.json();

        if (!response.ok) {
          alert(data.detail || "Ошибка удаления");
          return;
        }

        if (editingTrackId && Number(trackId) === editingTrackId) {
          exitEditMode();
        }

        loadHistory();
      } catch (error) {
        alert(`Ошибка сети: ${error.message}`);
      }
    });
  });
}

async function loadHistory() {
  try {
    const response = await fetch("/api/tracks", {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    const data = await response.json();

    if (!response.ok) {
      historyList.innerHTML = `<li>Ошибка: ${data.detail}</li>`;
      return;
    }

    allTracks = Array.isArray(data) ? data : [];
    applyHistoryFilter();
  } catch (error) {
    historyList.innerHTML = `<li>Ошибка сети: ${error.message}</li>`;
  }
  if (trackCount) {
    trackCount.innerText = allTracks.length;
  }
}

function applyHistoryFilter() {
  const query = (historySearchInput?.value || "").trim().toLowerCase();

  if (!query) {
    renderHistory(allTracks);
    return;
  }

  const filtered = allTracks.filter((track) => {
    const haystack = [
      track.title,
      track.genre,
      track.mood,
      track.prompt,
      String(track.tempo || ""),
      String(track.duration_bars || ""),
    ]
      .join(" ")
      .toLowerCase();

    return haystack.includes(query);
  });

  renderHistory(filtered);
}

if (historySearchInput) {
  historySearchInput.addEventListener("input", applyHistoryFilter);
}

function clearCurrentTrack() {
  currentMidiUrl = null;
  currentAudioUrl = null;

  if (audioPlayer) {
    audioPlayer.pause();
    audioPlayer.currentTime = 0;
    audioPlayer.removeAttribute("src");
    audioPlayer.style.display = "none";
    audioPlayer.load();
  }

  if (playerTrackTitle) {
    playerTrackTitle.innerText = "Трек не выбран";
  }

  if (playerTrackMeta) {
    playerTrackMeta.innerText =
      "Выберите трек из истории или сгенерируйте новый";
  }

  if (playerStatus) {
    playerStatus.innerText = "Аудио ещё не выбрано.";
  }

  if (playerModeBadge) {
    playerModeBadge.innerText = "Нет выбора";
    playerModeBadge.className = "status-badge muted";
  }

  if (downloadCurrentBtn) {
    downloadCurrentBtn.style.display = "none";
    downloadCurrentBtn.removeAttribute("href");
  }

  if (downloadCurrentAudioBtn) {
    downloadCurrentAudioBtn.style.display = "none";
    downloadCurrentAudioBtn.removeAttribute("href");
  }

  if (clearPlayerBtn) {
    clearPlayerBtn.style.display = "none";
  }
}

if (clearPlayerBtn) {
  clearPlayerBtn.addEventListener("click", () => {
    clearCurrentTrack();
  });
}

clearCurrentTrack();
loadCurrentUser();
loadHistory();
