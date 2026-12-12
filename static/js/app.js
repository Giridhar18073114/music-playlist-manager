(() => {
  "use strict";

  const views = [...document.querySelectorAll(".view")];
  const navLinks = [...document.querySelectorAll(".nav-link, .brand")];
  const recentSongIds = [];
  const audioPlayer = document.getElementById("audio-player");
  let playbackErrorNotified = false;
  let playbackAttemptId = 0;
  let playbackPending = false;
  let playbackLoadTimeoutId = null;
  let switchingAudioSource = false;
  let playlistTransitionQueue = Promise.resolve();
  let playlistState = {
    songs: [],
    current_song_id: null,
    statistics: { count: 0, duration_seconds: 0 },
  };
  let librarySongs = [];
  let searchMatches = [];
  let stateLoaded = false;

  const byId = (id) => document.getElementById(id);
  const songById = (id) => playlistState.songs.find((song) => song.id === Number(id));

  async function fetchJSON(url, options = {}) {
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(url, { ...options, signal: controller.signal });
      let data;
      try {
        data = await response.json();
      } catch {
        throw new Error(`The server returned an invalid response (HTTP ${response.status}).`);
      }
      return { response, data };
    } catch (error) {
      if (error.name === "AbortError") {
        throw new Error("The server did not respond in time. Please try again.");
      }
      if (error instanceof TypeError) {
        throw new Error("Unable to reach the server. Check your connection and try again.");
      }
      throw error;
    } finally {
      window.clearTimeout(timeoutId);
    }
  }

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
    const { response, data } = await fetchJSON("/api/state");
    if (!response.ok || !data.ok) {
      throw new Error(data.message || "Unable to load your playlist.");
    }
    applyState(data);
    stateLoaded = true;
  }

  async function getLibrary() {
    const { response, data } = await fetchJSON("/api/library");
    if (!response.ok || !data.ok || !Array.isArray(data.songs)) {
      throw new Error(data.message || "Unable to load the music library.");
    }
    librarySongs = data.songs;
    populateLibraryFilters();
    renderLibrary();
    if (stateLoaded) {
      applyState(playlistState);
      setPlayerTrack(songById(playlistState.current_song_id), false);
    }
  }

  async function sendAction(action, values = {}) {
    const { response, data } = await fetchJSON("/api/action", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action, ...values }),
    });
    if (Array.isArray(data.songs)) {
      applyState(data);
    }
    if (!response.ok || !data.ok) {
      throw new Error(data.message || "The playlist action could not be completed.");
    }
    return data;
  }

  function applyState(data) {
    const previousCurrentId = playlistState.current_song_id;
    playlistState = {
      ...data,
      songs: data.songs.map(enrichPlaylistSong),
    };
    searchMatches = searchMatches
      .map((match) => playlistState.songs.find((song) => song.id === match.id) || enrichPlaylistSong(match))
      .filter(Boolean);
    recentSongIds.splice(
      0,
      recentSongIds.length,
      ...recentSongIds.filter((id) => playlistState.songs.some((song) => song.id === id)),
    );
    if (playlistState.current_song_id !== previousCurrentId) {
      const current = songById(playlistState.current_song_id);
      if (current) {
        setPlayerTrack(current, false);
      } else {
        setPlayerTrack(null, false);
      }
    }
    renderAll();
  }

  function matchingLibrarySong(song) {
    const normalize = (value) => String(value || "").trim().toLocaleLowerCase();
    return librarySongs.find(
      (item) =>
        normalize(item.title) === normalize(song.name) &&
        normalize(item.artist) === normalize(song.artist) &&
        normalize(item.album) === normalize(song.album),
    );
  }

  function enrichPlaylistSong(song) {
    const catalogSong = matchingLibrarySong(song);
    return {
      ...song,
      language: catalogSong ? catalogSong.language : "",
      artwork_url: catalogSong ? catalogSong.artwork_url : null,
      audio_url: catalogSong ? catalogSong.audio_url : null,
      source_page_url: catalogSong ? catalogSong.source_page_url : null,
      availability: catalogSong ? catalogSong.availability : "unavailable",
      audio_verification: catalogSong ? catalogSong.audio_verification : "playback_unverified",
      availability_note: catalogSong ? catalogSong.availability_note : "No verified direct audio source is linked to this playlist entry.",
      catalog_id: catalogSong ? catalogSong.id : "",
    };
  }

  function populateLibraryFilters() {
    const languageFilter = byId("language-filter");
    const artistFilter = byId("artist-filter");
    const genreFilter = byId("genre-filter");
    const languages = [...new Set(librarySongs.map((song) => song.language))].sort();
    const artists = [...new Set(librarySongs.map((song) => song.artist))].sort((a, b) => a.localeCompare(b));
    const genres = [...new Set(librarySongs.map((song) => song.genre))].sort((a, b) => a.localeCompare(b));
    languageFilter.replaceChildren(new Option("All languages", ""));
    artistFilter.replaceChildren(new Option("All artists", ""));
    genreFilter.replaceChildren(new Option("All genres", ""));
    languages.forEach((language) => languageFilter.add(new Option(language, language)));
    artists.forEach((artist) => artistFilter.add(new Option(artist, artist)));
    genres.forEach((genre) => genreFilter.add(new Option(genre, genre)));
  }

  function renderLibrary() {
    const grid = byId("library-grid");
    if (!grid) return;
    grid.replaceChildren();
    if (librarySongs.length === 0) return;

    const query = byId("library-search-input").value.trim().toLocaleLowerCase();
    const language = byId("language-filter").value;
    const artist = byId("artist-filter").value;
    const genre = byId("genre-filter").value;
    const matches = librarySongs.filter((song) => {
      const text = `${song.title} ${song.artist}`.toLocaleLowerCase();
      return (!query || text.includes(query)) &&
        (!language || song.language === language) &&
        (!artist || song.artist === artist) &&
        (!genre || song.genre === genre);
    });

    const availableCount = matches.filter((song) => song.availability === "available").length;
    byId("library-meta").textContent =
      `${matches.length} of ${librarySongs.length} songs · ${availableCount} playable · search by title or artist`;
    if (matches.length === 0) {
      grid.append(createEmptyState("No songs match", "Try another title, artist, or filter."));
      return;
    }

    matches.forEach((song) => {
      const card = document.createElement("article");
      card.className = "library-card";

      const artwork = document.createElement("div");
      artwork.className = "library-artwork";
      artwork.classList.add(`palette-${librarySongs.indexOf(song) % 5}`);
      artwork.setAttribute("role", "img");
      artwork.setAttribute("aria-label", `Artwork is not provided for ${song.title}`);
      artwork.textContent = "♫";

      const details = document.createElement("div");
      details.className = "library-card-copy";
      const title = document.createElement("h2");
      title.textContent = song.title;
      const artistName = document.createElement("p");
      artistName.className = "library-artist";
      artistName.textContent = song.artist;
      const album = document.createElement("p");
      album.className = "library-album";
      album.textContent = song.album;
      const metadata = document.createElement("div");
      metadata.className = "library-card-meta";
      metadata.textContent = `${song.language} · ${song.genre} · ${formatDuration(song.duration_seconds)}`;
      const sourceStatus = document.createElement("p");
      sourceStatus.className = `library-source-status${song.availability === "available" ? " is-available" : " is-unavailable"}`;
      sourceStatus.textContent = song.availability === "available"
        ? `Direct audio · ${song.license_type}`
        : song.audio_verification === "rate_limited"
          ? "Temporarily unavailable · source rate-limited"
        : song.license_type === "Not verified"
          ? "Unavailable · no verified audio license"
          : "Unavailable · audio could not be verified";
      const attribution = document.createElement("p");
      attribution.className = "library-attribution";
      attribution.textContent = song.attribution_info;

      const actions = document.createElement("div");
      actions.className = "library-card-actions";
      const playButton = document.createElement("button");
      playButton.type = "button";
      playButton.className = "button button-primary";
      playButton.dataset.libraryAction = "play";
      playButton.dataset.librarySongId = song.id;
      playButton.textContent = song.availability === "available"
        ? "▶ Play"
        : song.audio_verification === "rate_limited"
          ? "Rate limited"
          : "Unavailable";
      playButton.disabled = song.availability !== "available";
      if (playButton.disabled) playButton.title = song.availability_note;
      const addButton = document.createElement("button");
      addButton.type = "button";
      addButton.className = "button button-ghost";
      addButton.dataset.libraryAction = "add";
      addButton.dataset.librarySongId = song.id;
      addButton.textContent = playlistState.songs.some((item) => item.catalog_id === song.id)
        ? "＋ Add again"
        : "＋ Add to playlist";
      actions.append(playButton, addButton);
      if (song.source_page_url) {
        const sourceLink = document.createElement("a");
        sourceLink.className = "library-stream-link";
        sourceLink.href = song.source_page_url;
        sourceLink.target = "_blank";
        sourceLink.rel = "noopener noreferrer";
        sourceLink.textContent = "Source + license ↗";
        actions.append(sourceLink);
      }

      details.append(title, artistName, album, metadata, sourceStatus, attribution, actions);
      card.append(artwork, details);
      grid.append(card);
    });
  }

  function setPlayerStatus(message) {
    byId("player-status-text").textContent = message;
  }

  function clearPlaybackLoadTimeout() {
    if (playbackLoadTimeoutId !== null) {
      window.clearTimeout(playbackLoadTimeoutId);
      playbackLoadTimeoutId = null;
    }
  }

  function schedulePlaybackLoadTimeout(attemptId) {
    clearPlaybackLoadTimeout();
    playbackLoadTimeoutId = window.setTimeout(() => {
      playbackLoadTimeoutId = null;
      if (attemptId !== playbackAttemptId || !playbackPending) return;
      playbackPending = false;
      setPlayerStatus("Audio loading timed out");
      if (!playbackErrorNotified) {
        showToast("The audio source did not start in time. It may be temporarily throttling requests.", true);
        playbackErrorNotified = true;
      }
    }, 20000);
  }

  function reportPlaybackError(attemptId, error = null) {
    if (attemptId !== playbackAttemptId) return;
    clearPlaybackLoadTimeout();
    playbackPending = false;
    const mediaErrorCode = audioPlayer.error?.code;
    const message = error?.name === "NotAllowedError"
      ? "Your browser blocked automatic playback. Press Play in the audio controls to start this track."
      : error?.name === "AbortError" || mediaErrorCode === 1
        ? "Playback was interrupted before the track started."
        : mediaErrorCode === 2
          ? "The audio connection failed. The source may be temporarily throttling requests."
          : mediaErrorCode === 3
            ? "Your browser could not decode this audio format."
            : "This audio file could not be loaded. The source may be throttling or unavailable; check its source page or try another track.";
    setPlayerStatus("Audio playback failed");
    if (!playbackErrorNotified) {
      showToast(message, true);
      playbackErrorNotified = true;
    }
  }

  function startPlayerTrack(song) {
    if (!song || song.availability !== "available" || !song.audio_url) {
      setPlayerTrack(song, false);
      showToast(song?.availability_note || "No verified direct audio source is available for this song.", true);
      return;
    }
    playbackErrorNotified = false;
    if (audioPlayer.getAttribute("src") !== song.audio_url) {
      setPlayerTrack(song, false);
    } else if (audioPlayer.error) {
      playbackAttemptId += 1;
      playbackErrorNotified = false;
      audioPlayer.load();
    }
    const attemptId = playbackAttemptId;
    playbackPending = true;
    setPlayerStatus("Loading audio…");
    schedulePlaybackLoadTimeout(attemptId);
    audioPlayer.play().catch((error) => {
      if (attemptId !== playbackAttemptId) return;
      if (error.name === "AbortError" && switchingAudioSource) return;
      reportPlaybackError(attemptId, error);
    });
  }

  function setPlayerTrack(song, autoplay) {
    const attemptId = ++playbackAttemptId;
    clearPlaybackLoadTimeout();
    playbackErrorNotified = false;
    playbackPending = false;
    switchingAudioSource = true;
    audioPlayer.pause();
    audioPlayer.removeAttribute("src");
    audioPlayer.load();
    window.setTimeout(() => {
      if (attemptId === playbackAttemptId) switchingAudioSource = false;
    }, 0);

    const artwork = byId("player-artwork");
    const streamLink = byId("player-stream-link");
    if (!song) {
      byId("player-song-name").textContent = "Nothing playing";
      byId("player-artist-name").textContent = "Choose a track from your playlist";
      byId("player-album-name").textContent = "";
      setPlayerStatus("C playlist ready");
      artwork.textContent = "♫";
      streamLink.classList.add("hidden");
      return;
    }

    byId("player-song-name").textContent = song.name;
    byId("player-artist-name").textContent = song.artist;
    byId("player-album-name").textContent = song.album;
    artwork.textContent = "♫";
    if (song.source_page_url) {
      streamLink.href = song.source_page_url;
      streamLink.classList.remove("hidden");
    } else {
      streamLink.classList.add("hidden");
    }

    if (song.availability !== "available" || !song.audio_url) {
      setPlayerStatus(song.audio_verification === "rate_limited"
        ? "Audio temporarily unavailable — source rate-limited"
        : "Audio unavailable — playback is disabled");
      if (autoplay) showToast(song.availability_note || "No verified direct audio source is available.", true);
      return;
    }

    audioPlayer.src = song.audio_url;
    audioPlayer.load();
    setPlayerStatus("Loading audio…");
    if (autoplay) startPlayerTrack(song);
  }

  function enqueuePlaylistTransition(operation) {
    const pending = playlistTransitionQueue.then(operation, operation);
    playlistTransitionQueue = pending.catch(() => {});
    return pending;
  }

  async function playPlaylistSongNow(id) {
    const result = await sendAction("play", { id });
    const song = songById(result.current_song_id);
    rememberSong(result.current_song_id);
    startPlayerTrack(song);
  }

  function playPlaylistSong(id) {
    return enqueuePlaylistTransition(() => playPlaylistSongNow(id));
  }

  function movePlaylist(action) {
    return enqueuePlaylistTransition(async () => {
      const result = await sendAction(action);
      rememberSong(result.current_song_id);
      startPlayerTrack(songById(result.current_song_id));
    });
  }

  async function addLibrarySong(catalogSong) {
    const result = await sendAction("add", {
      name: catalogSong.title,
      artist: catalogSong.artist,
      album: catalogSong.album,
      duration_seconds: catalogSong.duration_seconds,
    });
    const addedSong = playlistState.songs.find((song) => song.id === result.songs[result.songs.length - 1].id);
    showToast(result.message);
    return addedSong;
  }

  function playLibrarySong(catalogSong) {
    if (catalogSong.availability !== "available" || !catalogSong.audio_url) {
      showToast(catalogSong.availability_note || "No verified direct audio source is available.", true);
      return;
    }
    return enqueuePlaylistTransition(async () => {
      let playlistSong = playlistState.songs.find((song) => song.catalog_id === catalogSong.id);
      if (!playlistSong) playlistSong = await addLibrarySong(catalogSong);
      await playPlaylistSongNow(playlistSong.id);
    });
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
    if (song.artwork_url) {
      const image = document.createElement("img");
      image.src = song.artwork_url;
      image.alt = "";
      image.loading = "lazy";
      cover.append(image);
    } else {
      cover.setAttribute("aria-hidden", "true");
      cover.textContent = "♫";
    }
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

    const language = document.createElement("span");
    language.className = "track-language";
    language.textContent = song.language || "—";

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

    row.append(position, main, album, language, id, duration, actions);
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
    renderLibrary();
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

    const libraryButton = event.target.closest("[data-library-action]");
    if (libraryButton) {
      const catalogSong = librarySongs.find((song) => song.id === libraryButton.dataset.librarySongId);
      if (!catalogSong) {
        showToast("That library song is no longer available.", true);
        return;
      }
      try {
        if (libraryButton.dataset.libraryAction === "play") {
          await playLibrarySong(catalogSong);
        } else {
          await addLibrarySong(catalogSong);
        }
      } catch (error) {
        showToast(error.message, true);
      }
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
        await playPlaylistSong(song.id);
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

  byId("library-search-input").addEventListener("input", renderLibrary);
  byId("language-filter").addEventListener("change", renderLibrary);
  byId("artist-filter").addEventListener("change", renderLibrary);
  byId("genre-filter").addEventListener("change", renderLibrary);

  byId("next-button").addEventListener("click", async () => {
    try {
      await movePlaylist("next");
    } catch (error) {
      showToast(error.message, true);
    }
  });
  byId("previous-button").addEventListener("click", async () => {
    try {
      await movePlaylist("previous");
    } catch (error) {
      showToast(error.message, true);
    }
  });
  audioPlayer.addEventListener("play", () => {
    if (!audioPlayer.hasAttribute("src")) return;
    playbackPending = true;
    setPlayerStatus("Loading audio…");
    schedulePlaybackLoadTimeout(playbackAttemptId);
  });
  audioPlayer.addEventListener("loadstart", () => {
    if (audioPlayer.hasAttribute("src")) {
      setPlayerStatus("Loading audio…");
    }
  });
  audioPlayer.addEventListener("canplay", () => {
    if (audioPlayer.hasAttribute("src") && audioPlayer.paused) {
      setPlayerStatus("Ready to play");
    }
  });
  audioPlayer.addEventListener("waiting", () => {
    if (audioPlayer.hasAttribute("src") && !audioPlayer.paused) {
      setPlayerStatus("Buffering audio…");
    }
  });
  audioPlayer.addEventListener("stalled", () => {
    if (audioPlayer.hasAttribute("src") && !audioPlayer.paused) {
      setPlayerStatus("Audio connection stalled…");
    }
  });
  audioPlayer.addEventListener("playing", () => {
    clearPlaybackLoadTimeout();
    playbackPending = false;
    setPlayerStatus("Playing direct audio");
  });
  audioPlayer.addEventListener("pause", () => {
    if (
      !switchingAudioSource &&
      audioPlayer.hasAttribute("src") &&
      !audioPlayer.ended &&
      !audioPlayer.error
    ) {
      clearPlaybackLoadTimeout();
      playbackPending = false;
      setPlayerStatus("Playback paused");
    }
  });
  audioPlayer.addEventListener("error", () => {
    if (!audioPlayer.hasAttribute("src") || !audioPlayer.error) return;
    if (switchingAudioSource && audioPlayer.error.code === 1) return;
    reportPlaybackError(playbackAttemptId);
  });
  audioPlayer.addEventListener("ended", () => {
    movePlaylist("next").catch((error) => showToast(error.message, true));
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
  getLibrary().catch((error) => {
    byId("library-meta").textContent = "The music library could not be loaded.";
    byId("library-error").textContent = error.message;
    byId("library-error").classList.remove("hidden");
  });
  getState().catch((error) => {
    showToast(error.message, true);
    byId("player-status-text").textContent = "C playlist unavailable";
  });
})();
