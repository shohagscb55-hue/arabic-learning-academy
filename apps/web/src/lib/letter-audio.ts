"use client";

/**
 * Instant letter sounds for the typing page. Every file is downloaded and decoded once (Web Audio API), so a
 * key press plays from memory without any network request. Sounds never overlap: "interrupt" stops the
 * previous one (keeps up with fast typing), "queue" plays up to `maxQueue` in order.
 */
export type PlayMode = "interrupt" | "queue";

export class LetterAudio {
  private ctx: AudioContext | null = null;
  private gain: GainNode | null = null;
  private buffers = new Map<string, AudioBuffer>();
  private loading = new Map<string, Promise<AudioBuffer | null>>();
  private current: AudioBufferSourceNode | null = null;
  private queue: string[] = [];
  mode: PlayMode = "interrupt";
  maxQueue = 3;
  private volume = 0.9;

  private context(): AudioContext | null {
    if (typeof window === "undefined" || !("AudioContext" in window)) return null;
    if (!this.ctx) {
      this.ctx = new AudioContext();
      this.gain = this.ctx.createGain();
      this.gain.gain.value = this.volume;
      this.gain.connect(this.ctx.destination);
    }
    return this.ctx;
  }

  setMode(mode: PlayMode) {
    this.mode = mode;
    if (mode === "interrupt") this.queue = [];
  }

  setVolume(v: number) {
    this.volume = Math.min(1, Math.max(0, v));
    if (this.gain) this.gain.gain.value = this.volume;
  }

  /** Download + decode (once per URL). Failures resolve to null: typing must keep working without sound. */
  load(url: string): Promise<AudioBuffer | null> {
    const ready = this.buffers.get(url);
    if (ready) return Promise.resolve(ready);
    const pending = this.loading.get(url);
    if (pending) return pending;
    const ctx = this.context();
    if (!ctx) return Promise.resolve(null);
    const p = fetch(url)
      .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(String(r.status)))))
      .then((data) => ctx.decodeAudioData(data))
      .then((buf) => {
        this.buffers.set(url, buf);
        return buf;
      })
      .catch(() => null)
      .finally(() => this.loading.delete(url));
    this.loading.set(url, p);
    return p;
  }

  preload(urls: string[]) {
    return Promise.all(urls.map((u) => this.load(u)));
  }

  isLoaded(url: string) {
    return this.buffers.has(url);
  }

  /** Browsers start audio only after a user gesture: call from the first key press / click. */
  unlock() {
    const ctx = this.context();
    if (ctx?.state === "suspended") void ctx.resume();
  }

  stop() {
    this.queue = [];
    try {
      this.current?.stop();
    } catch {
      /* already stopped */
    }
    this.current = null;
  }

  play(url: string) {
    if (this.mode === "interrupt") {
      this.stop();
      this.start(url);
      return;
    }
    if (!this.current) this.start(url);
    else if (this.queue.length < this.maxQueue) this.queue.push(url);
  }

  /** Download if needed, then play (for word audio that is not preloaded). False when it cannot be played. */
  async playWhenReady(url: string): Promise<boolean> {
    const buf = await this.load(url);
    if (!buf) return false;
    this.play(url);
    return true;
  }

  private start(url: string) {
    const ctx = this.context();
    const buf = this.buffers.get(url);
    if (!ctx || !this.gain) return;
    if (!buf) {
      void this.load(url); // not ready yet: skip this one, it will be there next time
      this.next();
      return;
    }
    this.unlock();
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.connect(this.gain);
    src.onended = () => {
      if (this.current === src) {
        this.current = null;
        this.next();
      }
    };
    this.current = src;
    src.start();
  }

  private next() {
    const url = this.queue.shift();
    if (url) this.start(url);
  }
}
