// ネイティブ（iOS / Android）用の音声エンジン。expo-audio を使う。
// Web では同名の engine.web.js が使われる。
import { createAudioPlayer, setAudioModeAsync } from 'expo-audio';

export function initAudio() {
  // マナーモードでも鳴らす・バックグラウンドでも鳴り続ける（睡眠タイマー用）・
  // 他アプリの音楽とも同時に鳴らせる
  setAudioModeAsync({
    playsInSilentMode: true,
    shouldPlayInBackground: true,
    interruptionMode: 'mixWithOthers',
  }).catch(() => {});
}

// Web では「タップした瞬間」に音声を解禁する必要がある。ネイティブでは不要。
export function unlockAudio() {}

/** 効果音を 1 回だけ鳴らす（タイマー終了のお知らせなど）。 */
export function playOneShot(source, volume = 1, durationMs = 8000) {
  const player = createAudioPlayer(source);
  player.volume = volume;
  player.play();
  setTimeout(() => {
    try {
      player.remove();
    } catch (e) {
      // already released
    }
  }, durationMs);
}

export function createTrack(source) {
  const player = createAudioPlayer(source);
  player.loop = true;
  player.volume = 0;
  return {
    play() {
      player.play();
    },
    pause() {
      player.pause();
    },
    setVolume(v) {
      player.volume = v;
    },
    remove() {
      try {
        player.remove();
      } catch (e) {
        // already released
      }
    },
  };
}
