// サウンドの一覧。音源は scripts/generate_sounds.py で合成したループ素材。
export const SOUNDS = [
  { id: 'rain', label: '雨', emoji: '🌧️', source: require('../assets/sounds/rain.m4a'), keywords: ['あめ', 'あまおと', '雨音', 'rain'], tags: ['popular', 'calm', 'work', 'nature'] },
  { id: 'fire', label: '焚き火', emoji: '🔥', source: require('../assets/sounds/fire.m4a'), keywords: ['たきび', '火', 'ひ', 'キャンプ', 'fire', 'campfire'], tags: ['popular', 'calm', 'nature'] },
  { id: 'waves', label: '波', emoji: '🌊', source: require('../assets/sounds/waves.m4a'), keywords: ['なみ', '海', 'うみ', 'wave', 'ocean', 'sea'], tags: ['popular', 'calm', 'nature'] },
  { id: 'forest', label: '森の音', emoji: '🌲', source: require('../assets/sounds/forest.m4a'), keywords: ['もり', '川', 'かわ', 'せせらぎ', 'forest', 'stream'], tags: ['popular', 'calm', 'work', 'nature'] },
  { id: 'wind', label: '風', emoji: '💨', source: require('../assets/sounds/wind.m4a'), keywords: ['かぜ', 'wind'], tags: ['calm', 'nature'] },
  { id: 'birds', label: '鳥の声', emoji: '🐦', source: require('../assets/sounds/birds.m4a'), keywords: ['とり', '鳥', 'bird'], tags: ['work', 'nature'] },
  { id: 'thunder', label: '雷', emoji: '⚡', source: require('../assets/sounds/thunder.m4a'), keywords: ['かみなり', '雷雨', 'らいう', 'thunder', 'storm'], tags: ['nature'] },
  { id: 'chime', label: '風鈴', emoji: '🎐', source: require('../assets/sounds/chime.m4a'), keywords: ['ふうりん', '夏', 'なつ', 'chime', 'bell'], tags: ['calm', 'heal'] },
  { id: 'cafe', label: 'カフェ', emoji: '☕', source: require('../assets/sounds/cafe.m4a'), keywords: ['かふぇ', 'コーヒー', '喫茶', 'cafe', 'coffee'], tags: ['work', 'life'] },
  { id: 'white', label: 'ホワイトノイズ', emoji: '🤍', source: require('../assets/sounds/white.m4a'), keywords: ['しろ', 'ざー', '白', 'white', 'noise'], tags: ['popular', 'noise', 'work'] },
  { id: 'pink', label: 'ピンクノイズ', emoji: '🩷', source: require('../assets/sounds/pink.m4a'), keywords: ['ぴんく', 'pink', 'noise'], tags: ['popular', 'noise', 'calm', 'work'] },
  { id: 'brown', label: 'ブラウンノイズ', emoji: '🤎', source: require('../assets/sounds/brown.m4a'), keywords: ['ぶらうん', '茶', 'brown', 'noise'], tags: ['popular', 'noise', 'calm', 'work'] },
  { id: 'green', label: 'グリーンノイズ', emoji: '💚', source: require('../assets/sounds/green.m4a'), keywords: ['ぐりーん', '緑', 'green', 'noise'], tags: ['noise', 'calm'] },
  { id: 'deep', label: 'ディープノイズ', emoji: '🌑', source: require('../assets/sounds/deep.m4a'), keywords: ['でぃーぷ', '低音', 'ていおん', 'deep', 'noise'], tags: ['noise', 'calm'] },
  { id: 'yuragi', label: 'ゆらぎノイズ', emoji: '🌫️', source: require('../assets/sounds/yuragi.m4a'), keywords: ['波', 'なみ', 'yuragi', 'noise'], tags: ['noise', 'calm'] },
  { id: 'bowl', label: 'シンギングボウル', emoji: '🥣', source: require('../assets/sounds/bowl.m4a'), keywords: ['しんぎんぐぼうる', 'ヨガ', 'よが', '瞑想', 'singing', 'bowl'], tags: ['popular', 'heal', 'calm'] },
  { id: 'meditation', label: '瞑想', emoji: '🧘', source: require('../assets/sounds/meditation.m4a'), keywords: ['めいそう', 'ヨガ', 'よが', 'ドローン', 'meditation', 'drone'], tags: ['heal', 'calm'] },
  { id: 'dream', label: '夢ごこち', emoji: '☁️', source: require('../assets/sounds/dream.m4a'), keywords: ['ゆめ', 'アンビエント', 'あんびえんと', 'dream', 'ambient', 'pad'], tags: ['popular', 'heal', 'calm'] },
  { id: 'space', label: '宇宙', emoji: '🌌', source: require('../assets/sounds/space.m4a'), keywords: ['うちゅう', '星', 'ほし', 'space'], tags: ['heal', 'calm'] },
  { id: 'aurora', label: 'オーロラ', emoji: '🌠', source: require('../assets/sounds/aurora.m4a'), keywords: ['おーろら', '光', 'ひかり', 'aurora'], tags: ['heal', 'calm'] },
  { id: 'crystal', label: 'クリスタル', emoji: '💎', source: require('../assets/sounds/crystal.m4a'), keywords: ['くりすたる', 'グラス', 'ぐらす', 'crystal', 'glass'], tags: ['heal', 'calm'] },
  { id: 'suikin', label: '水琴窟', emoji: '💧', source: require('../assets/sounds/suikin.m4a'), keywords: ['すいきんくつ', '和', 'わ', '庭', 'にわ', 'suikinkutsu'], tags: ['heal', 'calm'] },
  { id: 'temple', label: 'お寺の鐘', emoji: '🛕', source: require('../assets/sounds/temple.m4a'), keywords: ['おてら', 'かね', '和', 'わ', 'temple', 'bell'], tags: ['heal', 'calm'] },
  { id: 'koto', label: 'お琴', emoji: '🎴', source: require('../assets/sounds/koto.m4a'), keywords: ['おこと', 'こと', '和', 'わ', 'koto'], tags: ['heal', 'calm'] },
  { id: 'piano', label: 'ゆめピアノ', emoji: '🎹', source: require('../assets/sounds/piano.m4a'), keywords: ['ぴあの', '音楽', 'おんがく', 'piano'], tags: ['popular', 'heal', 'calm', 'work'] },
  { id: 'musicbox', label: 'オルゴール', emoji: '🎠', source: require('../assets/sounds/musicbox.m4a'), keywords: ['おるごーる', '音楽', 'おんがく', '子守唄', 'こもりうた', 'music', 'box'], tags: ['heal', 'calm'] },
  { id: 'kalimba', label: 'カリンバ', emoji: '🎶', source: require('../assets/sounds/kalimba.m4a'), keywords: ['かりんば', '音楽', 'おんがく', 'kalimba'], tags: ['heal', 'work'] },
  { id: 'breath', label: '呼吸', emoji: '🫁', source: require('../assets/sounds/breath.m4a'), keywords: ['こきゅう', '深呼吸', 'しんこきゅう', 'breath'], tags: ['heal', 'calm'] },
  { id: 'heart', label: '心臓の音', emoji: '💗', source: require('../assets/sounds/heart.m4a'), keywords: ['しんぞう', '鼓動', 'こどう', 'heart', 'beat'], tags: ['heal', 'calm'] },
  { id: 'womb', label: '胎内音', emoji: '👶', source: require('../assets/sounds/womb.m4a'), keywords: ['たいないおん', '赤ちゃん', 'あかちゃん', 'womb', 'baby'], tags: ['heal', 'calm'] },
  { id: 'binaural', label: 'バイノーラル', emoji: '🎧', source: require('../assets/sounds/binaural.m4a'), keywords: ['ばいのーらる', 'イヤホン', 'いやほん', 'binaural'], tags: ['heal', 'work'] },
  { id: 'brook', label: '小川', emoji: '🏞️', source: require('../assets/sounds/brook.m4a'), keywords: ['おがわ', '川', 'かわ', 'せせらぎ', 'brook', 'river', 'stream'], tags: ['popular', 'nature', 'calm', 'work'] },
  { id: 'waterfall', label: '滝', emoji: '💦', source: require('../assets/sounds/waterfall.m4a'), keywords: ['たき', '水', 'みず', 'waterfall'], tags: ['nature', 'work'] },
  { id: 'eaves', label: '雨だれ', emoji: '☔', source: require('../assets/sounds/eaves.m4a'), keywords: ['あまだれ', '雨', 'あめ', '軒先', 'しずく', 'rain', 'drip'], tags: ['nature', 'calm'] },
  { id: 'tent', label: 'テントの雨', emoji: '⛺', source: require('../assets/sounds/tent.m4a'), keywords: ['てんと', '雨', 'あめ', 'キャンプ', 'きゃんぷ', 'tent', 'rain', 'camp'], tags: ['popular', 'nature', 'calm'] },
  { id: 'leaves', label: '葉ずれ', emoji: '🍃', source: require('../assets/sounds/leaves.m4a'), keywords: ['はずれ', '木', 'き', '葉っぱ', 'はっぱ', '風', 'かぜ', 'leaves'], tags: ['nature', 'calm'] },
  { id: 'insects', label: '秋の虫', emoji: '🦗', source: require('../assets/sounds/insects.m4a'), keywords: ['あき', 'むし', '鈴虫', 'すずむし', 'コオロギ', 'こおろぎ', 'insects', 'cricket'], tags: ['nature', 'calm'] },
  { id: 'higurashi', label: 'ひぐらし', emoji: '🌇', source: require('../assets/sounds/higurashi.m4a'), keywords: ['せみ', '蝉', '夏', 'なつ', '夕方', 'ゆうがた', 'cicada'], tags: ['nature', 'calm'] },
  { id: 'frogs', label: 'カエル', emoji: '🐸', source: require('../assets/sounds/frogs.m4a'), keywords: ['かえる', '田んぼ', 'たんぼ', '夏', 'なつ', 'frog'], tags: ['nature'] },
  { id: 'owl', label: '夜の森', emoji: '🦉', source: require('../assets/sounds/owl.m4a'), keywords: ['よるのもり', 'フクロウ', 'ふくろう', '夜', 'よる', 'owl', 'night'], tags: ['nature', 'calm'] },
  { id: 'underwater', label: '水の中', emoji: '🐠', source: require('../assets/sounds/underwater.m4a'), keywords: ['みずのなか', '海', 'うみ', '泡', 'あわ', 'underwater'], tags: ['nature', 'calm'] },
  { id: 'whale', label: 'クジラの歌', emoji: '🐋', source: require('../assets/sounds/whale.m4a'), keywords: ['くじら', '海', 'うみ', 'whale'], tags: ['nature', 'heal', 'calm'] },
  { id: 'cave', label: '洞窟のしずく', emoji: '🪨', source: require('../assets/sounds/cave.m4a'), keywords: ['どうくつ', '水', 'みず', 'cave', 'drip'], tags: ['nature', 'calm'] },
  { id: 'shishi', label: 'ししおどし', emoji: '🎍', source: require('../assets/sounds/shishi.m4a'), keywords: ['鹿威し', '竹', 'たけ', '和', 'わ', '庭', 'にわ', 'shishiodoshi'], tags: ['nature', 'calm'] },
  { id: 'harbor', label: '港', emoji: '⚓', source: require('../assets/sounds/harbor.m4a'), keywords: ['みなと', 'カモメ', 'かもめ', '海', 'うみ', '船', 'ふね', 'harbor', 'gull'], tags: ['nature'] },
  { id: 'blizzard', label: '吹雪', emoji: '❄️', source: require('../assets/sounds/blizzard.m4a'), keywords: ['ふぶき', '雪', 'ゆき', '冬', 'ふゆ', 'blizzard', 'snow'], tags: ['nature'] },
  { id: 'snowwalk', label: '雪の足音', emoji: '⛄', source: require('../assets/sounds/snowwalk.m4a'), keywords: ['ゆき', 'あしおと', '冬', 'ふゆ', 'snow', 'walk'], tags: ['nature'] },
  { id: 'train', label: '電車', emoji: '🚃', source: require('../assets/sounds/train.m4a'), keywords: ['でんしゃ', '列車', 'れっしゃ', 'train'], tags: ['life', 'work'] },
  { id: 'airplane', label: '飛行機', emoji: '✈️', source: require('../assets/sounds/airplane.m4a'), keywords: ['ひこうき', 'airplane'], tags: ['life', 'work'] },
  { id: 'drive', label: '夜のドライブ', emoji: '🚗', source: require('../assets/sounds/drive.m4a'), keywords: ['よるのどらいぶ', '車', 'くるま', 'drive', 'car'], tags: ['life', 'calm'] },
  { id: 'fan', label: '扇風機', emoji: '🌀', source: require('../assets/sounds/fan.m4a'), keywords: ['せんぷうき', '夏', 'なつ', 'fan'], tags: ['life', 'work'] },
  { id: 'washer', label: '洗濯機', emoji: '🫧', source: require('../assets/sounds/washer.m4a'), keywords: ['せんたくき', 'washer', 'laundry'], tags: ['life'] },
  { id: 'clock', label: '時計', emoji: '🕰️', source: require('../assets/sounds/clock.m4a'), keywords: ['とけい', 'チクタク', 'ちくたく', 'clock'], tags: ['life', 'work'] },
  { id: 'purr', label: '猫のゴロゴロ', emoji: '🐈', source: require('../assets/sounds/purr.m4a'), keywords: ['ねこ', 'ごろごろ', 'cat', 'purr'], tags: ['popular', 'life', 'calm'] },
  { id: 'stew', label: 'お鍋コトコト', emoji: '🍲', source: require('../assets/sounds/stew.m4a'), keywords: ['おなべ', 'ことこと', '料理', 'りょうり', 'stew', 'cooking'], tags: ['life'] },
  { id: 'typing', label: 'タイピング', emoji: '⌨️', source: require('../assets/sounds/typing.m4a'), keywords: ['たいぴんぐ', 'キーボード', 'きーぼーど', 'typing', 'keyboard'], tags: ['life', 'work'] },
  { id: 'pencil', label: 'えんぴつ', emoji: '✏️', source: require('../assets/sounds/pencil.m4a'), keywords: ['鉛筆', '勉強', 'べんきょう', 'pencil'], tags: ['life', 'work'] },
  { id: 'pages', label: '本をめくる', emoji: '📖', source: require('../assets/sounds/pages.m4a'), keywords: ['ほん', '読書', 'どくしょ', '図書室', 'book', 'page'], tags: ['life', 'work'] },
  { id: 'vinyl', label: 'レコード', emoji: '💿', source: require('../assets/sounds/vinyl.m4a'), keywords: ['れこーど', '音楽', 'おんがく', 'vinyl', 'record'], tags: ['life', 'work'] },
  { id: 'fireworks', label: '遠くの花火', emoji: '🎆', source: require('../assets/sounds/fireworks.m4a'), keywords: ['はなび', '夏', 'なつ', '祭り', 'まつり', 'fireworks'], tags: ['life'] },
];

