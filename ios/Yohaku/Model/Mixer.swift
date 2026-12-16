import Foundation
import Observation

/// 1 つのサウンドの再生状態（音を出す側への指示）
enum TrackState: Equatable, Sendable {
    /// 指定の音量で鳴らす
    case playing(volume: Double)
    /// 音量を下げてから一時停止（続きから再開できるように残しておく）
    case paused
    /// 音量を下げてから止め、メモリからも外す
    case removed
}

/// 実際に音を出す部分。アプリでは AmbientEngine（AVAudioEngine）、テストでは差し替える。
@MainActor
protocol AudioOutput: AnyObject {
    func setTrack(_ id: String, _ state: TrackState)
    func playBell(volume: Double)
    /// 電話がかかってきた・イヤホンが外れたなどで止まったとき
    var onExternalPause: (() -> Void)? { get set }
    /// 電話が終わって再開してよいとき
    var onExternalResume: (() -> Void)? { get set }
}

/// サウンドミキサーの状態。
///
/// - mix: 鳴らしているサウンドとその音量
/// - isPlaying: 全体の再生状態（背景映像もこれに合わせる）
@MainActor
@Observable
final class Mixer {
    private(set) var mix = Mix()
    private(set) var isPlaying = true

    /// タイマー終了時のフェードアウト用の全体音量
    @ObservationIgnored private var master = 1.0
    /// 一度オフにした音を戻したときの音量
    @ObservationIgnored private var lastVolumes: [String: Double] = [:]
    @ObservationIgnored private var fadeTask: Task<Void, Never>?
    /// 音を出す側に知らせたことのあるサウンド
    @ObservationIgnored private var known: Set<String> = []
    @ObservationIgnored private let output: AudioOutput

    init(output: AudioOutput) {
        self.output = output
        output.onExternalPause = { [weak self] in self?.pause() }
        output.onExternalResume = { [weak self] in self?.play() }
    }

    var activeCount: Int { mix.count }
    var isFading: Bool { fadeTask != nil }

    func toggle(_ id: String) {
        cancelFade()
        if let v = mix[id] {
            lastVolumes[id] = v
            mix[id] = nil
        } else {
            mix[id] = lastVolumes[id] ?? Catalog.defaultVolume
        }
        isPlaying = true
        sync()
    }

    func setVolume(_ id: String, _ volume: Double) {
        guard mix[id] != nil else { return }
        mix[id] = min(1, max(0, volume))
        sync()
    }

    func apply(_ newMix: Mix) {
        cancelFade()
        mix = newMix
        isPlaying = true
        sync()
    }

    func stopAll() {
        cancelFade()
        for entry in mix.entries {
            lastVolumes[entry.id] = entry.volume
        }
        mix = Mix()
        sync()
    }

    func togglePlay() {
        cancelFade()
        isPlaying.toggle()
        sync()
    }

    func play() {
        cancelFade()
        isPlaying = true
        sync()
    }

    func pause() {
        cancelFade()
        isPlaying = false
        sync()
    }

    /// 全体の音量を seconds 秒かけて 0 にし、再生を止める（タイマー終了時）。
    func fadeOutAndPause(over seconds: Double) {
        fadeTask?.cancel()
        let from = master
        let steps = max(1, Int((seconds * 10).rounded()))
        fadeTask = Task { [weak self] in
            for i in 1...steps {
                try? await Task.sleep(nanoseconds: 100_000_000)
                guard let self, !Task.isCancelled else { return }
                // 耳には後半の変化が目立つので、少しカーブをつける
                let k = Double(i) / Double(steps)
                self.master = from * (1 - k) * (1 - k * 0.5)
                self.sync()
            }
            guard let self, !Task.isCancelled else { return }
            self.fadeTask = nil
            self.isPlaying = false
            self.sync()
            // 止めたあとで全体音量を戻す（次に再生したとき元の音量になるように）
            self.master = 1
        }
    }

    private func cancelFade() {
        fadeTask?.cancel()
        fadeTask = nil
        master = 1
    }

    /// 状態を音を出す側に反映する
    private func sync() {
        for id in known.union(mix.ids) {
            if let volume = mix[id] {
                output.setTrack(id, isPlaying ? .playing(volume: volume * master) : .paused)
                known.insert(id)
            } else {
                output.setTrack(id, .removed)
                known.remove(id)
            }
        }
    }
}
