(() => {
  const STORAGE_KEY = "bizmath_mentor_settings_v1";

  const state = {
    categories: {},
    serverAiConfigured: false,
    serverAiProvider: null,
    history: [],
    settings: {
      mode: "hybrid",
      provider: "gemini",
      apiKey: "",
    },
  };

  // DOM elements
  const ambientCanvas = document.getElementById("ambientCanvas");
  const brandHomeBtn = document.getElementById("brandHomeBtn");
  const openDrawerBtn = document.getElementById("openDrawerBtn");
  const closeDrawerBtn = document.getElementById("closeDrawerBtn");
  const topicsDrawer = document.getElementById("topicsDrawer");
  const topicFilter = document.getElementById("topicFilter");
  const topicList = document.getElementById("topicList");
  const topicCount = document.getElementById("topicCount");

  const chatStream = document.getElementById("chatStream");
  const welcomeCard = document.getElementById("welcomeCard");
  const chatForm = document.getElementById("chatForm");
  const chatInput = document.getElementById("chatInput");
  const micBtn = document.getElementById("micBtn");
  const sendBtn = document.getElementById("sendBtn");
  const clearChatBtn = document.getElementById("clearChatBtn");
  const aiStatusDot = document.getElementById("aiStatusDot");
  const voiceToggleBtn = document.getElementById("voiceToggleBtn");
  const voiceStatusDot = document.getElementById("voiceStatusDot");
  const voiceToggleLabel = document.getElementById("voiceToggleLabel");

  // Preferences Modal
  const settingsModal = document.getElementById("settingsModal");
  const openSettingsBtn = document.getElementById("openSettingsBtn");
  const closeSettingsBtn = document.getElementById("closeSettingsBtn");
  const levelSelect = document.getElementById("levelSelect");
  const soundToggle = document.getElementById("soundToggle");
  const modeSelect = document.getElementById("modeSelect");
  const providerSelect = document.getElementById("providerSelect");
  const apiKeyInput = document.getElementById("apiKeyInput");
  const serverKeyStatus = document.getElementById("serverKeyStatus");
  const saveSettingsBtn = document.getElementById("saveSettingsBtn");
  const clearKeyBtn = document.getElementById("clearKeyBtn");
  const exportChatBtn = document.getElementById("exportChatBtn");

  function loadSettings() {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
      if (saved.mode) state.settings.mode = saved.mode;
      if (saved.provider) state.settings.provider = saved.provider;
      if (typeof saved.apiKey === "string") state.settings.apiKey = saved.apiKey;
    } catch {
      // Ignore malformed storage
    }
    syncSettingsUI();
  }

  function saveSettings() {
    state.settings.mode = modeSelect.value;
    state.settings.provider = providerSelect.value;
    state.settings.apiKey = apiKeyInput.value.trim();
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state.settings));
    syncSettingsUI();
    settingsModal.classList.add("hidden");
  }

  function syncSettingsUI() {
    modeSelect.value = state.settings.mode;
    providerSelect.value = state.settings.provider;
    apiKeyInput.value = state.settings.apiKey;

    const hasAi = Boolean(state.settings.apiKey || state.serverAiConfigured);
    aiStatusDot.classList.toggle("active", hasAi);

    if (state.serverAiConfigured) {
      serverKeyStatus.textContent = `Server .env key active (${state.serverAiProvider}).`;
    } else {
      serverKeyStatus.textContent = "";
    }
  }

  async function fetchTopics() {
    try {
      const res = await fetch("/api/topics");
      const data = await res.json();
      state.categories = data.categories || {};
      state.serverAiConfigured = Boolean(data.server_ai_configured);
      state.serverAiProvider = data.server_ai_provider || null;
      topicCount.textContent = data.total || 0;
      renderTopicList("");
      syncSettingsUI();
    } catch {
      topicList.innerHTML = `<div class="drawer-empty">Could not load syllabus topics.</div>`;
    }
  }

  function renderTopicList(filterText) {
    const q = filterText.trim().toLowerCase();
    topicList.innerHTML = "";
    let shown = 0;

    for (const [category, items] of Object.entries(state.categories)) {
      const filtered = items.filter(
        (t) => !q || t.title.toLowerCase().includes(q) || category.toLowerCase().includes(q)
      );
      if (!filtered.length) continue;

      const group = document.createElement("div");
      group.className = "topic-group";

      const title = document.createElement("div");
      title.className = "topic-group-title";
      title.textContent = category;
      group.appendChild(title);

      filtered.forEach((topic) => {
        shown += 1;
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "topic-item";
        btn.textContent = topic.title;
        btn.addEventListener("click", () => {
          closeDrawer();
          askChatbot(topic.title, topic.id);
        });
        group.appendChild(btn);
      });

      topicList.appendChild(group);
    }

    if (shown === 0) {
      topicList.innerHTML = `<div class="drawer-empty">No matching topics. Press Enter in the search bar to ask directly.</div>`;
    }
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function scrollToBottom() {
    requestAnimationFrame(() => {
      chatStream.scrollTop = chatStream.scrollHeight;
    });
  }

  function enterConversationMode() {
    if (welcomeCard) welcomeCard.classList.add("hidden");
    clearChatBtn.classList.remove("hidden");
    if (ambientCanvas) ambientCanvas.classList.add("faded");
  }

  function syncAudioUI() {
    const audio = window.SterlingAudio;
    if (!audio) return;
    if (soundToggle) soundToggle.checked = audio.prefs.soundEnabled;
    if (voiceStatusDot) voiceStatusDot.classList.toggle("active", audio.prefs.autoVoice);
    if (voiceToggleLabel) {
      voiceToggleLabel.textContent = audio.prefs.autoVoice ? "Voice On" : "Voice";
    }
    if (micBtn && !audio.supportsMic()) {
      micBtn.classList.add("hidden");
    }
  }

  function resetConversation() {
    if (window.SterlingAudio) window.SterlingAudio.stopSpeaking();
    if (window.BizMathAnimations) window.BizMathAnimations.destroyAll();
    state.history = [];
    chatStream.querySelectorAll(".msg-row").forEach((el) => el.remove());
    if (welcomeCard) welcomeCard.classList.remove("hidden");
    clearChatBtn.classList.add("hidden");
    if (ambientCanvas) ambientCanvas.classList.remove("faded");
    chatInput.focus();
  }

  function appendUserBubble(text) {
    enterConversationMode();
    const row = document.createElement("div");
    row.className = "msg-row user";
    row.innerHTML = `<div class="user-bubble">${escapeHtml(text)}</div>`;
    chatStream.appendChild(row);
    scrollToBottom();
  }

  function appendThinking() {
    const row = document.createElement("div");
    row.className = "msg-row bot";
    row.innerHTML = `
      <div class="thinking-pill">
        <span class="thinking-dots"><span></span><span></span><span></span></span>
        <span>Preparing visual &amp; business intuition...</span>
      </div>
    `;
    chatStream.appendChild(row);
    scrollToBottom();
    return row;
  }

  function topicToMarkdown(topic) {
    const apps = (topic.applications || [])
      .map((a) => `- **${a.area}:** ${a.detail}`)
      .join("\n");
    const careers = (topic.careers || []).join(", ");
    return [
      `## ${topic.title} (${topic.category})`,
      "",
      topic.summary,
      "",
      "### Real-World Business Applications",
      apps,
      "",
      topic.mini_case ? `### Worked Mini Case\n${topic.mini_case}\n` : "",
      careers ? `**Roles:** ${careers}\n` : "",
      topic.discussion_prompt ? `**Discussion Prompt:** ${topic.discussion_prompt}` : "",
    ]
      .filter(Boolean)
      .join("\n");
  }

  function appendTopicCard(payload) {
    const topic = payload.topic;
    const related = payload.related_topics || [];
    state.history.push(topic);

    const animEngine = window.BizMathAnimations;
    const animType = animEngine ? animEngine.resolveAnimationType(topic) : "harmonic_flow";
    const animMeta = animEngine
      ? animEngine.getMeta(animType)
      : { badge: "Live Visual", caption: "" };

    const domAnim = window.SterlingDomainAnimations;

    const appsHtml = (topic.applications || [])
      .map((a, idx) => {
        const badge = domAnim ? domAnim.getMiniBadgeHtml(`${a.area} ${a.detail}`).html : "";
        return `
        <div class="app-row" data-app-idx="${idx}" role="button" tabindex="0" aria-expanded="false">
          <div class="app-row-header">
            ${badge}
            <div class="app-row-body">
              <div class="app-row-title-line">
                <h4>${escapeHtml(a.area)}</h4>
                <span class="app-explore-pill">Explore Case &amp; Math →</span>
              </div>
              <p>${escapeHtml(a.detail)}</p>
            </div>
          </div>
          <div class="app-deep-dive hidden"></div>
        </div>`;
      })
      .join("");

    // Build animated Step-by-Step Example HTML with domain-matched scene
    let stepCaseHtml = "";
    if (topic.mini_case) {
      const caseBadge = domAnim
        ? domAnim.getMiniBadgeHtml(`${topic.mini_case} ${topic.title}`)
        : { domain: { label: "Worked Example" }, html: "" };
      const steps = domAnim ? domAnim.splitCaseIntoSteps(topic.mini_case) : [topic.mini_case];
      const stepsItemsHtml = steps
        .map(
          (stepText, idx) => `
          <div class="step-item" style="animation-delay: ${(idx * 0.22).toFixed(2)}s">
            <span class="step-num">${idx + 1}</span>
            <p class="step-text">${escapeHtml(stepText)}</p>
          </div>`
        )
        .join("");

      stepCaseHtml = `
        <div class="step-case-wrap">
          <div class="step-scene-banner">
            <div class="step-scene-left">
              ${caseBadge.html}
              <div>
                <div class="step-scene-kicker">Animated Scenario</div>
                <div class="step-scene-title">${escapeHtml(caseBadge.domain.label)}</div>
              </div>
            </div>
            <button class="vis-btn replay-steps-btn" type="button">Replay Steps</button>
          </div>
          <div class="step-timeline">${stepsItemsHtml}</div>
        </div>
      `;
    }

    const careersHtml = (topic.careers || [])
      .map((c) => `<span class="role-chip">${escapeHtml(c)}</span>`)
      .join("");

    const relatedHtml = related
      .slice(0, 3)
      .map(
        (r) =>
          `<button class="related-pill" type="button" data-topic-id="${escapeHtml(r.id)}">${escapeHtml(r.title)}</button>`
      )
      .join("");

    const hasSpotlight = Boolean(topic.company_example || topic.theory);
    const hasCase = Boolean(topic.mini_case);
    const hasDiscussion = Boolean(topic.discussion_prompt || careersHtml);

    const row = document.createElement("div");
    row.className = "msg-row bot";
    row.innerHTML = `
      <article class="topic-card">
        <div class="card-top">
          <div>
            <div class="card-meta">${escapeHtml(topic.category)}</div>
            <h3 class="card-title">${escapeHtml(topic.title)}</h3>
          </div>
          <div class="card-actions">
            <button class="card-action-btn listen-btn" type="button" title="Listen to voice explanation">
              <span class="listen-icon">🔊</span><span>Listen</span>
            </button>
            <button class="card-action-btn copy-btn" type="button">Copy</button>
          </div>
        </div>

        <div class="visual-stage">
          <div class="visual-toolbar">
            <span class="visual-live-badge">
              <span class="live-pulse"></span>
              <span>${escapeHtml(animMeta.badge)}</span>
            </span>
            <div class="visual-controls">
              <button class="vis-btn pause-btn" type="button">Pause</button>
              <button class="vis-btn replay-btn" type="button">Replay</button>
            </div>
          </div>
          <div class="visual-canvas-wrap">
            <canvas class="visual-canvas"></canvas>
          </div>
          <div class="visual-caption">${escapeHtml(animMeta.caption)}</div>
        </div>

        <p class="card-summary">${escapeHtml(topic.summary)}</p>

        ${
          hasSpotlight
            ? `<div class="theory-spotlight">
                 <div class="theory-header">
                   <span class="theory-label">Theory in Real Life</span>
                   ${topic.theory ? `<span class="theory-formula-pill">${escapeHtml(topic.theory)}</span>` : ""}
                 </div>
                 ${topic.company_example ? `<p class="theory-company-text">${escapeHtml(topic.company_example)}</p>` : ""}
               </div>`
            : ""
        }

        <div class="card-tabs" role="tablist">
          <button class="tab-btn active" type="button" data-tab="apps">More Business Uses</button>
          ${hasCase ? `<button class="tab-btn" type="button" data-tab="case">Step-by-Step Example</button>` : ""}
          ${hasDiscussion ? `<button class="tab-btn" type="button" data-tab="discuss">Challenge &amp; Careers</button>` : ""}
        </div>

        <div class="tab-panel" data-panel="apps">
          <div class="app-list">${appsHtml || "<p>No applications listed.</p>"}</div>
        </div>

        ${
          hasCase
            ? `<div class="tab-panel hidden" data-panel="case">
                 ${stepCaseHtml}
               </div>`
            : ""
        }

        ${
          hasDiscussion
            ? `<div class="tab-panel hidden" data-panel="discuss">
                 ${topic.discussion_prompt ? `<div class="prompt-callout">${escapeHtml(topic.discussion_prompt)}</div>` : ""}
                 ${careersHtml ? `<div class="roles-inline"><span class="roles-label">Careers using this:</span>${careersHtml}</div>` : ""}
               </div>`
            : ""
        }

        ${
          relatedHtml
            ? `<div class="related-footer">
                 <span class="related-label">Explore next</span>
                 ${relatedHtml}
               </div>`
            : ""
        }
      </article>
    `;

    chatStream.appendChild(row);

    // Play ready chime & optional auto-voice
    const audio = window.SterlingAudio;
    const listenBtn = row.querySelector(".listen-btn");
    if (audio) {
      audio.playReady();
      if (listenBtn) {
        listenBtn.addEventListener("click", () => {
          audio.playTap();
          audio.speakTopic(topic, listenBtn);
        });
      }
      if (audio.prefs.autoVoice) {
        setTimeout(() => audio.speakTopic(topic, listenBtn), 260);
      }
    }

    // Mount live dynamic canvas animation
    const canvas = row.querySelector(".visual-canvas");
    if (animEngine && canvas) {
      const animInstance = animEngine.mount(canvas, { ...topic, animation_type: animType });
      const pauseBtn = row.querySelector(".pause-btn");
      const replayBtn = row.querySelector(".replay-btn");

      pauseBtn.addEventListener("click", () => {
        if (audio) audio.playTap();
        const isPaused = animInstance.togglePause();
        pauseBtn.textContent = isPaused ? "Play" : "Pause";
      });
      replayBtn.addEventListener("click", () => {
        if (audio) audio.playTap();
        animInstance.replay();
        pauseBtn.textContent = "Pause";
      });
    }

    // Wire clean tabs + step-by-step replay animation
    function replayStepAnimations() {
      const items = row.querySelectorAll(".step-item");
      items.forEach((el, idx) => {
        el.style.animation = "none";
        void el.offsetWidth; // trigger reflow
        el.style.animation = `stepReveal 0.45s cubic-bezier(0.22, 1, 0.36, 1) ${(idx * 0.22).toFixed(2)}s forwards`;
      });
    }

    const replayStepsBtn = row.querySelector(".replay-steps-btn");
    if (replayStepsBtn) {
      replayStepsBtn.addEventListener("click", () => {
        if (audio) audio.playTap();
        replayStepAnimations();
      });
    }

    const tabBtns = row.querySelectorAll(".tab-btn");
    const tabPanels = row.querySelectorAll(".tab-panel");
    tabBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        if (audio) audio.playTap();
        const target = btn.dataset.tab;
        tabBtns.forEach((b) => b.classList.toggle("active", b === btn));
        tabPanels.forEach((p) => p.classList.toggle("hidden", p.dataset.panel !== target));
        if (target === "case") replayStepAnimations();
      });
    });

    // Wire interactive "More Business Uses" deep-dive cards
    function renderDeepDiveHtml(dd) {
      const companiesHtml = (dd.real_companies || [])
        .map(
          (c) => `
          <div class="app-dd-company-item">
            <span class="app-dd-company-name">${escapeHtml(c.name || "Company")}</span>
            <span>${escapeHtml(c.how_they_use_it || "")}</span>
          </div>`
        )
        .join("");
      return `
        ${
          companiesHtml
            ? `<div class="app-dd-block">
                 <div class="app-dd-label">Real-Life Companies Using This</div>
                 <div class="app-dd-companies">${companiesHtml}</div>
               </div>`
            : ""
        }
        ${
          dd.math_model
            ? `<div class="app-dd-block">
                 <div class="app-dd-label">How the Math Works</div>
                 <div class="app-dd-formula">${escapeHtml(dd.math_model)}</div>
               </div>`
            : ""
        }
        ${
          dd.worked_example
            ? `<div class="app-dd-block">
                 <div class="app-dd-label">Worked Classroom Example</div>
                 <p class="app-dd-text">${escapeHtml(dd.worked_example)}</p>
               </div>`
            : ""
        }
        ${
          dd.teacher_tip
            ? `<div class="app-dd-block">
                 <div class="app-dd-label">Teacher's Board Tip</div>
                 <p class="app-dd-text">${escapeHtml(dd.teacher_tip)}</p>
               </div>`
            : ""
        }
        ${
          dd.classroom_question
            ? `<div class="app-dd-question">${escapeHtml(dd.classroom_question)}</div>`
            : ""
        }
      `;
    }

    row.querySelectorAll(".app-row").forEach((cardEl) => {
      const idx = Number(cardEl.dataset.appIdx);
      const appItem = (topic.applications || [])[idx];
      if (!appItem) return;
      const diveBox = cardEl.querySelector(".app-deep-dive");
      const pill = cardEl.querySelector(".app-explore-pill");

      async function toggleCard(e) {
        if (e.target.closest(".app-deep-dive")) return;
        if (audio) audio.playTap();
        const willOpen = diveBox.classList.contains("hidden");
        cardEl.classList.toggle("is-open", willOpen);
        cardEl.setAttribute("aria-expanded", String(willOpen));
        diveBox.classList.toggle("hidden", !willOpen);
        if (pill) pill.textContent = willOpen ? "Hide Details ↑" : "Explore Case & Math →";

        if (!willOpen || diveBox.dataset.loaded === "true") return;

        if (appItem.deep_dive) {
          diveBox.innerHTML = renderDeepDiveHtml(appItem.deep_dive);
          diveBox.dataset.loaded = "true";
          return;
        }

        diveBox.innerHTML = `<div class="app-dd-loading">Loading real-world companies, worked example &amp; teaching guide...</div>`;
        try {
          const resp = await fetch("/api/application-detail", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              topic_title: topic.title,
              area: appItem.area,
              detail: appItem.detail,
              level: state.level,
              provider: state.provider,
              api_key: state.apiKey,
            }),
          });
          const data = await resp.json();
          if (!resp.ok || !data.found) {
            diveBox.innerHTML = `<div class="app-dd-loading">${escapeHtml(data.error || "Could not load details.")}</div>`;
            return;
          }
          appItem.deep_dive = data.deep_dive;
          diveBox.innerHTML = renderDeepDiveHtml(data.deep_dive);
          diveBox.dataset.loaded = "true";
        } catch (err) {
          diveBox.innerHTML = `<div class="app-dd-loading">Network error: ${escapeHtml(err.message)}</div>`;
        }
      }

      cardEl.addEventListener("click", toggleCard);
      cardEl.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          toggleCard(e);
        }
      });
    });

    // Wire Copy button
    const copyBtn = row.querySelector(".copy-btn");
    copyBtn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(topicToMarkdown(topic));
        copyBtn.textContent = "Copied";
        setTimeout(() => (copyBtn.textContent = "Copy"), 1600);
      } catch {
        copyBtn.textContent = "Failed";
      }
    });

    // Wire related topic pills
    row.querySelectorAll(".related-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        askChatbot(pill.textContent, pill.dataset.topicId);
      });
    });

    scrollToBottom();
  }

  function appendNoticeCard(message, suggestions = []) {
    const row = document.createElement("div");
    row.className = "msg-row bot";

    const suggHtml = suggestions
      .slice(0, 4)
      .map(
        (s) =>
          `<button class="related-pill" type="button" data-topic-id="${escapeHtml(s.id)}">${escapeHtml(s.title)}</button>`
      )
      .join("");

    row.innerHTML = `
      <div class="notice-card">
        <p>${escapeHtml(message)}</p>
        ${
          suggHtml
            ? `<div class="related-footer" style="margin-top:14px;padding-top:12px;">
                 <span class="related-label">Try instead</span>
                 ${suggHtml}
               </div>`
            : ""
        }
      </div>
    `;

    row.querySelectorAll(".related-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        askChatbot(pill.textContent, pill.dataset.topicId);
      });
    });

    chatStream.appendChild(row);
    scrollToBottom();
  }

  async function askChatbot(message, topicId = "") {
    const trimmed = message.trim();
    if (!trimmed) return;

    if (window.SterlingAudio) {
      window.SterlingAudio.stopSpeaking();
      window.SterlingAudio.playSend();
    }

    appendUserBubble(trimmed);
    chatInput.value = "";
    sendBtn.disabled = true;
    const thinkingRow = appendThinking();

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: trimmed,
          topic_id: topicId,
          level: levelSelect.value,
          mode: state.settings.mode,
          provider: state.settings.provider,
          api_key: state.settings.apiKey,
        }),
      });

      const data = await res.json();
      thinkingRow.remove();

      if (data.found && data.topic) {
        appendTopicCard(data);
      } else {
        appendNoticeCard(
          data.message || data.error || "Could not process that topic.",
          data.suggestions || []
        );
      }
    } catch {
      thinkingRow.remove();
      appendNoticeCard("Could not reach the server. Please check that Flask is running.");
    } finally {
      sendBtn.disabled = false;
      chatInput.focus();
    }
  }

  // Drawer helpers
  function openDrawer() {
    topicsDrawer.classList.remove("hidden");
    setTimeout(() => topicFilter.focus(), 60);
  }
  function closeDrawer() {
    topicsDrawer.classList.add("hidden");
  }

  // Event Listeners
  chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    askChatbot(chatInput.value);
  });

  document.querySelectorAll(".suggestion-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      askChatbot(pill.textContent, pill.dataset.topicId);
    });
  });

  openDrawerBtn.addEventListener("click", openDrawer);
  closeDrawerBtn.addEventListener("click", closeDrawer);
  topicsDrawer.addEventListener("click", (e) => {
    if (e.target === topicsDrawer) closeDrawer();
  });

  topicFilter.addEventListener("input", (e) => renderTopicList(e.target.value));

  if (brandHomeBtn) brandHomeBtn.addEventListener("click", resetConversation);
  clearChatBtn.addEventListener("click", resetConversation);

  openSettingsBtn.addEventListener("click", () => {
    syncSettingsUI();
    settingsModal.classList.remove("hidden");
  });
  closeSettingsBtn.addEventListener("click", () => settingsModal.classList.add("hidden"));
  settingsModal.addEventListener("click", (e) => {
    if (e.target === settingsModal) settingsModal.classList.add("hidden");
  });
  saveSettingsBtn.addEventListener("click", saveSettings);
  clearKeyBtn.addEventListener("click", () => {
    apiKeyInput.value = "";
    state.settings.apiKey = "";
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state.settings));
    syncSettingsUI();
  });

  exportChatBtn.addEventListener("click", () => {
    if (!state.history.length) {
      alert("Ask at least one math topic first to export notes.");
      return;
    }
    const content =
      "# STERLING IQ — Business & Management Math Notes\n\n" +
      state.history.map(topicToMarkdown).join("\n\n---\n\n");
    const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "sterling-iq-notes.md";
    a.click();
    URL.revokeObjectURL(url);
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeDrawer();
      settingsModal.classList.add("hidden");
    }
  });

  // Voice & Sound Controls
  if (voiceToggleBtn && window.SterlingAudio) {
    voiceToggleBtn.addEventListener("click", () => {
      window.SterlingAudio.setAutoVoice(!window.SterlingAudio.prefs.autoVoice);
      syncAudioUI();
    });
  }

  if (soundToggle && window.SterlingAudio) {
    soundToggle.addEventListener("change", () => {
      window.SterlingAudio.setSoundEnabled(soundToggle.checked);
    });
  }

  if (micBtn && window.SterlingAudio) {
    micBtn.addEventListener("click", () => {
      window.SterlingAudio.startMic({
        onStart() {
          micBtn.classList.add("listening");
          chatInput.placeholder = "Listening... speak your math topic";
        },
        onResult(transcript) {
          chatInput.value = transcript;
          askChatbot(transcript);
        },
        onEnd() {
          micBtn.classList.remove("listening");
          chatInput.placeholder = "Ask STERLING IQ any math topic — e.g. derivatives, NPV, queues, matrices...";
        },
      });
    });
  }

  // Init
  loadSettings();
  syncAudioUI();
  fetchTopics();
  // The theme hides the decorative background; only draw it if it is shown.
  if (window.BizMathAnimations && ambientCanvas && getComputedStyle(ambientCanvas).display !== "none") {
    window.BizMathAnimations.initAmbient(ambientCanvas);
  }
})();
