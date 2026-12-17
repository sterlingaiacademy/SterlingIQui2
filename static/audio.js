/**
 * STERLING IQ — Subtle Sound Effects & Student Voice Module
 * Uses Web Audio API for gentle UI chimes and Web Speech API for voice narration & mic input.
 */
window.SterlingAudio = (() => {
  const AUDIO_STORAGE_KEY = "sterling_iq_audio_v1";

  let audioCtx = null;
  let activeUtterance = null;
  let activeButton = null;

  const prefs = {
    soundEnabled: true,
    autoVoice: false,
  };

  function loadPrefs() {
    try {
      const saved = JSON.parse(localStorage.getItem(AUDIO_STORAGE_KEY) || "{}");
      if (typeof saved.soundEnabled === "boolean") prefs.soundEnabled = saved.soundEnabled;
      if (typeof saved.autoVoice === "boolean") prefs.autoVoice = saved.autoVoice;
    } catch {
      // Ignore malformed storage
    }
  }

  function savePrefs() {
    try {
      localStorage.setItem(AUDIO_STORAGE_KEY, JSON.stringify(prefs));
    } catch {
      // Ignore storage errors
    }
  }

  function getCtx() {
    if (!audioCtx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return null;
      audioCtx = new Ctx();
    }
    if (audioCtx.state === "suspended") {
      audioCtx.resume().catch(() => {});
    }
    return audioCtx;
  }

  function playTone(freq, duration = 0.14, volume = 0.06, delay = 0, type = "sine") {
    if (!prefs.soundEnabled) return;
    const ctx = getCtx();
    if (!ctx) return;

    const now = ctx.currentTime + delay;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);

    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.exponentialRampToValueAtTime(volume, now + 0.015);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);

    osc.connect(gain);
    gain.connect(ctx.destination);

    osc.start(now);
    osc.stop(now + duration + 0.02);
  }

  // Soft classy chimes
  function playTap() {
    playTone(580, 0.07, 0.035, 0, "sine");
  }

  function playSend() {
    playTone(523.25, 0.12, 0.05, 0, "sine"); // C5
    playTone(659.25, 0.16, 0.045, 0.06, "sine"); // E5
  }

  function playReady() {
    playTone(523.25, 0.16, 0.05, 0, "triangle"); // C5
    playTone(659.25, 0.16, 0.05, 0.08, "triangle"); // E5
    playTone(783.99, 0.24, 0.055, 0.16, "sine"); // G5
  }

  // Clean math notation for natural spoken voice
  function cleanForSpeech(text) {
    return String(text || "")
      .replace(/√/g, "square root of ")
      .replace(/∫/g, "the integral of ")
      .replace(/Σ/g, "sum of ")
      .replace(/σ/g, "sigma ")
      .replace(/μ/g, "mu ")
      .replace(/λ/g, "lambda ")
      .replace(/β/g, "beta ")
      .replace(/≈/g, "approximately ")
      .replace(/≤/g, "less than or equal to ")
      .replace(/≥/g, "greater than or equal to ")
      .replace(/×/g, " times ")
      .replace(/−/g, " minus ")
      .replace(/→/g, " leads to ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function pickVoice() {
    if (!("speechSynthesis" in window)) return null;
    const voices = window.speechSynthesis.getVoices() || [];
    return (
      voices.find((v) => /en[-_](US|GB)/i.test(v.lang) && /natural|google|samantha|aria|jenny|zira/i.test(v.name)) ||
      voices.find((v) => /^en/i.test(v.lang)) ||
      voices[0] ||
      null
    );
  }

  function stopSpeaking() {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    if (activeButton) {
      activeButton.classList.remove("speaking");
      activeButton.innerHTML = `<span class="listen-icon">🔊</span><span>Listen</span>`;
      activeButton = null;
    }
    activeUtterance = null;
  }

  function buildStudentScript(topic) {
    const parts = [];
    if (topic.title) parts.push(`${topic.title}.`);
    if (topic.summary) parts.push(topic.summary);
    if (topic.company_example) {
      parts.push(`Here is a specific real-life business example using this theory. ${topic.company_example}`);
    } else if (topic.applications && topic.applications[0]) {
      parts.push(`In real business: ${topic.applications[0].area}. ${topic.applications[0].detail}`);
    }
    return cleanForSpeech(parts.join(" "));
  }

  function speakTopic(topic, btnEl = null) {
    if (!("speechSynthesis" in window)) return false;

    // Toggle off if clicking the same active Listen button
    if (btnEl && activeButton === btnEl) {
      stopSpeaking();
      return false;
    }

    stopSpeaking();

    const script = buildStudentScript(topic);
    if (!script) return false;

    const utter = new SpeechSynthesisUtterance(script);
    const voice = pickVoice();
    if (voice) utter.voice = voice;
    utter.rate = 0.98;
    utter.pitch = 1.0;

    activeUtterance = utter;
    activeButton = btnEl;

    if (btnEl) {
      btnEl.classList.add("speaking");
      btnEl.innerHTML = `<span class="voice-bars" aria-hidden="true"><i></i><i></i><i></i></span><span>Stop</span>`;
    }

    utter.onend = () => stopSpeaking();
    utter.onerror = () => stopSpeaking();

    window.speechSynthesis.speak(utter);
    return true;
  }

  // Speech-to-Text microphone input for students
  function supportsMic() {
    return Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
  }

  function startMic({ onResult, onStart, onEnd, onError }) {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) return null;

    const rec = new SpeechRec();
    rec.lang = "en-US";
    rec.interimResults = false;
    rec.maxAlternatives = 1;

    rec.onstart = () => {
      playTap();
      if (onStart) onStart();
    };
    rec.onresult = (e) => {
      const transcript = e.results?.[0]?.[0]?.transcript || "";
      if (transcript && onResult) onResult(transcript);
    };
    rec.onerror = (e) => {
      if (onError) onError(e.error);
    };
    rec.onend = () => {
      if (onEnd) onEnd();
    };

    try {
      rec.start();
      return rec;
    } catch {
      return null;
    }
  }

  loadPrefs();

  return {
    prefs,
    setSoundEnabled(val) {
      prefs.soundEnabled = Boolean(val);
      savePrefs();
      if (prefs.soundEnabled) playTap();
    },
    setAutoVoice(val) {
      prefs.autoVoice = Boolean(val);
      savePrefs();
      if (!prefs.autoVoice) stopSpeaking();
      else playTap();
    },
    playTap,
    playSend,
    playReady,
    speakTopic,
    stopSpeaking,
    supportsMic,
    startMic,
  };
})();