export const SOUND_BY_ID = Object.fromEntries(SOUNDS.map((s) => [s.id, s]));

export const FILTERS = [
  { id: 'all', label: '🎵 すべて' },
  { id: 'popular', label: '⭐ 人気' },
  { id: 'noise', label: '〰️ ノイズ' },
  { id: 'heal', label: '🫧 癒し' },
  { id: 'nature', label: '🌿 自然' },
  { id: 'life', label: '🏠 くらし' },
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
  { id: 'deep-sleep', name: '深い眠り', mix: { brown: 0.6, womb: 0.35 } },
  { id: 'starry', name: '星空の旅', mix: { space: 0.7, aurora: 0.4 } },
  { id: 'temple-garden', name: '静かな庭', mix: { shishi: 0.6, suikin: 0.45, leaves: 0.25 } },
  { id: 'autumn-night', name: '秋の夜長', mix: { insects: 0.6, piano: 0.45 } },
  { id: 'camp', name: '雨のキャンプ', mix: { tent: 0.65, fire: 0.45 } },
  { id: 'deep-sea', name: '深海', mix: { underwater: 0.6, whale: 0.5 } },
  { id: 'snowy', name: '雪の夜', mix: { blizzard: 0.45, fire: 0.6, musicbox: 0.3 } },
  { id: 'study', name: '勉強部屋', mix: { pink: 0.35, pencil: 0.55, clock: 0.3 } },
  { id: 'cat-nap', name: '猫とお昼寝', mix: { purr: 0.7, dream: 0.4 } },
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
