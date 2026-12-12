/**
 * HK Speed Sentinel — Lively Female Neural Co-Driver Voice Engine
 * Uses Microsoft Neural TTS via /api/tts (en-US-AvaNeural & zh-HK-HiuGaaiNeural)
 * for warm, energetic, non-robotic female voice alerts + Web Audio radar chimes!
 */
class LivelyFemaleVoiceEngine {
  constructor() {
    this.lang = localStorage.getItem("sentinel_lang") || "en"; // "en" | "zh-HK"
    this.muted = false;
    this.audioCtx = null;
    this.currentAudio = null;
    this.currentObjectUrl = null;
  }

  _ensureAudioCtx() {
    if (!this.audioCtx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (Ctx) this.audioCtx = new Ctx();
    }
    if (this.audioCtx && this.audioCtx.state === "suspended") {
      this.audioCtx.resume().catch(() => {});
    }
    return this.audioCtx;
  }

  setLang(lang) {
    this.lang = lang;
    localStorage.setItem("sentinel_lang", lang);
  }

  setMuted(muted) {
    this.muted = muted;
    if (muted) this.stopSpeaking();
  }

  stopSpeaking() {
    if (this.currentAudio) {
      this.currentAudio.pause();
      this.currentAudio = null;
    }
    if (this.currentObjectUrl) {
      URL.revokeObjectURL(this.currentObjectUrl);
      this.currentObjectUrl = null;
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  }

  /**
   * Bright, lively dual-tone alert chime for Early Warning (~950m)
   */
  playEarlyWarningChime() {
    if (this.muted) return;
    const ctx = this._ensureAudioCtx();
    if (!ctx) return;
    const now = ctx.currentTime;

    const tones = [
      { freq: 880, start: 0.0, dur: 0.13 },
      { freq: 1318.5, start: 0.15, dur: 0.19 },
    ];
    tones.forEach(({ freq, start, dur }) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(freq, now + start);
      gain.gain.setValueAtTime(0.001, now + start);
      gain.gain.exponentialRampToValueAtTime(0.28, now + start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.001, now + start + dur);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + start);
      osc.stop(now + start + dur + 0.02);
    });
  }

  /**
   * Urgent triple-pulse warning chime for Close Proximity (~380m)
   */
  playUrgentWarningChime() {
    if (this.muted) return;
    const ctx = this._ensureAudioCtx();
    if (!ctx) return;
    const now = ctx.currentTime;

    [0.0, 0.15, 0.3].forEach((offset, idx) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sawtooth";
      osc.frequency.setValueAtTime(idx === 2 ? 1396.9 : 1046.5, now + offset);
      gain.gain.setValueAtTime(0.001, now + offset);
      gain.gain.exponentialRampToValueAtTime(0.22, now + offset + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.001, now + offset + 0.12);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + offset);
      osc.stop(now + offset + 0.14);
    });
  }

  _fallbackBrowserSpeak(text, useLang, urgent) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = useLang === "zh-HK" ? "zh-HK" : "en-US";
    const voices = window.speechSynthesis.getVoices() || [];
    const female =
      useLang === "zh-HK"
        ? voices.find((v) => /sinji|hiugaai|zh-hk/i.test(`${v.name} ${v.lang}`))
        : voices.find((v) => /samantha|ava|karen|serena|victoria|female/i.test(v.name));
    if (female) utter.voice = female;
    utter.rate = urgent ? 1.15 : 1.08;
    utter.pitch = 1.15;
    window.speechSynthesis.speak(utter);
  }

  async speak(text, { urgent = false, langOverride = null } = {}) {
    if (this.muted) return;
    const useLang = langOverride || this.lang;
    this.stopSpeaking();

    try {
      const resp = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, lang: useLang, urgent }),
      });
      if (!resp.ok) throw new Error(`TTS HTTP ${resp.status}`);
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      this.currentObjectUrl = url;
      const audio = new Audio(url);
      this.currentAudio = audio;
      audio.onended = () => {
        if (this.currentObjectUrl === url) {
          URL.revokeObjectURL(url);
          this.currentObjectUrl = null;
        }
      };
      await audio.play();
    } catch (err) {
      // Offline fallback
      this._fallbackBrowserSpeak(text, useLang, urgent);
    }
  }

  announceEarlyTempCamera(cam, distM) {
    this.playEarlyWarningChime();
    const rounded = Math.max(50, Math.round(distM / 50) * 50);

    setTimeout(() => {
      if (this.lang === "zh-HK") {
        const road = cam.road_zh || cam.road_en;
        const dir = cam.direction_zh || "";
        const mark = cam.landmark_zh || "";
        const limit = cam.speed_limit_kmh ? `限速${cam.speed_limit_kmh}㗎，` : "";
        this.speak(`喂！小心呀！前面${rounded}米，${road}${dir}${mark}有警方流動快相呀！${limit}快啲收一收油先啦！`);
      } else {
        const road = cam.road_en || cam.road_zh;
        const dir = cam.direction_en ? `, ${cam.direction_en}` : "";
        const mark = cam.landmark_en ? `, ${cam.landmark_en}` : "";
        const limit = cam.speed_limit_kmh ? ` Limit is ${cam.speed_limit_kmh}!` : "";
        this.speak(
          `Hey! Heads up! Police speed trap just ahead in ${rounded} meters on ${road}${dir}${mark}!${limit} Ease off the gas!`
        );
      }
    }, 340);
  }

  announceUrgentTempCamera(cam, distM) {
    this.playUrgentWarningChime();
    const rounded = Math.max(50, Math.round(distM / 50) * 50);

    setTimeout(() => {
      if (this.lang === "zh-HK") {
        const limit = cam.speed_limit_kmh ? `限速${cam.speed_limit_kmh}，` : "";
        this.speak(`呀！${rounded}米內就到警方測速位啦！${limit}快啲減速呀！`, { urgent: true });
      } else {
        const limit = cam.speed_limit_kmh ? ` Limit ${cam.speed_limit_kmh}!` : "";
        this.speak(`Whoa, slow down! Speed camera right ahead in ${rounded} meters!${limit}`, {
          urgent: true,
        });
      }
    }, 420);
  }

  announceAllActiveLocations(tempCameras) {
    this.playEarlyWarningChime();
    setTimeout(() => {
      if (!tempCameras.length) {
        if (this.lang === "zh-HK") {
          this.speak("好消息呀！而家未有收到任何臨時警方快相位置，不過都記得小心駕駛呀！");
        } else {
          this.speak("Good news! No sudden police speed cameras reported right now. Have an awesome, safe drive!");
        }
        return;
      }

      if (this.lang === "zh-HK") {
        const items = tempCameras.slice(0, 6).map((c, i) => {
          const road = c.road_zh || c.road_en;
          const dir = c.direction_zh || "";
          const mark = c.landmark_zh || "";
          return `第${i + 1}個，${road}${dir}${mark}`;
        });
        this.speak(`喂！同你報吓而家香港最新嘅${tempCameras.length}個警方流動快相位置呀：${items.join("；")}。揸車記住睇實車速啦！`);
      } else {
        const items = tempCameras.slice(0, 6).map((c, i) => {
          const road = c.road_en || c.road_zh;
          const dir = c.direction_en ? ` ${c.direction_en}` : "";
          const mark = c.landmark_en ? ` ${c.landmark_en}` : "";
          return `Number ${i + 1}, ${road}${dir}${mark}`;
        });
        this.speak(
          `Hey! Here are the ${tempCameras.length} active police speed traps around Hong Kong right now! ${items.join(". ")}. Watch your speed and drive safe!`
        );
      }
    }, 340);
  }

  testVoice() {
    this.playEarlyWarningChime();
    setTimeout(() => {
      if (this.lang === "zh-HK") {
        this.speak("哈囉！我係你嘅女仔領航員呀！前面五百米吐露港公路往九龍方向近科學園有警方快相，記得收油呀！");
      } else {
        this.speak(
          "Hey there! I've got your back on the road! Heads up — police speed camera ahead in 500 meters on Tolo Highway near Science Park. Ease off the gas!"
        );
      }
    }, 340);
  }
}

window.voiceEngine = new LivelyFemaleVoiceEngine();
