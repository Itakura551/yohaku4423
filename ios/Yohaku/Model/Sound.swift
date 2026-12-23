import Foundation

/// 環境音 1 つ分の情報。音源は scripts/generate_sounds.py で合成したループ素材
/// （Resources/Sounds/<id>.m4a）。
struct Sound: Identifiable, Hashable, Sendable {
    let id: String
    let label: String
    let emoji: String
    let keywords: [String]
    let tags: Set<SoundFilter>
    /// ループ 1 周の長さ（秒）。generate_sounds.py の SOUNDS と同じ値
    let loopSeconds: Int

    /// ループ 1 周のサンプル数。AAC の符号化単位（1024 サンプル）の倍数にそろえてある
    var loopFrames: Int { Catalog.loopFrames(seconds: loopSeconds) }

    /// 検索語に合うか（ひらがな・カタカナ・英字どれでも）
    func matches(_ query: String) -> Bool {
        let q = Sound.normalize(query)
        if q.isEmpty { return true }
        return Sound.normalize(label).contains(q) || keywords.contains { Sound.normalize($0).contains(q) }
    }

    static func normalize(_ text: String) -> String {
        var s = text.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        #if canImport(Darwin)
        // カタカナはひらがなにそろえる（「アメ」でも「あめ」でも見つかるように）
        s = s.applyingTransform(.hiraganaToKatakana, reverse: true) ?? s
        #endif
        return s
    }
}

enum SoundFilter: String, CaseIterable, Identifiable, Sendable {
    case all, popular, noise, heal, nature, life, calm, work

    var id: String { rawValue }

    var label: String {
        switch self {
        case .all: return "🎵 すべて"
        case .popular: return "⭐ 人気"
        case .noise: return "〰️ ノイズ"
        case .heal: return "🫧 癒し"
        case .nature: return "🌿 自然"
        case .life: return "🏠 くらし"
        case .calm: return "🌙 落ち着く"
        case .work: return "💼 作業用"
        }
    }

    func includes(_ sound: Sound) -> Bool {
        self == .all || sound.tags.contains(self)
    }
}

/// おすすめミックス（再生コントロールの ⏮ ⏭ で順番に切り替え）
struct Preset: Identifiable, Sendable {
    let id: String
    let name: String
    let mix: Mix
}

enum Catalog {
    static let sampleRate = 44_100
    static let defaultVolume = 0.7

    static func loopFrames(seconds: Int) -> Int {
        Int((Double(seconds) * Double(sampleRate) / 1024).rounded()) * 1024
    }

