import * as React from 'react';
import { AppState } from 'react-native';

// タイマーの種類（タイマーパネルの 4 つのアイコン）
export const TIMER_MODES = [
  {
    id: 'timer',
    label: 'タイマー',
    icon: 'timer-outline',
    durations: [5, 10, 15, 30, 45, 60],
    defaultMin: 30,
    hint: '時間になると、サウンドがゆっくり消えて止まります',
  },
  {
    id: 'focus',
    label: '集中',
    icon: 'book-outline',
    durations: [15, 25, 50, 90],
    defaultMin: 25,
    hint: '作業・読書用。終わると風鈴でお知らせします',
  },
  {
    id: 'sleep',
    label: 'おやすみ',
    icon: 'moon-outline',
    durations: [15, 30, 45, 60, 90],
    defaultMin: 30,
    hint: '時間になると、1 分かけて静かに音が消えていきます',
  },
  {
    id: 'alarm',
    label: 'アラーム',
    icon: 'alarm-outline',
    durations: [15, 20, 30, 60, 90],
    defaultMin: 20,
    hint: '仮眠用。時間になると鳥の声と風鈴で起こします（アプリは開いたままで）',
  },
];

export const MODE_BY_ID = Object.fromEntries(TIMER_MODES.map((m) => [m.id, m]));

export function formatTime(totalSec) {
  const s = Math.max(0, Math.round(totalSec));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  const pad = (n) => String(n).padStart(2, '0');
  return h > 0 ? `${h}:${pad(m)}:${pad(sec)}` : `${pad(m)}:${pad(sec)}`;
}

/**
 * カウントダウンタイマー。終了時刻（endAt）を基準に残りを計算するので、
 * アプリが裏に回って戻ってきてもずれない。
 */
export function useTimer(onFinish) {
  const [modeId, setModeId] = React.useState('timer');
  const [durationSec, setDurationSec] = React.useState(MODE_BY_ID.timer.defaultMin * 60);
  const [endAt, setEndAt] = React.useState(null); // 動作中のみ
  const [pausedLeft, setPausedLeft] = React.useState(null); // 一時停止中のみ
  const [now, setNow] = React.useState(() => Date.now());

  const onFinishRef = React.useRef(onFinish);
  onFinishRef.current = onFinish;
  const modeRef = React.useRef(modeId);
  modeRef.current = modeId;

  React.useEffect(() => {
    if (!endAt) return undefined;
    const iv = setInterval(() => setNow(Date.now()), 250);
    const sub = AppState.addEventListener('change', (s) => {
      if (s === 'active') setNow(Date.now());
    });
    return () => {
      clearInterval(iv);
      sub.remove();
    };
  }, [endAt]);

  React.useEffect(() => {
    if (endAt && now >= endAt) {
      setEndAt(null);
      setPausedLeft(null);
      onFinishRef.current?.(modeRef.current);
    }
  }, [now, endAt]);

  const status = endAt ? 'running' : pausedLeft != null ? 'paused' : 'idle';
  const remaining = endAt ? Math.max(0, Math.ceil((endAt - now) / 1000)) : pausedLeft ?? durationSec;

  const start = React.useCallback(() => {
    const t = Date.now();
    setNow(t);
    setEndAt(t + (pausedLeft ?? durationSec) * 1000);
    setPausedLeft(null);
  }, [pausedLeft, durationSec]);

  const pause = React.useCallback(() => {
    if (!endAt) return;
    setPausedLeft(Math.max(0, Math.ceil((endAt - Date.now()) / 1000)));
    setEndAt(null);
  }, [endAt]);

  const reset = React.useCallback(() => {
    setEndAt(null);
    setPausedLeft(null);
  }, []);

  const selectMode = React.useCallback((id) => {
    setModeId(id);
    setEndAt(null);
    setPausedLeft(null);
    setDurationSec(MODE_BY_ID[id].defaultMin * 60);
  }, []);

  const selectDuration = React.useCallback((min) => {
    setEndAt(null);
    setPausedLeft(null);
    setDurationSec(min * 60);
  }, []);

  return {
    mode: MODE_BY_ID[modeId],
    durationSec,
    remaining,
    status,
    start,
    pause,
    reset,
    selectMode,
    selectDuration,
  };
}
