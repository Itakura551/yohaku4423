// Web 用の音声エンジン。Web Audio API を使う。
// - iPhone の Safari は <audio> の音量を変えられないため、GainNode で音量を制御する
// - AudioBufferSourceNode の loop で、つなぎ目のないループ再生になる
import { Asset } from 'expo-asset';

let ctx = null;
const buffers = new Map(); // uri -> Promise<AudioBuffer>

function getContext() {
  if (!ctx) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    ctx = new Ctx();
  }
  return ctx;
}

function loadBuffer(uri) {
  if (!buffers.has(uri)) {
    const p = fetch(uri)
      .then((r) => r.arrayBuffer())
      .then((data) => new Promise((resolve, reject) => getContext().decodeAudioData(data, resolve, reject)));
    p.catch(() => buffers.delete(uri));
    buffers.set(uri, p);
  }
  return buffers.get(uri);
}

export function initAudio() {
  // iOS Safari 17+：マナーモードでも鳴らす
  try {
    if (navigator.audioSession) navigator.audioSession.type = 'playback';
  } catch (e) {
    // not supported
  }
}

// ブラウザは「ユーザーのタップ中」にしか音声を開始できないので、
// ボタンの onPress の最初でこれを呼ぶ。
export function unlockAudio() {
  const c = getContext();
  if (c.state !== 'running') c.resume().catch(() => {});
}

/** 効果音を 1 回だけ鳴らす（タイマー終了のお知らせなど）。 */
export function playOneShot(source, volume = 1) {
  const c = getContext();
  loadBuffer(Asset.fromModule(source).uri)
    .then((b) => {
      const node = c.createBufferSource();
      const gain = c.createGain();
      gain.gain.value = volume;
      node.buffer = b;
      node.connect(gain);
      gain.connect(c.destination);
      node.onended = () => {
        node.disconnect();
        gain.disconnect();
      };
      node.start();
    })
    .catch(() => {});
}

export function createTrack(source) {
  const c = getContext();
  const uri = Asset.fromModule(source).uri;
  const gain = c.createGain();
  gain.gain.value = 0;
  gain.connect(c.destination);

  let buffer = null;
  let node = null;
  let playing = false;
  let offset = 0;
  let startedAt = 0;

  const start = () => {
    if (!buffer || !playing || node) return;
    node = c.createBufferSource();
    node.buffer = buffer;
    node.loop = true;
    node.connect(gain);
    node.start(0, offset % buffer.duration);
    startedAt = c.currentTime - offset;
  };

  loadBuffer(uri)
    .then((b) => {
      buffer = b;
      start();
    })
    .catch((e) => console.warn('failed to load sound', uri, e));

  return {
    play() {
      if (c.state !== 'running') c.resume().catch(() => {});
      playing = true;
      start();
    },
    pause() {
      playing = false;
      if (node) {
        offset = (c.currentTime - startedAt) % buffer.duration;
        node.stop();
        node.disconnect();
        node = null;
      }
    },
    setVolume(v) {
      gain.gain.setTargetAtTime(v, c.currentTime, 0.04);
    },
    remove() {
      this.pause();
      gain.disconnect();
    },
  };
}
