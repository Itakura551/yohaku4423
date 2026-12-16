import Foundation
import Observation

enum TimerModeID: String, CaseIterable, Identifiable, Sendable {
    case timer, focus, sleep, alarm
    var id: String { rawValue }
}

/// タイマーの種類（タイマーパネルの 4 つのアイコン）
struct TimerMode: Identifiable, Equatable, Sendable {
    let id: TimerModeID
    let label: String
    /// SF Symbols の名前
    let symbol: String
    /// 選べる時間（分）
    let durations: [Int]
    let defaultMinutes: Int
    let hint: String

    static let all: [TimerMode] = [
        TimerMode(
            id: .timer, label: "タイマー", symbol: "timer",
            durations: [5, 10, 15, 30, 45, 60], defaultMinutes: 30,
            hint: "時間になると、サウンドがゆっくり消えて止まります"
        ),
        TimerMode(
            id: .focus, label: "集中", symbol: "book",
            durations: [15, 25, 50, 90], defaultMinutes: 25,
            hint: "作業・読書用。終わると風鈴でお知らせします"
        ),
        TimerMode(
            id: .sleep, label: "おやすみ", symbol: "moon",
            durations: [15, 30, 45, 60, 90], defaultMinutes: 30,
            hint: "時間になると、1 分かけて静かに音が消えていきます"
        ),
        TimerMode(
            id: .alarm, label: "アラーム", symbol: "alarm",
            durations: [15, 20, 30, 60, 90], defaultMinutes: 20,
            hint: "仮眠用。時間になると鳥の声と風鈴で起こします"
        ),
    ]

    static func get(_ id: TimerModeID) -> TimerMode {
        all.first { $0.id == id } ?? all[0]
    }
}

/// 例: 05:00、1:30:00
func formatTime(_ totalSeconds: Int) -> String {
    let s = max(0, totalSeconds)
    let h = s / 3600
    let m = (s % 3600) / 60
    let sec = s % 60
    return h > 0
        ? String(format: "%d:%02d:%02d", h, m, sec)
        : String(format: "%02d:%02d", m, sec)
}

/// 例: 30分、1時間
func durationLabel(minutes: Int) -> String {
    minutes >= 60 && minutes % 60 == 0 ? "\(minutes / 60)時間" : "\(minutes)分"
}

/// カウントダウンタイマー。終了時刻（endAt）を基準に残りを計算するので、
/// アプリが裏に回って戻ってきてもずれない。
@MainActor
@Observable
final class TimerModel {
    enum Status: Equatable {
        case idle, running, paused
    }

    private(set) var mode = TimerMode.get(.timer)
    private(set) var durationSeconds = TimerMode.get(.timer).defaultMinutes * 60
    /// 動作中のみ
    private(set) var endAt: Date?
    /// 一時停止中のみ
    private(set) var pausedLeft: Int?
    private(set) var now = Date()

    @ObservationIgnored var onFinish: ((TimerModeID) -> Void)?
    /// テストで時計を差し替えられるように
    @ObservationIgnored var clock: () -> Date = { Date() }
    @ObservationIgnored private var ticker: Task<Void, Never>?

    var status: Status {
        if endAt != nil { return .running }
        return pausedLeft != nil ? .paused : .idle
    }

    var remaining: Int {
        if let endAt {
            return max(0, Int(endAt.timeIntervalSince(now).rounded(.up)))
        }
        return pausedLeft ?? durationSeconds
    }

    func start() {
        let t = clock()
        now = t
        endAt = t.addingTimeInterval(Double(pausedLeft ?? durationSeconds))
        pausedLeft = nil
        startTicker()
    }

    func pause() {
        guard let endAt else { return }
        pausedLeft = max(0, Int(endAt.timeIntervalSince(clock()).rounded(.up)))
        self.endAt = nil
        stopTicker()
    }

    func reset() {
        endAt = nil
        pausedLeft = nil
        stopTicker()
    }

    func select(mode id: TimerModeID) {
        reset()
        mode = TimerMode.get(id)
        durationSeconds = mode.defaultMinutes * 60
    }

    func select(minutes: Int) {
        reset()
        durationSeconds = minutes * 60
    }

    /// 現在時刻で残り時間を更新し、時間になっていれば終了を知らせる。
    /// アプリが前面に戻ったときにも呼ぶ。
    func refresh() {
        now = clock()
        if let endAt, now >= endAt {
            self.endAt = nil
            pausedLeft = nil
            stopTicker()
            onFinish?(mode.id)
        }
    }

    private func startTicker() {
        ticker?.cancel()
        ticker = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: 250_000_000)
                guard let self, !Task.isCancelled else { return }
                self.refresh()
            }
        }
    }

    private func stopTicker() {
        ticker?.cancel()
        ticker = nil
    }
}
