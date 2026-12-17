/* NoBarrier-AI frontend: vanilla JS, no libraries. All AI output is rendered with textContent (no HTML injection). */
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const prefs = JSON.parse(localStorage.getItem("nb-prefs") || "{}");

  // ------------------------------------------------------------------ helpers
  function announce(msg) {
    const el = $("#announcer");
    el.textContent = "";
    setTimeout(() => { el.textContent = msg; }, 50);
  }

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  function showMsg(container, kind, msg) {
    clearMsg(container);
    const a = el("div", `alert ${kind}`, msg);
    a.setAttribute("role", kind === "error" ? "alert" : "status");
    a.dataset.msg = "1";
    container.appendChild(a);
    if (kind === "error") announce("Error: " + msg);
  }
  function clearMsg(container) { $$("[data-msg]", container).forEach((n) => n.remove()); }

  async function withBusy(btn, fn) {
    if (btn.disabled) return;
    btn.disabled = true; btn.classList.add("busy"); btn.setAttribute("aria-busy", "true");
    try { return await fn(); }
    finally { btn.disabled = false; btn.classList.remove("busy"); btn.removeAttribute("aria-busy"); }
  }

  async function api(url, options = {}) {
    let res;
    try { res = await fetch(url, options); }
    catch { throw new Error("Cannot reach the NoBarrier-AI server. Is it running?"); }
    const type = res.headers.get("content-type") || "";
    if (!type.includes("application/json")) {
      if (!res.ok) throw new Error(`Server error (${res.status}).`);
      return res;
    }
    const data = await res.json();
    if (!res.ok || data.ok === false) throw new Error(data.error || `Request failed (${res.status}).`);
    return data;
  }
  const postJSON = (url, body) => api(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

  const detectLang = (t) => {
    const bn = (t.match(/[\u0980-\u09FF]/g) || []).length;
    const en = (t.match(/[A-Za-z]/g) || []).length;
    return bn >= en && bn > 0 ? "bn" : "en";
  };
  const langName = (l) => ({ bn: "Bengali", en: "English", mixed: "Mixed", none: "No speech" }[l] || l);

  // ------------------------------------------------------------------ navigation
  const views = ["home", "stt", "tts", "sms", "tr"];
  function go(name, { focus = true } = {}) {
    if (!views.includes(name)) name = "home";
    views.forEach((v) => { $(`#view-${v}`).hidden = v !== name; });
    if (location.hash !== `#${name}`) history.replaceState(null, "", `#${name}`);
    if (focus) { const h = $(`#view-${name} h1`); h.setAttribute("tabindex", "-1"); h.focus(); }
    window.scrollTo(0, 0);
  }
  document.addEventListener("click", (e) => {
    const n = e.target.closest("[data-nav]");
    if (n) { e.preventDefault(); go(n.dataset.nav); }
  });
  window.addEventListener("hashchange", () => go(location.hash.slice(1)));
  document.addEventListener("keydown", (e) => {
    if (!e.altKey || e.ctrlKey || e.metaKey) return;
    const map = { 0: "home", 1: "stt", 2: "tts", 3: "sms", 4: "tr" };
    if (map[e.key] !== undefined) { e.preventDefault(); go(map[e.key]); }
  });

  // ------------------------------------------------------------------ settings
  function applyPrefs() {
    document.documentElement.style.setProperty("--scale", (prefs.font || 100) / 100);
    document.documentElement.dataset.theme = prefs.theme || "light";
    document.documentElement.dataset.motion = prefs.motion ? "reduce" : "";
    $("#set-font").value = prefs.font || 100;
    $("#set-font-val").textContent = `${prefs.font || 100}%`;
    $(`input[name="theme"][value="${prefs.theme || "light"}"]`).checked = true;
    $("#set-autoread").checked = !!prefs.autoread;
    $("#set-motion").checked = !!prefs.motion;
  }
  function savePrefs() { localStorage.setItem("nb-prefs", JSON.stringify(prefs)); applyPrefs(); }
  $("#open-settings").addEventListener("click", () => $("#settings").showModal());
  $("#set-font").addEventListener("input", (e) => { prefs.font = +e.target.value; savePrefs(); });
  $$('input[name="theme"]').forEach((r) => r.addEventListener("change", (e) => { prefs.theme = e.target.value; savePrefs(); }));
  $("#set-autoread").addEventListener("change", (e) => { prefs.autoread = e.target.checked; savePrefs(); });
  $("#set-motion").addEventListener("change", (e) => { prefs.motion = e.target.checked; savePrefs(); });

  // ------------------------------------------------------------------ cloud consent (per session, all boxes in sync)
  let cloudConsent = sessionStorage.getItem("nb-consent") === "1";
  function syncConsent() { $$(".cloud-consent").forEach((c) => { c.checked = cloudConsent; }); updateSttButton(); }
  $$(".cloud-consent").forEach((c) => c.addEventListener("change", (e) => {
    cloudConsent = e.target.checked;
    sessionStorage.setItem("nb-consent", cloudConsent ? "1" : "0");
    syncConsent();
    announce(cloudConsent ? "Cloud processing allowed for this session." : "Cloud processing turned off.");
  }));

  // ------------------------------------------------------------------ health
  let hosted = false;
  async function health() {
    try {
      const h = await api("/api/health");
      if (h.hosted && !hosted) {
        hosted = true;
        $("#hosted-note").hidden = false;
        $('input[name="tr-engine"][value="cloud"]').checked = true;   // no local AI on a server
        $("#tr-consent").hidden = false;
      }
      setPill("#pill-local", h.ollama.available, h.ollama.available ? h.ollama.model : (h.hosted ? "your computer only" : "offline"), h.ollama.reason);
      setPill("#pill-cloud", h.gemini.available, h.gemini.available ? "ready" : "no key", h.gemini.reason);
    } catch {
      setPill("#pill-local", false, "server down"); setPill("#pill-cloud", false, "server down");
    }
  }
  function setPill(sel, up, state, reason) {
    const p = $(sel);
    p.classList.toggle("up", up); p.classList.toggle("down", !up);
    $(".pill-state", p).textContent = state;
    p.title = reason || state;
    p.setAttribute("aria-label", `${$(".pill-label", p).textContent}: ${state}${reason ? ". " + reason : ""}`);
  }

  // ------------------------------------------------------------------ speech synthesis (device)
  const synth = window.speechSynthesis;
  let voices = [];
  function loadVoices() { voices = synth ? synth.getVoices() : []; updateVoiceInfo(); }
  if (synth) { loadVoices(); synth.addEventListener?.("voiceschanged", loadVoices); }


  function findVoice(lang) { return voices.find((v) => v.lang.toLowerCase().startsWith(lang === "bn" ? "bn" : "en")); }

  function updateVoiceInfo() {
    const info = $("#voice-info");
    if (!info) return;
    if (!synth) { info.textContent = "This browser has no speech synthesis. Use the cloud voice below."; return; }
    const bn = findVoice("bn"), en = findVoice("en");
    info.textContent = `Device voices: Bengali ${bn ? "✔ " + bn.name : "✖ not installed (use cloud voice below)"} · English ${en ? "✔ " + en.name : "✖ none"}`;
  }

  // Chrome cuts long utterances, so speak sentence by sentence.
  function speak(text, lang = "auto", rate = null) {
    text = (text || "").trim();
    if (!text) { announce("Nothing to read."); return false; }
    if (lang === "auto") lang = detectLang(text);
    if (!synth) { announce("Speech is not supported in this browser."); return false; }
    const voice = findVoice(lang);
    if (!voice) {
      const msg = lang === "bn"
        ? "No Bengali voice is installed on this device. Open Text to Voice and use the cloud voice (with consent)."
        : "No English voice found on this device.";
      announce(msg);
      return msg;
    }
    synth.cancel();
    const r = rate ?? +$("#tts-rate").value;
    const parts = text.match(/[^।.!?\n]+[।.!?\n]*/g) || [text];
    parts.forEach((p) => {
      const u = new SpeechSynthesisUtterance(p.trim());
      u.voice = voice; u.lang = voice.lang; u.rate = r;
      synth.speak(u);
    });
    return true;
  }

  // ------------------------------------------------------------------ shared output actions (the engine's "send to")
  const targets = { tr: "#tr-in", sms: "#sms-in", tts: "#tts-text" };
  document.addEventListener("click", async (e) => {
    const b = e.target.closest(".actions [data-act]");
    if (!b) return;
    const src = $("#" + b.closest(".actions").dataset.source);
    const text = src.value.trim();
    if (!text) { announce("There is no text yet."); return; }
    if (b.dataset.act === "copy") {
      try { await navigator.clipboard.writeText(text); announce("Copied to clipboard."); b.textContent = "Copied ✔"; setTimeout(() => (b.textContent = "Copy · কপি"), 1500); }
      catch { src.select(); announce("Press Ctrl+C to copy."); }
    } else if (b.dataset.act === "speak") {
      const r = speak(text);
      if (typeof r === "string") showMsg(b.closest(".panel"), "warn", r);
    } else if (b.dataset.act === "send") {
      const to = b.dataset.to;
      $(targets[to]).value = text;
      go(to);
      announce(`Text sent to ${{ tr: "Translate", sms: "Smart SMS", tts: "Text to Voice" }[to]}.`);
    }
  });

  // ------------------------------------------------------------------ MODULE 01: speech to text
  let recorder = null, recChunks = [], recTimer = null, recStart = 0, audioBlob = null, levelRAF = null, stream = null;
  const MAX_REC_MS = 60000;

  function updateSttButton() { $("#stt-run").disabled = !(audioBlob && cloudConsent); }

  $("#rec-btn").addEventListener("click", async () => {
    if (recorder && recorder.state === "recording") { recorder.stop(); return; }
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      showMsg($("#rec-btn").closest(".panel"), "error", "Recording is not supported in this browser. Upload a file instead."); return;
    }
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch { showMsg($("#rec-btn").closest(".panel"), "error", "Microphone permission was denied. Allow microphone access or upload a file."); return; }
    clearMsg($("#rec-btn").closest(".panel"));
    recChunks = [];
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = (ev) => ev.data.size && recChunks.push(ev.data);
    recorder.onstop = onRecStop;
    recorder.start();
    recStart = Date.now();
    $("#rec-btn").setAttribute("aria-pressed", "true");
    $("#rec-label").textContent = "Stop recording · থামান";
    announce("Recording started.");
    recTimer = setInterval(() => {
      const ms = Date.now() - recStart;
      $("#rec-time").textContent = fmt(ms);
      if (ms >= MAX_REC_MS) recorder.stop();
    }, 250);
    startLevel(stream);
  });

  function fmt(ms) { const s = Math.floor(ms / 1000); return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; }

  function startLevel(s) {
    try {
      const ctx = new AudioContext(); const an = ctx.createAnalyser(); an.fftSize = 256;
      ctx.createMediaStreamSource(s).connect(an);
      const buf = new Uint8Array(an.frequencyBinCount);
      const tick = () => {
        an.getByteTimeDomainData(buf);
        let peak = 0; for (const v of buf) peak = Math.max(peak, Math.abs(v - 128));
        $("#rec-level").style.width = `${Math.min(100, peak * 1.6)}%`;
        levelRAF = requestAnimationFrame(tick);
      };
      tick();
      startLevel.ctx = ctx;
    } catch { /* level meter is decorative */ }
  }

  async function onRecStop() {
    clearInterval(recTimer); cancelAnimationFrame(levelRAF);
    startLevel.ctx?.close();
    stream?.getTracks().forEach((t) => t.stop());
    $("#rec-level").style.width = "0";
    $("#rec-btn").setAttribute("aria-pressed", "false");
    $("#rec-label").textContent = "Record again · আবার রেকর্ড";
    const raw = new Blob(recChunks, { type: recorder.mimeType || "audio/webm" });
    try { audioBlob = await toWav(raw); }   // WAV is universally accepted by Gemini
    catch { audioBlob = raw; }
    setPreview(audioBlob);
    announce(`Recording stopped. ${$("#rec-time").textContent} recorded.`);
  }

  $("#audio-file").addEventListener("change", (e) => {
    const f = e.target.files[0];
    const panel = e.target.closest(".panel");
    if (!f) return;
    if (f.size > 10 * 1024 * 1024) { showMsg(panel, "error", "File is larger than 10 MB."); e.target.value = ""; return; }
    if (!f.type.startsWith("audio/")) { showMsg(panel, "error", "Please choose an audio file."); e.target.value = ""; return; }
    clearMsg(panel);
    audioBlob = f; setPreview(f);
    announce("Audio file loaded.");
  });

  function setPreview(blob) {
    const a = $("#audio-preview");
    if (a.src) URL.revokeObjectURL(a.src);
    a.src = URL.createObjectURL(blob); a.hidden = false;
    updateSttButton();
  }

  // Decode any recorded format and re-encode as 16 kHz mono 16-bit WAV.
  async function toWav(blob) {
    const ctx = new AudioContext();
    const decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
    ctx.close();
    const rate = 16000;
    const off = new OfflineAudioContext(1, Math.ceil(decoded.duration * rate), rate);
    const src = off.createBufferSource(); src.buffer = decoded; src.connect(off.destination); src.start();
    const pcm = (await off.startRendering()).getChannelData(0);
    const buf = new ArrayBuffer(44 + pcm.length * 2); const v = new DataView(buf);
    const w = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
    w(0, "RIFF"); v.setUint32(4, 36 + pcm.length * 2, true); w(8, "WAVE"); w(12, "fmt ");
    v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
    w(36, "data"); v.setUint32(40, pcm.length * 2, true);
    for (let i = 0; i < pcm.length; i++) { const s = Math.max(-1, Math.min(1, pcm[i])); v.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true); }
    return new Blob([buf], { type: "audio/wav" });
  }

  $("#stt-run").addEventListener("click", (e) => withBusy(e.currentTarget, async () => {
    const panel = $("#stt-out").closest(".panel");
    clearMsg(panel);
    if (!cloudConsent) { showMsg(panel, "error", "Please tick the consent box to send audio to Gemini."); return; }
    const fd = new FormData();
    const ext = (audioBlob.type.split("/")[1] || "wav").split(";")[0];
    fd.append("audio", audioBlob, audioBlob.name || `clip.${ext}`);
    fd.append("consent", "true");
    fd.append("language", $("#stt-lang").value);
    fd.append("normalize", $("#stt-normalize").checked ? "true" : "false");
    announce("Transcribing, please wait.");
    try {
      const r = await api("/api/transcribe", { method: "POST", body: fd });
      $("#stt-out").value = r.transcript;
      $("#stt-meta").textContent = `Language: ${langName(r.language)} · ${r.model} · ${(r.latency_ms / 1000).toFixed(1)} s`;
      if (r.uncertain.length) showMsg(panel, "warn", `Some words were unclear: ${r.uncertain.join(", ")}. Marked as [unclear].`);
      if (!r.transcript) showMsg(panel, "warn", "No speech was detected in this clip.");
      $("#stt-norm-wrap").hidden = !r.normalized;
      $("#stt-norm").value = r.normalized || "";
      announce("Transcription ready. " + r.transcript);
      if (prefs.autoread) speak(r.transcript);
    } catch (err) { showMsg(panel, "error", err.message); }
  }));

  // ------------------------------------------------------------------ MODULE 02: text to speech
  const PHRASES = ["আমার সাহায্য প্রয়োজন।", "আমি ভালো আছি।", "আপনি কি আমাকে সাহায্য করতে পারবেন?", "একটু অপেক্ষা করুন।",
    "আমি কথা বলতে পারি না।", "আমাকে বুঝতে পারছেন?", "ধন্যবাদ।", "দয়া করে লিখে জানান।"];
  PHRASES.forEach((p) => {
    const b = el("button", "btn", p);
    b.addEventListener("click", () => {
      $("#tts-text").value = p;
      const r = speak(p, "bn");
      if (typeof r === "string") showMsg($("#tts-text").closest(".panel"), "warn", r);
    });
    $("#phrases").appendChild(b);
  });
  $("#tts-rate").addEventListener("input", (e) => { $("#tts-rate-val").textContent = `${(+e.target.value).toFixed(1)}×`; });
  $("#tts-speak").addEventListener("click", () => {
    const panel = $("#tts-text").closest(".panel"); clearMsg(panel);
    const r = speak($("#tts-text").value, $("#tts-lang").value);
    if (typeof r === "string") showMsg(panel, "warn", r);
  });
  $("#tts-pause").addEventListener("click", () => { synth?.pause(); announce("Paused."); });
  $("#tts-resume").addEventListener("click", () => { synth?.resume(); announce("Resumed."); });
  $("#tts-stop").addEventListener("click", () => { synth?.cancel(); announce("Stopped."); });

  $("#tts-cloud").addEventListener("click", (e) => withBusy(e.currentTarget, async () => {
    const box = $(".cloud-voice"); clearMsg(box);
    const text = $("#tts-text").value.trim();
    if (!text) { showMsg(box, "error", "Type a message first."); return; }
    if (!cloudConsent) { showMsg(box, "error", "Tick the consent box to use the cloud voice."); return; }
    try {
      const res = await api("/api/tts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, consent: true }) });
      const blob = await res.blob();
      const a = $("#tts-audio");
      if (a.src) URL.revokeObjectURL(a.src);
      a.src = URL.createObjectURL(blob); a.hidden = false; a.playbackRate = +$("#tts-rate").value;
      a.play().catch(() => {});
      announce("Cloud voice ready.");
    } catch (err) { showMsg(box, "error", err.message); }
  }));

  // ------------------------------------------------------------------ MODULE 03: smart SMS
  const SAMPLES = {
    telecom: "Your 5GB internet package has been activated for BDT 149 with a validity of 7 days. Auto-renewal is enabled.",
    emergency: "Due to continuous heavy rainfall and rising water levels, residents of Ward 5 are instructed to evacuate to the designated cyclone shelter before 6 PM. Avoid the flooded main road.",
  };
  $$("[data-sample]").forEach((b) => b.addEventListener("click", () => {
    $("#sms-in").value = SAMPLES[b.dataset.sample];
    $(`input[name="sms-mode"][value="${b.dataset.sample === "emergency" ? "emergency" : "general"}"]`).checked = true;
    $("#sms-in").focus();
  }));

  const FIELD_LABELS = {
    main_message: "Main message · মূল কথা", charges: "Charges · খরচ", validity: "Validity · মেয়াদ",
    conditions: "Conditions · শর্ত", action: "Action · করণীয়", event: "What happened · ঘটনা",
    area: "Area · এলাকা", deadline: "Deadline · সময়সীমা", warnings: "Warnings · সতর্কতা",
  };

  function renderFields(dl, fields) {
    dl.replaceChildren();
    Object.entries(fields).forEach(([k, v]) => {
      if (k === "urgency") return;
      dl.appendChild(el("dt", "", FIELD_LABELS[k] || k));
      const dd = el("dd", v === "Not provided" ? "np" : "", v);
      dd.lang = detectLang(v);
      dl.appendChild(dd);
    });
  }

  function renderChart(container, m) {
    container.replaceChildren();
    const max = Math.max(m.original_bytes, m.output_bytes, 1);
    [["Original", m.original_bytes, "orig"], ["Simplified", m.output_bytes, "new"]].forEach(([name, val, cls]) => {
      const row = el("div", "bar-row");
      row.appendChild(el("span", "", name));
      const bar = el("div", "bar"); const fill = el("span", cls); fill.style.width = `${(val / max) * 100}%`;
      bar.appendChild(fill); row.appendChild(bar);
      row.appendChild(el("span", "", `${val} bytes`));
      container.appendChild(row);
    });
    container.setAttribute("aria-label", `Original ${m.original_bytes} bytes, simplified ${m.output_bytes} bytes, ${m.reduction_percent}% change.`);
  }

  function renderMetrics(dl, m) {
    const rows = [
      [m.label, `${m.reduction_percent > 0 ? "−" : "+"}${Math.abs(m.reduction_percent)}%`],
      ["Bytes saved", `${m.bytes_saved}`],
      ["Characters", `${m.original_chars} → ${m.output_chars}`],
      ["Languages", `${langName(m.original_language)} → ${langName(m.output_language)}`],
    ];
    dl.replaceChildren();
    rows.forEach(([k, v]) => { dl.appendChild(el("dt", "", k)); dl.appendChild(el("dd", "", v)); });
  }

  function renderFactCheck(box, fc) {
    clearMsg(box);
    if (!fc.numbers_in_original.length) return;
    if (fc.ok) { showMsg(box, "ok", `All numbers kept: ${fc.numbers_in_original.join(", ")}`); return; }
    const parts = [];
    if (fc.missing_numbers.length) parts.push(`missing from output: ${fc.missing_numbers.join(", ")}`);
    if (fc.unexpected_numbers.length) parts.push(`not in original: ${fc.unexpected_numbers.join(", ")}`);
    showMsg(box, "warn", `Numbers ${parts.join("; ")}. Please review before sharing.`);
  }

  function renderQuality(box, issues) {
    if (!issues || !issues.length) return;
    const a = el("div", "alert warn");
    a.dataset.msg = "1"; a.setAttribute("role", "status");
    a.appendChild(el("span", "", "The local model's answer may contain mistakes. Please review: "));
    const ul = el("ul"); issues.forEach((i) => ul.appendChild(el("li", "", i))); a.appendChild(ul);
    box.appendChild(a);
  }

  $("#sms-run").addEventListener("click", (e) => withBusy(e.currentTarget, async () => {
    const panel = $("#sms-in").closest(".panel"); clearMsg(panel);
    const message = $("#sms-in").value.trim();
    if (!message) { showMsg(panel, "error", "Paste or type a message first."); return; }
    const mode = $('input[name="sms-mode"]:checked').value;
    announce("Simplifying on this computer. Please wait.");
    try {
      const r = await postJSON("/api/simplify", { message, mode, output_language: $("#sms-lang").value });
      $("#sms-result").hidden = false;
      $("#sms-orig").textContent = message;
      $("#sms-out").value = r.output;
      const urg = $("#sms-urgency"); urg.replaceChildren();
      if (r.fields.urgency) urg.appendChild(el("span", `urg ${r.fields.urgency}`, r.fields.urgency));
      renderFields($("#sms-fields"), r.fields);
      renderFactCheck($("#sms-check"), r.fact_check);
      renderQuality($("#sms-check"), r.quality_issues);
      renderChart($("#sms-chart"), r.metrics);
      renderMetrics($("#sms-metrics"), r.metrics);
      $("#sms-metric-note").textContent = `${r.metrics.note || "Same language: a fair semantic-compression comparison."} Processed locally by ${r.model} in ${(r.latency_ms / 1000).toFixed(1)} s.`;
      announce(`Simplified. ${r.fields.urgency ? r.fields.urgency + ". " : ""}${r.output}`);
      if (prefs.autoread) speak(r.output);
      $("#sms-result").scrollIntoView({ behavior: prefs.motion ? "auto" : "smooth", block: "start" });
    } catch (err) { showMsg(panel, "error", err.message); }
  }));

  // ------------------------------------------------------------------ MODULE 04: translate
  $$('input[name="tr-engine"]').forEach((r) => r.addEventListener("change", () => {
    $("#tr-consent").hidden = $('input[name="tr-engine"]:checked').value !== "cloud";
  }));
  $("#tr-run").addEventListener("click", (e) => withBusy(e.currentTarget, async () => {
    const panel = $("#tr-out").closest(".panel"); clearMsg(panel);
    const text = $("#tr-in").value.trim();
    if (!text) { showMsg(panel, "error", "Type English text first."); return; }
    const engine = $('input[name="tr-engine"]:checked').value;
    if (engine === "cloud" && !cloudConsent) { showMsg(panel, "error", "Tick the consent box to use cloud translation, or switch to Private mode."); return; }
    announce("Translating, please wait.");
    try {
      const r = await postJSON("/api/translate", { text, engine, style: $('input[name="tr-style"]:checked').value, consent: cloudConsent });
      $("#tr-out").value = r.translation;
      $("#tr-meta").textContent = `${engine === "local" ? "🔒 Private · local Gemma" : "☁ Cloud · Gemini"} · ${r.style} · ${(r.latency_ms / 1000).toFixed(1)} s`;
      if (!r.fact_check.ok && r.fact_check.numbers_in_original.length) renderFactCheck(panel, r.fact_check);
      renderQuality(panel, r.quality_issues);
      announce("Translation ready. " + r.translation);
      if (prefs.autoread) speak(r.translation, "bn");
    } catch (err) { showMsg(panel, "error", err.message); }
  }));

  // ------------------------------------------------------------------ adaptive engine
  const STEP_NAMES = { translate: "Translate", speak: "Speak" };
  $("#adapt-run").addEventListener("click", (e) => withBusy(e.currentTarget, async () => {
    const out = $("#adapt-out"); const panel = out.closest(".panel"); clearMsg(panel);
    const text = $("#adapt-input").value.trim();
    if (!text) { showMsg(panel, "error", "Paste a message first."); return; }
    const goal = $('input[name="goal"]:checked').value;
    announce("Adapting your message. Please wait.");
    try {
      if (hosted && !cloudConsent) { showMsg(panel, "error", "Tick a cloud consent box first (in Speak to Text or Translate): the hosted demo uses Gemini."); return; }
      const r = await postJSON("/api/adapt", { text, goal, engine: hosted ? "cloud" : "local", consent: cloudConsent });
      out.hidden = false; out.replaceChildren();
      const steps = el("ol", "steps"); steps.setAttribute("aria-label", "Steps the engine ran");
      steps.appendChild(el("li", "", `Input (${langName(r.metrics.original_language)})`));
      r.steps.forEach((s) => steps.appendChild(el("li", "", `${STEP_NAMES[s.step] || s.step}`)));
      if (!r.steps.length) steps.appendChild(el("li", "", "Already in the right form"));
      out.appendChild(steps);
      if (r.fields?.urgency) out.appendChild(el("span", `urg ${r.fields.urgency}`, r.fields.urgency));
      const p = el("p", "out-text", r.output); p.lang = r.output_language; out.appendChild(p);
      const m = r.metrics;
      out.appendChild(el("p", "muted small", `${m.label}: ${m.original_bytes} → ${m.output_bytes} bytes (${m.reduction_percent}% ${m.reduction_percent >= 0 ? "smaller" : "larger"}). Local processing, ${(r.latency_ms / 1000).toFixed(1)} s.`));
      if (r.fact_check && !r.fact_check.ok) renderFactCheck(out, r.fact_check);
      renderQuality(out, r.quality_issues);
      const acts = el("div", "actions"); acts.dataset.source = "adapt-hidden";
      let hidden = $("#adapt-hidden");
      if (!hidden) { hidden = el("textarea"); hidden.id = "adapt-hidden"; hidden.hidden = true; document.body.appendChild(hidden); }
      hidden.value = r.output;
      [["copy", "Copy · কপি"], ["speak", "Read aloud · শুনুন"]].forEach(([a, t]) => { const b = el("button", "btn", t); b.dataset.act = a; acts.appendChild(b); });
      const toTts = el("button", "btn", "→ Voice"); toTts.dataset.act = "send"; toTts.dataset.to = "tts"; acts.appendChild(toTts);
      out.appendChild(acts);
      announce("Done. " + r.output);
      if (r.speak) {
        const s = speak(r.output, r.output_language);
        if (typeof s === "string") showMsg(out, "warn", s);
      }
    } catch (err) { showMsg(panel, "error", err.message); }
  }));

  // ------------------------------------------------------------------ boot
  applyPrefs();
  syncConsent();
  go(location.hash.slice(1) || "home", { focus: false });
  health();
  setInterval(health, 30000);
})();
