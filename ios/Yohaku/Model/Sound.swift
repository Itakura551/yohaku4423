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
    case all, popular, calm, work

    var id: String { rawValue }

    var label: String {
        switch self {
        case .all: return "🎵 すべて"
        case .popular: return "⭐ 人気"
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
        Sound(id: "rain", label: "雨", emoji: "🌧️", keywords: ["あめ", "あまおと", "雨音", "rain"], tags: [.popular, .calm, .work], loopSeconds: 48),
        Sound(id: "fire", label: "焚き火", emoji: "🔥", keywords: ["たきび", "火", "ひ", "キャンプ", "fire", "campfire"], tags: [.popular, .calm], loopSeconds: 48),
        Sound(id: "waves", label: "波", emoji: "🌊", keywords: ["なみ", "海", "うみ", "wave", "ocean", "sea"], tags: [.popular, .calm], loopSeconds: 57),
        Sound(id: "forest", label: "森の音", emoji: "🌲", keywords: ["もり", "川", "かわ", "せせらぎ", "forest", "stream"], tags: [.popular, .calm, .work], loopSeconds: 48),
        Sound(id: "wind", label: "風", emoji: "💨", keywords: ["かぜ", "wind"], tags: [.calm], loopSeconds: 48),
        Sound(id: "birds", label: "鳥の声", emoji: "🐦", keywords: ["とり", "鳥", "bird"], tags: [.work], loopSeconds: 60),
        Sound(id: "thunder", label: "雷", emoji: "⚡", keywords: ["かみなり", "雷雨", "らいう", "thunder", "storm"], tags: [], loopSeconds: 84),
        Sound(id: "chime", label: "風鈴", emoji: "🎐", keywords: ["ふうりん", "夏", "なつ", "chime", "bell"], tags: [.calm], loopSeconds: 60),
        Sound(id: "cafe", label: "カフェ", emoji: "☕", keywords: ["かふぇ", "コーヒー", "喫茶", "cafe", "coffee"], tags: [.work], loopSeconds: 60),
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