    static let sounds: [Sound] = [
        Sound(id: "rain", label: "雨", emoji: "🌧️", keywords: ["あめ", "あまおと", "雨音", "rain"], tags: [.popular, .calm, .work, .nature], loopSeconds: 48),
        Sound(id: "fire", label: "焚き火", emoji: "🔥", keywords: ["たきび", "火", "ひ", "キャンプ", "fire", "campfire"], tags: [.popular, .calm, .nature], loopSeconds: 48),
        Sound(id: "waves", label: "波", emoji: "🌊", keywords: ["なみ", "海", "うみ", "wave", "ocean", "sea"], tags: [.popular, .calm, .nature], loopSeconds: 57),
        Sound(id: "forest", label: "森の音", emoji: "🌲", keywords: ["もり", "川", "かわ", "せせらぎ", "forest", "stream"], tags: [.popular, .calm, .work, .nature], loopSeconds: 48),
        Sound(id: "wind", label: "風", emoji: "💨", keywords: ["かぜ", "wind"], tags: [.calm, .nature], loopSeconds: 48),
        Sound(id: "birds", label: "鳥の声", emoji: "🐦", keywords: ["とり", "鳥", "bird"], tags: [.work, .nature], loopSeconds: 60),
        Sound(id: "thunder", label: "雷", emoji: "⚡", keywords: ["かみなり", "雷雨", "らいう", "thunder", "storm"], tags: [.nature], loopSeconds: 84),
        Sound(id: "chime", label: "風鈴", emoji: "🎐", keywords: ["ふうりん", "夏", "なつ", "chime", "bell"], tags: [.calm, .heal], loopSeconds: 60),
        Sound(id: "cafe", label: "カフェ", emoji: "☕", keywords: ["かふぇ", "コーヒー", "喫茶", "cafe", "coffee"], tags: [.work, .life], loopSeconds: 60),
        Sound(id: "white", label: "ホワイトノイズ", emoji: "🤍", keywords: ["しろ", "ざー", "白", "white", "noise"], tags: [.popular, .noise, .work], loopSeconds: 32),
        Sound(id: "pink", label: "ピンクノイズ", emoji: "🩷", keywords: ["ぴんく", "pink", "noise"], tags: [.popular, .noise, .calm, .work], loopSeconds: 32),
        Sound(id: "brown", label: "ブラウンノイズ", emoji: "🤎", keywords: ["ぶらうん", "茶", "brown", "noise"], tags: [.popular, .noise, .calm, .work], loopSeconds: 32),
        Sound(id: "green", label: "グリーンノイズ", emoji: "💚", keywords: ["ぐりーん", "緑", "green", "noise"], tags: [.noise, .calm], loopSeconds: 32),
        Sound(id: "deep", label: "ディープノイズ", emoji: "🌑", keywords: ["でぃーぷ", "低音", "ていおん", "deep", "noise"], tags: [.noise, .calm], loopSeconds: 32),
        Sound(id: "yuragi", label: "ゆらぎノイズ", emoji: "🌫️", keywords: ["波", "なみ", "yuragi", "noise"], tags: [.noise, .calm], loopSeconds: 48),
        Sound(id: "bowl", label: "シンギングボウル", emoji: "🥣", keywords: ["しんぎんぐぼうる", "ヨガ", "よが", "瞑想", "singing", "bowl"], tags: [.popular, .heal, .calm], loopSeconds: 60),
        Sound(id: "meditation", label: "瞑想", emoji: "🧘", keywords: ["めいそう", "ヨガ", "よが", "ドローン", "meditation", "drone"], tags: [.heal, .calm], loopSeconds: 48),
        Sound(id: "dream", label: "夢ごこち", emoji: "☁️", keywords: ["ゆめ", "アンビエント", "あんびえんと", "dream", "ambient", "pad"], tags: [.popular, .heal, .calm], loopSeconds: 64),
        Sound(id: "space", label: "宇宙", emoji: "🌌", keywords: ["うちゅう", "星", "ほし", "space"], tags: [.heal, .calm], loopSeconds: 60),
        Sound(id: "aurora", label: "オーロラ", emoji: "🌠", keywords: ["おーろら", "光", "ひかり", "aurora"], tags: [.heal, .calm], loopSeconds: 60),
        Sound(id: "crystal", label: "クリスタル", emoji: "💎", keywords: ["くりすたる", "グラス", "ぐらす", "crystal", "glass"], tags: [.heal, .calm], loopSeconds: 60),
        Sound(id: "suikin", label: "水琴窟", emoji: "💧", keywords: ["すいきんくつ", "和", "わ", "庭", "にわ", "suikinkutsu"], tags: [.heal, .calm], loopSeconds: 60),
        Sound(id: "temple", label: "お寺の鐘", emoji: "🛕", keywords: ["おてら", "かね", "和", "わ", "temple", "bell"], tags: [.heal, .calm], loopSeconds: 72),
        Sound(id: "koto", label: "お琴", emoji: "🎴", keywords: ["おこと", "こと", "和", "わ", "koto"], tags: [.heal, .calm], loopSeconds: 60),
        Sound(id: "piano", label: "ゆめピアノ", emoji: "🎹", keywords: ["ぴあの", "音楽", "おんがく", "piano"], tags: [.popular, .heal, .calm, .work], loopSeconds: 64),
        Sound(id: "musicbox", label: "オルゴール", emoji: "🎠", keywords: ["おるごーる", "音楽", "おんがく", "子守唄", "こもりうた", "music", "box"], tags: [.heal, .calm], loopSeconds: 64),
        Sound(id: "kalimba", label: "カリンバ", emoji: "🎶", keywords: ["かりんば", "音楽", "おんがく", "kalimba"], tags: [.heal, .work], loopSeconds: 60),
        Sound(id: "breath", label: "呼吸", emoji: "🫁", keywords: ["こきゅう", "深呼吸", "しんこきゅう", "breath"], tags: [.heal, .calm], loopSeconds: 60),
        Sound(id: "heart", label: "心臓の音", emoji: "💗", keywords: ["しんぞう", "鼓動", "こどう", "heart", "beat"], tags: [.heal, .calm], loopSeconds: 32),
        Sound(id: "womb", label: "胎内音", emoji: "👶", keywords: ["たいないおん", "赤ちゃん", "あかちゃん", "womb", "baby"], tags: [.heal, .calm], loopSeconds: 40),
        Sound(id: "binaural", label: "バイノーラル", emoji: "🎧", keywords: ["ばいのーらる", "イヤホン", "いやほん", "binaural"], tags: [.heal, .work], loopSeconds: 32),
        Sound(id: "brook", label: "小川", emoji: "🏞️", keywords: ["おがわ", "川", "かわ", "せせらぎ", "brook", "river", "stream"], tags: [.popular, .nature, .calm, .work], loopSeconds: 40),
        Sound(id: "waterfall", label: "滝", emoji: "💦", keywords: ["たき", "水", "みず", "waterfall"], tags: [.nature, .work], loopSeconds: 32),
        Sound(id: "eaves", label: "雨だれ", emoji: "☔", keywords: ["あまだれ", "雨", "あめ", "軒先", "しずく", "rain", "drip"], tags: [.nature, .calm], loopSeconds: 48),
        Sound(id: "tent", label: "テントの雨", emoji: "⛺", keywords: ["てんと", "雨", "あめ", "キャンプ", "きゃんぷ", "tent", "rain", "camp"], tags: [.popular, .nature, .calm], loopSeconds: 40),
        Sound(id: "leaves", label: "葉ずれ", emoji: "🍃", keywords: ["はずれ", "木", "き", "葉っぱ", "はっぱ", "風", "かぜ", "leaves"], tags: [.nature, .calm], loopSeconds: 48),
        Sound(id: "insects", label: "秋の虫", emoji: "🦗", keywords: ["あき", "むし", "鈴虫", "すずむし", "コオロギ", "こおろぎ", "insects", "cricket"], tags: [.nature, .calm], loopSeconds: 60),
        Sound(id: "higurashi", label: "ひぐらし", emoji: "🌇", keywords: ["せみ", "蝉", "夏", "なつ", "夕方", "ゆうがた", "cicada"], tags: [.nature, .calm], loopSeconds: 60),
        Sound(id: "frogs", label: "カエル", emoji: "🐸", keywords: ["かえる", "田んぼ", "たんぼ", "夏", "なつ", "frog"], tags: [.nature], loopSeconds: 48),
        Sound(id: "owl", label: "夜の森", emoji: "🦉", keywords: ["よるのもり", "フクロウ", "ふくろう", "夜", "よる", "owl", "night"], tags: [.nature, .calm], loopSeconds: 60),
        Sound(id: "underwater", label: "水の中", emoji: "🐠", keywords: ["みずのなか", "海", "うみ", "泡", "あわ", "underwater"], tags: [.nature, .calm], loopSeconds: 48),
        Sound(id: "whale", label: "クジラの歌", emoji: "🐋", keywords: ["くじら", "海", "うみ", "whale"], tags: [.nature, .heal, .calm], loopSeconds: 60),
        Sound(id: "cave", label: "洞窟のしずく", emoji: "🪨", keywords: ["どうくつ", "水", "みず", "cave", "drip"], tags: [.nature, .calm], loopSeconds: 60),
        Sound(id: "shishi", label: "ししおどし", emoji: "🎍", keywords: ["鹿威し", "竹", "たけ", "和", "わ", "庭", "にわ", "shishiodoshi"], tags: [.nature, .calm], loopSeconds: 60),
        Sound(id: "harbor", label: "港", emoji: "⚓", keywords: ["みなと", "カモメ", "かもめ", "海", "うみ", "船", "ふね", "harbor", "gull"], tags: [.nature], loopSeconds: 60),
        Sound(id: "blizzard", label: "吹雪", emoji: "❄️", keywords: ["ふぶき", "雪", "ゆき", "冬", "ふゆ", "blizzard", "snow"], tags: [.nature], loopSeconds: 48),
        Sound(id: "snowwalk", label: "雪の足音", emoji: "⛄", keywords: ["ゆき", "あしおと", "冬", "ふゆ", "snow", "walk"], tags: [.nature], loopSeconds: 32),
        Sound(id: "train", label: "電車", emoji: "🚃", keywords: ["でんしゃ", "列車", "れっしゃ", "train"], tags: [.life, .work], loopSeconds: 48),
        Sound(id: "airplane", label: "飛行機", emoji: "✈️", keywords: ["ひこうき", "airplane"], tags: [.life, .work], loopSeconds: 32),
        Sound(id: "drive", label: "夜のドライブ", emoji: "🚗", keywords: ["よるのどらいぶ", "車", "くるま", "drive", "car"], tags: [.life, .calm], loopSeconds: 48),
        Sound(id: "fan", label: "扇風機", emoji: "🌀", keywords: ["せんぷうき", "夏", "なつ", "fan"], tags: [.life, .work], loopSeconds: 32),
        Sound(id: "washer", label: "洗濯機", emoji: "🫧", keywords: ["せんたくき", "washer", "laundry"], tags: [.life], loopSeconds: 44),
        Sound(id: "clock", label: "時計", emoji: "🕰️", keywords: ["とけい", "チクタク", "ちくたく", "clock"], tags: [.life, .work], loopSeconds: 32),
        Sound(id: "purr", label: "猫のゴロゴロ", emoji: "🐈", keywords: ["ねこ", "ごろごろ", "cat", "purr"], tags: [.popular, .life, .calm], loopSeconds: 45),
        Sound(id: "stew", label: "お鍋コトコト", emoji: "🍲", keywords: ["おなべ", "ことこと", "料理", "りょうり", "stew", "cooking"], tags: [.life], loopSeconds: 40),
        Sound(id: "typing", label: "タイピング", emoji: "⌨️", keywords: ["たいぴんぐ", "キーボード", "きーぼーど", "typing", "keyboard"], tags: [.life, .work], loopSeconds: 48),
        Sound(id: "pencil", label: "えんぴつ", emoji: "✏️", keywords: ["鉛筆", "勉強", "べんきょう", "pencil"], tags: [.life, .work], loopSeconds: 48),
        Sound(id: "pages", label: "本をめくる", emoji: "📖", keywords: ["ほん", "読書", "どくしょ", "図書室", "book", "page"], tags: [.life, .work], loopSeconds: 48),
        Sound(id: "vinyl", label: "レコード", emoji: "💿", keywords: ["れこーど", "音楽", "おんがく", "vinyl", "record"], tags: [.life, .work], loopSeconds: 36),
        Sound(id: "fireworks", label: "遠くの花火", emoji: "🎆", keywords: ["はなび", "夏", "なつ", "祭り", "まつり", "fireworks"], tags: [.life], loopSeconds: 60),
    ]

