(() => {
  "use strict";

  const views = [...document.querySelectorAll(".view")];
  const navLinks = [...document.querySelectorAll(".nav-link, .brand")];
  const recentSongIds = [];
  let playlistState = {
    songs: [],
    current_song_id: null,
    statistics: { count: 0, duration_seconds: 0 },
  };
  let searchMatches = [];

  const byId = (id) => document.getElementById(id);
  const songById = (id) => playlistState.songs.find((song) => song.id === Number(id));

  function formatDuration(seconds) {
    const total = Math.max(0, Number(seconds) || 0);
    const hours = Math.floor(total / 3600);
    const minutes = Math.floor((total % 3600) / 60);
    const remainder = total % 60;
    if (hours > 0) {
      return `${hours}:${String(minutes).padStart(2, "0")}:${String(remainder).padStart(2, "0")}`;
    }
    return `${String(minutes).padStart(2, "0")}:${String(remainder).padStart(2, "0")}`;
  }

  function showToast(message, isError = false) {
    const toast = document.createElement("div");
    toast.className = `toast${isError ? " error" : ""}`;
    toast.textContent = message;
    byId("toast-region").append(toast);
    window.setTimeout(() => toast.remove(), 3600);
  }

  function setView(name) {
    const target = byId(`view-${name}`);
    if (!target) return;
    views.forEach((view) => view.classList.toggle("active", view === target));
    navLinks.forEach((link) => link.classList.toggle("active", link.dataset.view === name));
    document.title = `${target.dataset.title} | Music Manager`;
    if (window.location.hash !== `#${name}`) {
      window.history.replaceState(null, "", `#${name}`);
    }
    if (name === "dsa") {
      byId("stack-panel").classList.add("hidden");
    }
  }

  async function getState() {
    const response = await fetch("/api/state");
    const data = await response.json();
    if (!response.ok || !data.ok) {
      throw new Error(data.message || "Unable to load your playlist.");
    }
    applyState(data);
  }

  async function sendAction(action, values = {}) {
    const response = await fetch("/api/action", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action, ...values }),
    });
    const data = await response.json();
    if (Array.isArray(data.songs)) {
      applyState(data);
    }
    if (!response.ok || !data.ok) {
      throw new Error(data.message || "The playlist action could not be completed.");
    }
    return data;
  }

  function applyState(data) {
    playlistState = data;
    searchMatches = searchMatches
      .map((match) => playlistState.songs.find((song) => song.id === match.id))
      .filter(Boolean);
    recentSongIds.splice(
      0,
      recentSongIds.length,
      ...recentSongIds.filter((id) => playlistState.songs.some((song) => song.id === id)),
    );
    renderAll();
  }

  function rememberSong(id) {
    if (!id || !songById(id)) return;
    const numericId = Number(id);
    const existingIndex = recentSongIds.indexOf(numericId);
    if (existingIndex !== -1) recentSongIds.splice(existingIndex, 1);
    recentSongIds.unshift(numericId);
    recentSongIds.splice(8);
    renderRecent();
    renderHomeRecent();
  }

  function createEmptyState(title, message, actionLabel, destination) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    const heading = document.createElement("strong");
    heading.textContent = title;
    const description = document.createElement("span");
    description.textContent = message;
    empty.append(heading, description);
    if (actionLabel && destination) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "button button-primary";
      button.dataset.go = destination;
      button.style.marginTop = "15px";
      button.textContent = actionLabel;
      empty.append(button);
    }
    return empty;
  }

  function createTrackRow(song, index) {
    const row = document.createElement("article");
    row.className = `track-row${song.id === playlistState.current_song_id ? " is-playing" : ""}`;
    row.dataset.songId = String(song.id);

    const position = document.createElement("span");
    position.className = "track-index";
    position.textContent = String(index + 1).padStart(2, "0");

    const main = document.createElement("div");
    main.className = "track-main";
    const cover = document.createElement("div");
    cover.className = `album-cover palette-${song.id % 5}`;
    cover.setAttribute("aria-hidden", "true");
    cover.textContent = "♫";
    const copy = document.createElement("div");
    copy.style.minWidth = "0";
    const title = document.createElement("strong");
    title.className = "track-title";
    title.textContent = song.name;
    const artist = document.createElement("span");
    artist.className = "track-artist";
    artist.textContent = song.artist;
    copy.append(title, artist);
    main.append(cover, copy);

    const album = document.createElement("span");
    album.className = "track-album";
    album.textContent = song.album;

    const id = document.createElement("span");
    id.className = "track-id";
    id.textContent = `#${song.id}`;

    const duration = document.createElement("span");
    duration.className = "track-duration";
    duration.textContent = formatDuration(song.duration_seconds);

    const actions = document.createElement("div");
    actions.className = "track-actions";
    actions.append(
      createTrackAction("play", song.id, "▶", `Play ${song.name}`),
      createTrackAction("edit", song.id, "✎", `Edit ${song.name}`),
      createTrackAction("delete", song.id, "×", `Delete ${song.name}`, "delete"),
    );

    row.append(position, main, album, id, duration, actions);
    return row;
  }

  function createTrackAction(action, id, label, title, extraClass = "") {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `track-action${extraClass ? ` ${extraClass}` : ""}`;
    button.dataset.trackAction = action;
    button.dataset.songId = String(id);
    button.title = title;
    button.setAttribute("aria-label", title);
    button.textContent = label;
    return button;
  }

  function renderTrackList(containerId, songs, emptyTitle, emptyMessage, actionLabel, destination) {
    const container = byId(containerId);
    container.replaceChildren();
    if (songs.length === 0) {
      container.append(createEmptyState(emptyTitle, emptyMessage, actionLabel, destination));
      return;
    }
    songs.forEach((song, index) => container.append(createTrackRow(song, index)));
  }

  function renderAll() {
    renderHome();
    renderPlaylist();
    renderStatistics();
    renderDsa();
    renderRecent();
    if (searchMatches.length > 0) {
      renderTrackList("search-results", searchMatches, "No matches yet", "Try another title or artist.");
    }
  }

  function renderHome() {
    const songs = playlistState.songs;
    const statistics = playlistState.statistics;
    byId("home-song-count").textContent = String(statistics.count);
    byId("home-duration").textContent = formatDuration(statistics.duration_seconds);

    const current = songById(playlistState.current_song_id);
    byId("home-current-song").textContent = current ? current.name : "Nothing playing";
    byId("home-current-artist").textContent = current ? current.artist : "Choose a song to begin";
    byId("player-song-name").textContent = current ? current.name : "Nothing playing";
    byId("player-artist-name").textContent = current ? current.artist : "Choose a track from your playlist";
    byId("player-status-text").textContent = current ? "Now playing from your C list" : "C playlist ready";

    renderTrackList(
      "home-track-list",
      songs.slice(-4).reverse(),
      "Your playlist is ready for its first track",
      "Add a song and it will appear here.",
      "Add your first song",
      "add",
    );
    renderHomeRecent();
  }

  function renderHomeRecent() {
    const list = byId("home-recent-list");
    list.replaceChildren();
    const recentSongs = recentSongIds.map(songById).filter(Boolean).slice(0, 3);
    if (recentSongs.length === 0) {
      const item = document.createElement("span");
      item.className = "recent-mini-item";
      item.textContent = "Your recently played songs will show here.";
      list.append(item);
      return;
    }
    recentSongs.forEach((song) => {
      const item = document.createElement("span");
      item.className = "recent-mini-item";
      item.textContent = `${song.name} · ${song.artist}`;
      list.append(item);
    });
  }

  function renderPlaylist() {
    const songs = playlistState.songs;
    byId("playlist-subtitle").textContent =
      `${playlistState.statistics.count} songs · ${formatDuration(playlistState.statistics.duration_seconds)} total playtime`;
    byId("playlist-track-count").textContent = `${songs.length} TRACK${songs.length === 1 ? "" : "S"}`;
    renderTrackList(
      "playlist-track-list",
      songs,
      "Your playlist is empty",
      "Add a song to start building your linked list.",
      "Add a song",
      "add",
    );
    byId("clear-playlist-button").disabled = songs.length === 0;
  }

  function renderStatistics() {
    const songs = playlistState.songs;
    byId("stats-song-count").textContent = String(playlistState.statistics.count);
    byId("stats-duration").textContent = formatDuration(playlistState.statistics.duration_seconds);
    const current = songById(playlistState.current_song_id);
    byId("stats-current-song").textContent = current ? current.name : "None";
    byId("stats-current-artist").textContent = current ? `${current.artist} · ID ${current.id}` : "No current song selected";

    const artistCounts = new Map();
    songs.forEach((song) => artistCounts.set(song.artist, (artistCounts.get(song.artist) || 0) + 1));
    const topArtist = [...artistCounts.entries()].sort((first, second) => second[1] - first[1])[0];
    byId("top-artist-name").textContent = topArtist
      ? `${topArtist[0]} appears most often in your collection.`
      : "Add a few songs to see your collection breakdown.";
    byId("top-artist-count").textContent = topArtist ? String(topArtist[1]) : "—";
  }

  function renderDsa() {
    const canvas = byId("linked-list-canvas");
    const songs = playlistState.songs;
    canvas.replaceChildren();
    byId("node-total").textContent = `${songs.length} NODE${songs.length === 1 ? "" : "S"}`;
    if (songs.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-structure";
      empty.textContent = "head → NULL · Add a song to create the first node.";
      canvas.append(empty);
      return;
    }

    songs.forEach((song, index) => {
      const node = document.createElement("article");
      node.className = "node-card";
      const name = document.createElement("strong");
      name.textContent = song.name;
      const artist = document.createElement("span");
      artist.textContent = song.artist;
      const id = document.createElement("small");
      id.textContent = `ID ${song.id} · ${formatDuration(song.duration_seconds)}`;
      node.append(name, artist, id);
      canvas.append(node);

      const link = document.createElement("span");
      link.className = "node-link";
      link.setAttribute("aria-label", "next pointer");
      link.textContent = index === songs.length - 1 ? "→" : "⟶";
      canvas.append(link);
    });
    const nullNode = document.createElement("span");
    nullNode.className = "node-null";
    nullNode.textContent = "NULL";
    canvas.append(nullNode);
  }

  function renderRecent() {
    const recentSongs = recentSongIds.map(songById).filter(Boolean);
    byId("recent-count").textContent = `${recentSongs.length} TRACK${recentSongs.length === 1 ? "" : "S"}`;
    renderTrackList("recent-track-list", recentSongs, "", "", null, null);
    byId("recent-empty").classList.toggle("hidden", recentSongs.length > 0);
    if (recentSongs.length === 0) {
      byId("recent-track-list").classList.add("hidden");
    } else {
      byId("recent-track-list").classList.remove("hidden");
    }
  }

  function renderReverse(songs) {
    const stackList = byId("reverse-list");
    stackList.replaceChildren();
    songs.forEach((song, index) => {
      const item = document.createElement("article");
      item.className = "stack-item";
      const order = document.createElement("span");
      order.textContent = `POP #${index + 1}`;
      const title = document.createElement("strong");
      title.textContent = song.name;
      const artist = document.createElement("small");
      artist.textContent = `${song.artist} · ID ${song.id}`;
      item.append(order, title, artist);
      stackList.append(item);
    });
    byId("stack-panel").classList.remove("hidden");
    byId("stack-panel").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function openEditDialog(song) {
    byId("edit-id").value = String(song.id);
    byId("edit-name").value = song.name;
    byId("edit-artist").value = song.artist;
    byId("edit-album").value = song.album;
    byId("edit-duration").value = String(song.duration_seconds);
    byId("edit-dialog").showModal();
  }

  async function runSearch(query) {
    const term = query.trim();
    if (!term) {
      showToast("Enter a song or artist to search.", true);
      return;
    }
    const result = await sendAction("search", { query: term });
    searchMatches = result.matches || [];
    renderTrackList(
      "search-results",
      searchMatches,
      "No songs found",
      `Nothing matched “${term}”. Try another search.`,
    );
    byId("search-meta").textContent =
      `${searchMatches.length} result${searchMatches.length === 1 ? "" : "s"} for “${term}”`;
  }

  navLinks.forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      setView(link.dataset.view || "home");
    });
  });

  document.addEventListener("click", async (event) => {
    const navigationButton = event.target.closest("[data-go]");
    if (navigationButton) {
      setView(navigationButton.dataset.go);
      return;
    }

    const actionButton = event.target.closest("[data-track-action]");
    if (!actionButton) return;

    const song = songById(actionButton.dataset.songId);
    if (!song) {
      showToast("That song is no longer in the playlist.", true);
      return;
    }

    try {
      if (actionButton.dataset.trackAction === "play") {
        await sendAction("play", { id: song.id });
        rememberSong(song.id);
      } else if (actionButton.dataset.trackAction === "edit") {
        openEditDialog(song);
      } else if (actionButton.dataset.trackAction === "delete") {
        if (!window.confirm(`Remove “${song.name}” from your playlist?`)) return;
        const result = await sendAction("delete", { id: song.id });
        showToast(result.message);
      }
    } catch (error) {
      showToast(error.message, true);
    }
  });

  byId("add-song-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    try {
      const result = await sendAction("add", {
        name: values.get("name"),
        artist: values.get("artist"),
        album: values.get("album"),
        duration_seconds: Number(values.get("duration_seconds")),
      });
      form.reset();
      showToast(result.message);
      setView("playlist");
    } catch (error) {
      showToast(error.message, true);
    }
  });

  byId("edit-song-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    try {
      const result = await sendAction("update", {
        id: Number(values.get("id")),
        name: values.get("name"),
        artist: values.get("artist"),
        album: values.get("album"),
        duration_seconds: Number(values.get("duration_seconds")),
      });
      byId("edit-dialog").close();
      showToast(result.message);
    } catch (error) {
      showToast(error.message, true);
    }
  });

  byId("close-edit").addEventListener("click", () => byId("edit-dialog").close());
  byId("edit-dialog").addEventListener("click", (event) => {
    if (event.target === byId("edit-dialog")) byId("edit-dialog").close();
  });

  byId("search-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await runSearch(byId("search-input").value);
    } catch (error) {
      showToast(error.message, true);
    }
  });

  byId("global-search-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const query = byId("global-search-input").value;
    byId("search-input").value = query;
    setView("search");
    try {
      await runSearch(query);
    } catch (error) {
      showToast(error.message, true);
    }
  });

  byId("next-button").addEventListener("click", async () => {
    try {
      const result = await sendAction("next");
      rememberSong(result.current_song_id);
    } catch (error) {
      showToast(error.message, true);
    }
  });

  byId("play-all-button").addEventListener("click", () => byId("next-button").click());
  byId("clear-playlist-button").addEventListener("click", async () => {
    if (playlistState.songs.length === 0) return;
    if (!window.confirm("Clear every song from your playlist? This cannot be undone.")) return;
    try {
      const result = await sendAction("clear");
      recentSongIds.length = 0;
      renderAll();
      showToast(result.message);
    } catch (error) {
      showToast(error.message, true);
    }
  });

  byId("reverse-button").addEventListener("click", async () => {
    try {
      const result = await sendAction("reverse");
      renderReverse(result.reverse_songs || []);
    } catch (error) {
      showToast(error.message, true);
    }
  });

  const initialView = window.location.hash.slice(1);
  setView(views.some((view) => view.id === `view-${initialView}`) ? initialView : "home");
  getState().catch((error) => {
    showToast(error.message, true);
    byId("player-status-text").textContent = "C playlist unavailable";
  });
})();
