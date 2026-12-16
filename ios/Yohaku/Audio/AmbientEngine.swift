import AVFoundation
import os

/// 環境音を鳴らすエンジン（AVAudioEngine）。
///
/// - 各サウンドは 1 周分を丸ごとメモリに読み込み、AVAudioPlayerNode でループ再生する。
///   ファイルを読み直さないので、つなぎ目にすき間ができない。
/// - 音量は毎フレーム少しずつ目標値に近づける（スライダーやフェードでプツッと鳴らないように）。
/// - 鳴っている音がなくなったら、少し待ってエンジンを止める（電池のため）。
@MainActor
final class AmbientEngine: AudioOutput {
    static let shared = AmbientEngine()

    var onExternalPause: (() -> Void)?
    var onExternalResume: (() -> Void)?

    private final class Track {
        let node = AVAudioPlayerNode()
        let buffer: AVAudioPCMBuffer
        var state: TrackState = .removed
        /// 今の音量と目標の音量
        var current: Float = 0
        var target: Float = 0
        var nodePlaying = false

        init(buffer: AVAudioPCMBuffer) {
            self.buffer = buffer
        }
    }

    private let engine = AVAudioEngine()
    private let log = Logger(subsystem: "Yohaku", category: "audio")
    private let loadQueue = DispatchQueue(label: "yohaku.audio.load", qos: .userInitiated)

    private var tracks: [String: Track] = [:]
    /// 読み込み中のサウンドに対する最新の指示
    private var pending: [String: TrackState] = [:]
    private var loading: Set<String> = []

    private let bell = AVAudioPlayerNode()
    private var bellBuffer: AVAudioPCMBuffer?
    private var bellUntil: TimeInterval = 0

    private var driver: Timer?
    private var lastTick: TimeInterval = 0
    private var idleTask: Task<Void, Never>?
    private var observers: [NSObjectProtocol] = []

    private init() {
        let session = AVAudioSession.sharedInstance()
        do {
            // 他のアプリの音楽と一緒に鳴らせるように。消音スイッチがオンでも鳴る
            try session.setCategory(.playback, mode: .default, options: [.mixWithOthers])
        } catch {
            log.error("setCategory failed: \(error.localizedDescription)")
        }
        engine.attach(bell)
        _ = engine.mainMixerNode
        observe()
    }

    // MARK: - AudioOutput

    func setTrack(_ id: String, _ state: TrackState) {
        if let track = tracks[id] {
            apply(state, to: track)
            return
        }
        switch state {
        case .playing:
            pending[id] = state
            load(id)
        case .paused, .removed:
            pending[id] = nil
        }
    }

    func playBell(volume: Double) {
        if bellBuffer == nil, let url = Bundle.main.resource("bell", ext: "m4a") {
            do {
                let buffer = try Self.decode(url: url, loopFrames: nil)
                engine.connect(bell, to: engine.mainMixerNode, format: buffer.format)
                bellBuffer = buffer
            } catch {
                log.error("bell load failed: \(error.localizedDescription)")
            }
        }
        guard let buffer = bellBuffer, startEngineIfNeeded() else { return }
        bell.stop()
        bell.volume = Float(volume)
        bell.scheduleBuffer(buffer, at: nil, options: [])
        bell.play()
        let seconds = Double(buffer.frameLength) / buffer.format.sampleRate
        bellUntil = now + seconds + 0.5
        scheduleIdleCheck(after: seconds + 1)
    }

    // MARK: - 読み込み

    private func load(_ id: String) {
        guard !loading.contains(id) else { return }
        guard let sound = Catalog.byID[id],
              let url = Bundle.main.resource(id, ext: "m4a") else {
            log.error("missing sound: \(id)")
            pending[id] = nil
            return
        }
        loading.insert(id)
        let frames = sound.loopFrames
        loadQueue.async {
            let result = Result { try Self.decode(url: url, loopFrames: frames) }
            DispatchQueue.main.async {
                MainActor.assumeIsolated {
                    AmbientEngine.shared.finishLoading(id, result)
                }
            }
        }
    }

    private func finishLoading(_ id: String, _ result: Result<AVAudioPCMBuffer, Error>) {
        loading.remove(id)
        let state = pending.removeValue(forKey: id)
        switch result {
        case .failure(let error):
            log.error("load failed \(id): \(error.localizedDescription)")
        case .success(let buffer):
            // 読み込んでいる間に止められていたら捨てる
            guard let state, case .playing = state else { return }
            let track = Track(buffer: buffer)
            engine.attach(track.node)
            engine.connect(track.node, to: engine.mainMixerNode, format: buffer.format)
            track.node.volume = 0
            track.node.scheduleBuffer(buffer, at: nil, options: .loops)
            tracks[id] = track
            apply(state, to: track)
        }
    }

    /// m4a を丸ごと PCM に展開する。ループ素材は 1 周ぴったりの長さにそろえる。
    nonisolated private static func decode(url: URL, loopFrames: Int?) throws -> AVAudioPCMBuffer {
        let file = try AVAudioFile(forReading: url)
        let capacity = AVAudioFrameCount(file.length)
        guard let buffer = AVAudioPCMBuffer(pcmFormat: file.processingFormat, frameCapacity: capacity) else {
            throw CocoaError(.fileReadCorruptFile)
        }
        try file.read(into: buffer)
        if let loopFrames,
           file.processingFormat.sampleRate == Double(Catalog.sampleRate),
           buffer.frameLength > AVAudioFrameCount(loopFrames) {
            buffer.frameLength = AVAudioFrameCount(loopFrames)
        }
        return buffer
    }