    static let byID: [String: Sound] = Dictionary(uniqueKeysWithValues: sounds.map { ($0.id, $0) })

    static let presets: [Preset] = [
        Preset(id: "rainy-forest", name: "雨の森", mix: Mix(["rain": 0.7, "forest": 0.45])),
        Preset(id: "campfire", name: "焚き火の夜", mix: Mix(["fire": 0.8, "wind": 0.25])),
        Preset(id: "seaside", name: "海辺", mix: Mix(["waves": 0.8, "wind": 0.2, "birds": 0.15])),
        Preset(id: "storm", name: "雷雨", mix: Mix(["rain": 0.8, "thunder": 0.6])),
        Preset(id: "engawa", name: "夏の縁側", mix: Mix(["chime": 0.6, "birds": 0.35, "wind": 0.2])),
        Preset(id: "rainy-cafe", name: "雨のカフェ", mix: Mix(["cafe": 0.6, "rain": 0.45])),
        Preset(id: "morning", name: "森の朝", mix: Mix(["birds": 0.7, "forest": 0.5])),
        Preset(id: "deep-sleep", name: "深い眠り", mix: Mix(["brown": 0.6, "womb": 0.35])),
        Preset(id: "starry", name: "星空の旅", mix: Mix(["space": 0.7, "aurora": 0.4])),
        Preset(id: "temple-garden", name: "静かな庭", mix: Mix(["shishi": 0.6, "suikin": 0.45, "leaves": 0.25])),
        Preset(id: "autumn-night", name: "秋の夜長", mix: Mix(["insects": 0.6, "piano": 0.45])),
        Preset(id: "camp", name: "雨のキャンプ", mix: Mix(["tent": 0.65, "fire": 0.45])),
        Preset(id: "deep-sea", name: "深海", mix: Mix(["underwater": 0.6, "whale": 0.5])),
        Preset(id: "snowy", name: "雪の夜", mix: Mix(["blizzard": 0.45, "fire": 0.6, "musicbox": 0.3])),
        Preset(id: "study", name: "勉強部屋", mix: Mix(["pink": 0.35, "pencil": 0.55, "clock": 0.3])),
        Preset(id: "cat-nap", name: "猫とお昼寝", mix: Mix(["purr": 0.7, "dream": 0.4])),
    ]
}

