/**
 * Typing sounds. One audio player per letter file is made once and reused, so a key press does not wait for the
 * network after the first time. Sounds never overlap: a new one stops the previous one (keeps up with fast typing).
 * Any failure is ignored: typing must work without sound.
 */
import { createAudioPlayer, type AudioPlayer } from "expo-audio";

import { absoluteUrl } from "./config";

const players = new Map<string, AudioPlayer>();
let playing: AudioPlayer | null = null;
const MAX_PLAYERS = 64;

function player(path: string): AudioPlayer | null {
  let p = players.get(path);
  if (!p) {
    if (players.size >= MAX_PLAYERS) return null;
    try {
      p = createAudioPlayer(absoluteUrl(path));
    } catch {
      return null;
    }
    players.set(path, p);
  }
  return p;
}

/** Make the players (and start loading the files) before the first key press. */
export function preloadSounds(paths: (string | null | undefined)[]) {
  for (const path of paths) if (path) player(path);
}

export function playSound(path: string | null | undefined) {
  if (!path) return;
  try {
    const p = player(path);
    if (!p) return;
    if (playing && playing !== p) playing.pause();
    void p.seekTo(0);
    p.play();
    playing = p;
  } catch {
    /* no sound, typing goes on */
  }
}

export function stopSounds() {
  try {
    playing?.pause();
  } catch {
    /* already released */
  }
  playing = null;
}

/** Free every player (when the typing screens close). */
export function releaseSounds() {
  stopSounds();
  for (const p of players.values()) {
    try {
      p.remove();
    } catch {
      /* ignore */
    }
  }
  players.clear();
}
