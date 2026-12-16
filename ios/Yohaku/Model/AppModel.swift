import Foundation
import Observation

/// 画面全体で使う状態をまとめたもの。タイマー終了時の動きもここで決める。
@MainActor
@Observable
final class AppModel {
    let mixer: Mixer
    let timer: TimerModel
    let favorites: FavoritesStore
    let toast: ToastModel

    /// ⏮ ⏭ で選んでいるおすすめミックスの位置（-1 はまだ選んでいない）
    private(set) var presetIndex = -1

    @ObservationIgnored private let output: AudioOutput
    @ObservationIgnored private var wakeTask: Task<Void, Never>?

    init(output: AudioOutput, defaults: UserDefaults = .standard) {
        self.output = output
        mixer = Mixer(output: output)
        timer = TimerModel()
        favorites = FavoritesStore(defaults: defaults)
        toast = ToastModel()
        timer.onFinish = { [weak self] mode in
            self?.timerFinished(mode)
        }
    }

    // MARK: - ミックス

    var currentFavorite: Favorite? {
        mixer.mix.isEmpty ? nil : favorites.find(mixer.mix)
    }

    /// 今のミックスの名前（おすすめ → お気に入り → 「雨 + 森の音」の順）
    var mixName: String? {
        let mix = mixer.mix
        if mix.isEmpty { return nil }
        if let preset = Catalog.presets.first(where: { $0.mix.isSame(as: mix) }) { return preset.name }
        if let favorite = favorites.find(mix) { return favorite.name }
        return mix.title
    }

    func apply(_ mix: Mix, name: String?) {
        stopWaking()
        mixer.apply(mix)
        if let name { toast.show(name) }
    }

    func stepPreset(_ direction: Int) {
        let presets = Catalog.presets
        let count = presets.count
        let i = presetIndex < 0
            ? (direction > 0 ? 0 : count - 1)
            : (presetIndex + direction + count) % count
        presetIndex = i
        apply(presets[i].mix, name: presets[i].name)
    }

    func toggleFavorite() {
        if mixer.mix.isEmpty {
            toast.show("サウンドを選ぶと、お気に入りに保存できます")
        } else if let favorite = currentFavorite {
            favorites.remove(favorite.id)
            toast.show("お気に入りから外しました")
        } else {
            favorites.add(mixer.mix)
            toast.show("お気に入りに保存しました ♡")
        }
    }

    func togglePlay() {
        stopWaking()
        mixer.togglePlay()
    }

    // MARK: - タイマー

    func timerFinished(_ mode: TimerModeID) {
        switch mode {
        case .focus:
            output.playBell(volume: 0.9)
            toast.show("おつかれさまでした 🍵", seconds: 3.5)
            mixer.fadeOutAndPause(over: 6)
        case .sleep:
            mixer.fadeOutAndPause(over: 60)
        case .alarm:
            // 風鈴のあと、鳥の声がだんだん大きくなる
            output.playBell(volume: 1)
            toast.show("おはようございます ☀️", seconds: 4)
            wakeUp()
        case .timer:
            toast.show("タイマーが終了しました", seconds: 3)
            mixer.fadeOutAndPause(over: 8)
        }
    }

    private func wakeUp() {
        stopWaking()
        mixer.apply(Mix(["birds": 0.1]))
        wakeTask = Task { [weak self] in
            var volume = 0.1
            while volume < 0.85 {
                try? await Task.sleep(nanoseconds: 1_000_000_000)
                guard let self, !Task.isCancelled else { return }
                volume = min(0.85, volume + 0.025)
                self.mixer.setVolume("birds", volume)
            }
        }
    }

    private func stopWaking() {
        wakeTask?.cancel()
        wakeTask = nil
    }
}