/// 鳴らしているサウンドとその音量（0...1）。選んだ順番を覚えておく。
struct Mix: Equatable, Hashable, Codable, Sendable {
    struct Entry: Equatable, Hashable, Codable, Sendable {
        var id: String
        var volume: Double
    }

    private(set) var entries: [Entry]

    init() {
        entries = []
    }

    init(_ pairs: KeyValuePairs<String, Double>) {
        entries = pairs.map { Entry(id: $0.key, volume: $0.value) }
    }

    var ids: [String] { entries.map(\.id) }
    var count: Int { entries.count }
    var isEmpty: Bool { entries.isEmpty }

    /// nil を入れるとそのサウンドを外す。新しいサウンドは末尾に加わる。
    subscript(id: String) -> Double? {
        get { entries.first { $0.id == id }?.volume }
        set {
            if let i = entries.firstIndex(where: { $0.id == id }) {
                if let newValue {
                    entries[i].volume = newValue
                } else {
                    entries.remove(at: i)
                }
            } else if let newValue {
                entries.append(Entry(id: id, volume: newValue))
            }
        }
    }

    /// 2 つのミックスが同じか（順番は問わず、音量は 0.05 未満の差なら同じとみなす）
    func isSame(as other: Mix) -> Bool {
        guard count == other.count else { return false }
        return entries.allSatisfy { entry in
            guard let v = other[entry.id] else { return false }
            return abs(v - entry.volume) < 0.05
        }
    }

    /// 例「雨 + 森の音」
    var title: String {
        ids.compactMap { Catalog.byID[$0]?.label }.joined(separator: " + ")
    }

    var emojis: [String] {
        ids.compactMap { Catalog.byID[$0]?.emoji }
    }

    var labels: [String] {
        ids.compactMap { Catalog.byID[$0]?.label }
    }
}