    // MARK: - 再生

    private func apply(_ state: TrackState, to track: Track) {
        track.state = state
        switch state {
        case .playing(let volume):
            track.target = Float(max(0, min(1, volume)))
            if !track.nodePlaying {
                guard startEngineIfNeeded() else { return }
                track.node.play()
                track.nodePlaying = true
            }
        case .paused, .removed:
            track.target = 0
        }
        startDriver()
    }

    @discardableResult
    private func startEngineIfNeeded() -> Bool {
        idleTask?.cancel()
        idleTask = nil
        if engine.isRunning { return true }
        do {
            try AVAudioSession.sharedInstance().setActive(true)
            engine.prepare()
            try engine.start()
            return true
        } catch {
            log.error("engine start failed: \(error.localizedDescription)")
            return false
        }
    }

    private var now: TimeInterval { ProcessInfo.processInfo.systemUptime }

    private func startDriver() {
        guard driver == nil else { return }
        lastTick = now
        let timer = Timer(timeInterval: 1.0 / 60.0, repeats: true) { _ in
            MainActor.assumeIsolated {
                AmbientEngine.shared.tick()
            }
        }
        // スライダー操作中も動くように common モードで回す
        RunLoop.main.add(timer, forMode: .common)
        driver = timer
    }

    private func tick() {
        let t = now
        let dt = min(0.1, max(0.001, t - lastTick))
        lastTick = t
        // 時定数 60ms で目標の音量に近づける
        let k = Float(1 - exp(-dt / 0.06))
        var busy = false
        var finished: [String] = []

        for (id, track) in tracks {
            let diff = track.target - track.current
            if abs(diff) < 0.002 {
                track.current = track.target
            } else {
                track.current += diff * k
                busy = true
            }
            track.node.volume = track.current

            guard track.current == 0, track.target == 0 else { continue }
            switch track.state {
            case .paused:
                if track.nodePlaying {
                    track.node.pause()
                    track.nodePlaying = false
                }
            case .removed:
                finished.append(id)
            case .playing:
                break
            }
        }

        for id in finished {
            unload(id)
        }

        if !busy {
            driver?.invalidate()
            driver = nil
            scheduleIdleCheck(after: 2)
        }
    }

    private func unload(_ id: String) {
        guard let track = tracks.removeValue(forKey: id) else { return }
        track.node.stop()
        engine.detach(track.node)
    }

    /// 何も鳴っていなければエンジンを止める
    private func scheduleIdleCheck(after seconds: Double) {
        idleTask?.cancel()
        idleTask = Task { [weak self] in
            try? await Task.sleep(nanoseconds: UInt64(seconds * 1_000_000_000))
            guard let self, !Task.isCancelled else { return }
            let anyPlaying = self.tracks.values.contains { $0.nodePlaying }
            if !anyPlaying, self.now >= self.bellUntil, self.engine.isRunning {
                self.engine.pause()
            }
        }
    }

    /// エンジンが止められたあと、ノードを最初からやり直せる状態に戻す
    private func resetNodes() {
        for track in tracks.values {
            track.node.stop()
            track.node.scheduleBuffer(track.buffer, at: nil, options: .loops)
            track.nodePlaying = false
            track.current = 0
            track.node.volume = 0
        }
    }

    // MARK: - 電話・イヤホン・出力先の変化

    private func observe() {
        let center = NotificationCenter.default
        let session = AVAudioSession.sharedInstance()

        observers.append(center.addObserver(
            forName: AVAudioSession.interruptionNotification, object: session, queue: .main
        ) { note in
            let type = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt
            let options = note.userInfo?[AVAudioSessionInterruptionOptionKey] as? UInt
            MainActor.assumeIsolated {
                AmbientEngine.shared.handleInterruption(type: type, options: options)
            }
        })

        observers.append(center.addObserver(
            forName: AVAudioSession.routeChangeNotification, object: session, queue: .main
        ) { note in
            let reason = note.userInfo?[AVAudioSessionRouteChangeReasonKey] as? UInt
            MainActor.assumeIsolated {
                AmbientEngine.shared.handleRouteChange(reason: reason)
            }
        })

        observers.append(center.addObserver(
            forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main
        ) { _ in
            MainActor.assumeIsolated {
                AmbientEngine.shared.handleConfigurationChange()
            }
        })
    }

    private func handleInterruption(type rawType: UInt?, options rawOptions: UInt?) {
        guard let rawType, let type = AVAudioSession.InterruptionType(rawValue: rawType) else { return }
        switch type {
        case .began:
            resetNodes()
            onExternalPause?()
        case .ended:
            let options = AVAudioSession.InterruptionOptions(rawValue: rawOptions ?? 0)
            if options.contains(.shouldResume) {
                onExternalResume?()
            }
        @unknown default:
            break
        }
    }

    private func handleRouteChange(reason rawReason: UInt?) {
        guard let rawReason, let reason = AVAudioSession.RouteChangeReason(rawValue: rawReason) else { return }
        // イヤホンを外したら止める（いきなりスピーカーから鳴らないように）
        if reason == .oldDeviceUnavailable {
            onExternalPause?()
        }
    }

    /// 出力先のサンプルレートが変わったときなど。エンジンが止まるのでやり直す
    private func handleConfigurationChange() {
        let wasPlaying = tracks.values.filter(\.nodePlaying)
        resetNodes()
        guard !wasPlaying.isEmpty, startEngineIfNeeded() else { return }
        for track in wasPlaying {
            track.node.play()
            track.nodePlaying = true
        }
        startDriver()
    }
}
