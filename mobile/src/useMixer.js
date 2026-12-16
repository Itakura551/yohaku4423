import * as React from 'react';
import { createTrack, initAudio, unlockAudio } from './audio/engine';
import { DEFAULT_VOLUME, SOUND_BY_ID } from './sounds';

/**
 * サウンドミキサーの状態と再生を管理するフック。
 *
 * - mix: { [soundId]: volume(0..1) } 鳴らしているサウンドとその音量
 * - playing: 全体の再生状態（背景映像もこれに合わせる）
 * - master: タイマー終了時のフェードアウト用の全体音量（内部用）
 */
export function useMixer() {
  const tracks = React.useRef({}); // id -> track
  const running = React.useRef(new Set()); // 実際に再生中の id
  const master = React.useRef(1);
  const fadeTimer = React.useRef(null);
  const lastVolumes = React.useRef({}); // 一度オフにした音を戻したときの音量

  const [mix, setMix] = React.useState({});
  const [playing, setPlaying] = React.useState(true);
  const mixRef = React.useRef(mix);
  mixRef.current = mix;

  React.useEffect(() => {
    initAudio();
    return () => {
      clearInterval(fadeTimer.current);
      Object.values(tracks.current).forEach((t) => t.remove());
      tracks.current = {};
      running.current.clear();
    };
  }, []);

  const getTrack = (id) => {
    if (!tracks.current[id]) tracks.current[id] = createTrack(SOUND_BY_ID[id].source);
    return tracks.current[id];
  };

  // 状態 (mix, playing) を実際のプレイヤーに反映する
  React.useEffect(() => {
    const ids = new Set([...Object.keys(tracks.current), ...Object.keys(mix)]);
    ids.forEach((id) => {
      const vol = mix[id];
      const shouldPlay = playing && vol != null;
      if (shouldPlay) {
        const t = getTrack(id);
        t.setVolume(vol * master.current);
        if (!running.current.has(id)) {
          t.play();
          running.current.add(id);
        }
      } else if (running.current.has(id)) {
        running.current.delete(id);
        const t = tracks.current[id];
        // ブツッと切れないよう、音量を下げてから止める
        t.setVolume(0);
        setTimeout(() => {
          if (!running.current.has(id)) t.pause();
        }, 180);
      }
    });
  }, [mix, playing]);

  const cancelFade = () => {
    clearInterval(fadeTimer.current);
    fadeTimer.current = null;
    if (master.current !== 1) {
      master.current = 1;
      running.current.forEach((id) => tracks.current[id]?.setVolume((mixRef.current[id] ?? 0) * master.current));
    }
  };

  const toggle = React.useCallback((id) => {
    unlockAudio();
    cancelFade();
    setMix((m) => {
      const next = { ...m };
      if (next[id] != null) {
        lastVolumes.current[id] = next[id];
        delete next[id];
      } else {
        next[id] = lastVolumes.current[id] ?? DEFAULT_VOLUME;
      }
      return next;
    });
    setPlaying(true);
  }, []);

  const setVolume = React.useCallback((id, v) => {
    setMix((m) => (m[id] == null ? m : { ...m, [id]: Math.max(0, Math.min(1, v)) }));
  }, []);

  const applyMix = React.useCallback((m) => {
    unlockAudio();
    cancelFade();
    setMix({ ...m });
    setPlaying(true);
  }, []);

  const stopAll = React.useCallback(() => {
    cancelFade();
    setMix((m) => {
      Object.assign(lastVolumes.current, m);
      return {};
    });
  }, []);

  const togglePlay = React.useCallback(() => {
    unlockAudio();
    cancelFade();
    setPlaying((p) => !p);
  }, []);

  const play = React.useCallback(() => {
    unlockAudio();
    cancelFade();
    setPlaying(true);
  }, []);

  /** 全体の音量を ms かけて 0 にし、再生を止める（タイマー終了時）。 */
  const fadeOutAndPause = React.useCallback(
    (ms) =>
      new Promise((resolve) => {
        clearInterval(fadeTimer.current);
        const from = master.current;
        const steps = Math.max(1, Math.round(ms / 100));
        let i = 0;
        fadeTimer.current = setInterval(() => {
          i += 1;
          // 耳には後半の変化が目立つので、少しカーブをつける
          const k = i / steps;
          master.current = from * (1 - k) * (1 - k * 0.5);
          running.current.forEach((id) => tracks.current[id]?.setVolume((mixRef.current[id] ?? 0) * master.current));
          if (i >= steps) {
            clearInterval(fadeTimer.current);
            fadeTimer.current = null;
            setPlaying(false);
            // 止めたあとで全体音量を戻す（次に再生したとき元の音量になるように）
            setTimeout(() => {
              master.current = 1;
            }, 250);
            resolve();
          }
        }, 100);
      }),
    []
  );

  return {
    mix,
    playing,
    activeCount: Object.keys(mix).length,
    toggle,
    setVolume,
    applyMix,
    stopAll,
    togglePlay,
    play,
    fadeOutAndPause,
  };
}
