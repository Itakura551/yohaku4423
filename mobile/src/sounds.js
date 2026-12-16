// サウンドの一覧。音源は scripts/generate_sounds.py で合成したループ素材。
export const SOUNDS = [
  { id: 'rain', label: '雨', emoji: '🌧️', source: require('../assets/sounds/rain.m4a'), keywords: ['あめ', 'あまおと', '雨音', 'rain'], tags: ['popular', 'calm', 'work'] },
  { id: 'fire', label: '焚き火', emoji: '🔥', source: require('../assets/sounds/fire.m4a'), keywords: ['たきび', '火', 'ひ', 'キャンプ', 'fire', 'campfire'], tags: ['popular', 'calm'] },
  { id: 'waves', label: '波', emoji: '🌊', source: require('../assets/sounds/waves.m4a'), keywords: ['なみ', '海', 'うみ', 'wave', 'ocean', 'sea'], tags: ['popular', 'calm'] },
  { id: 'forest', label: '森の音', emoji: '🌲', source: require('../assets/sounds/forest.m4a'), keywords: ['もり', '川', 'かわ', 'せせらぎ', 'forest', 'stream'], tags: ['popular', 'calm', 'work'] },
  { id: 'wind', label: '風', emoji: '💨', source: require('../assets/sounds/wind.m4a'), keywords: ['かぜ', 'wind'], tags: ['calm'] },
  { id: 'birds', label: '鳥の声', emoji: '🐦', source: require('../assets/sounds/birds.m4a'), keywords: ['とり', '鳥', 'bird'], tags: ['work'] },
  { id: 'thunder', label: '雷', emoji: '⚡', source: require('../assets/sounds/thunder.m4a'), keywords: ['かみなり', '雷雨', 'らいう', 'thunder', 'storm'], tags: [] },
  { id: 'chime', label: '風鈴', emoji: '🎐', source: require('../assets/sounds/chime.m4a'), keywords: ['ふうりん', '夏', 'なつ', 'chime', 'bell'], tags: ['calm'] },
  { id: 'cafe', label: 'カフェ', emoji: '☕', source: require('../assets/sounds/cafe.m4a'), keywords: ['かふぇ', 'コーヒー', '喫茶', 'cafe', 'coffee'], tags: ['work'] },
];

export const SOUND_BY_ID = Object.fromEntries(SOUNDS.map((s) => [s.id, s]));

export const FILTERS = [
  { id: 'all', label: '🎵 すべて' },
  { id: 'popular', label: '⭐ 人気' },
  { id: 'calm', label: '🌙 落ち着く' },
  { id: 'work', label: '💼 作業用' },
];

// おすすめミックス（再生コントロールの ⏮ ⏭ で順番に切り替え）
export const PRESETS = [
  { id: 'rainy-forest', name: '雨の森', mix: { rain: 0.7, forest: 0.45 } },
  { id: 'campfire', name: '焚き火の夜', mix: { fire: 0.8, wind: 0.25 } },
  { id: 'seaside', name: '海辺', mix: { waves: 0.8, wind: 0.2, birds: 0.15 } },
  { id: 'storm', name: '雷雨', mix: { rain: 0.8, thunder: 0.6 } },
  { id: 'engawa', name: '夏の縁側', mix: { chime: 0.6, birds: 0.35, wind: 0.2 } },
  { id: 'rainy-cafe', name: '雨のカフェ', mix: { cafe: 0.6, rain: 0.45 } },
  { id: 'morning', name: '森の朝', mix: { birds: 0.7, forest: 0.5 } },
];

export const DEFAULT_VOLUME = 0.7;

/** 2 つのミックスが同じか（音量は 0.05 単位で比較） */
export function sameMix(a, b) {
  const ka = Object.keys(a).sort();
  const kb = Object.keys(b).sort();
  if (ka.length !== kb.length) return false;
  return ka.every((k, i) => k === kb[i] && Math.abs(a[k] - b[k]) < 0.05);
}

/** ミックスの名前（お気に入り用）：例「雨 + 森の音」 */
export function mixTitle(mix) {
  return Object.keys(mix)
    .map((id) => SOUND_BY_ID[id]?.label)
    .filter(Boolean)
    .join(' + ');
}
