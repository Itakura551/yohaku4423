import SwiftUI

enum Panel: Equatable {
    case timer, mixes
}

/// ホーム画面。全面に森の映像を流し、スワイプで操作する。
///
/// - タップ：操作ボタンの表示/非表示（パネル表示中は閉じる）
/// - 上スワイプ：操作ボタン
/// - 下スワイプ：サウンドミキサー（パネル表示中は閉じる）
struct HomeView: View {
    @State private var model = AppModel(output: AmbientEngine.shared)
    @State private var video = BackgroundVideo()

    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.accessibilityVoiceOverEnabled) private var voiceOverEnabled

    @State private var controlsVisible = false
    @State private var mixerOpen = false
    @State private var focusSearch = false
    @State private var panel: Panel?
    @State private var hintVisible = true
    @State private var dragHandled = false

    private var controlsShown: Bool { controlsVisible && panel == nil && !mixerOpen }
    private var hintShown: Bool { hintVisible && !mixerOpen && panel == nil && !controlsVisible }

    var body: some View {
        GeometryReader { geo in
            let insets = geo.safeAreaInsets
            let screen = CGSize(
                width: geo.size.width + insets.leading + insets.trailing,
                height: geo.size.height + insets.top + insets.bottom
            )

            ZStack {
                VideoBackdrop(video: video)
                    .ignoresSafeArea()
                    .accessibilityHidden(true)

                // ボタンなどが反応しなかった場所のタッチは、ここで受け取る
                Color.clear
                    .contentShape(Rectangle())
                    .ignoresSafeArea()
                    .gesture(backgroundGesture)
                    .accessibilityHidden(true)

                topBar
                    .zIndex(5)

                if hintShown {
                    hint
                        .transition(.opacity)
                        .zIndex(6)
                }

                if controlsShown {
                    ControlsOverlay(
                        model: model,
                        screen: screen,
                        safeBottom: insets.bottom,
                        onSearch: { openMixer(search: true) },
                        onTimer: { openPanel(.timer) },
                        onMixes: { openPanel(.mixes) }
                    )
                    .ignoresSafeArea()
                    .transition(.opacity)
                    .zIndex(10)
                }

                if panel == .timer {
                    TimerPanel(timer: model.timer, onClose: closePanel)
                        .transition(.panel)
                        .zIndex(20)
                }

                if panel == .mixes {
                    MixesSheet(model: model, onClose: closePanel)
                        .transition(.panel)
                        .zIndex(20)
                }

                ToastView(toast: model.toast)
                    .zIndex(25)

                if mixerOpen {
                    SoundMixerView(mixer: model.mixer, focusSearch: focusSearch, onClose: closeMixer)
                        .transition(.move(edge: .top).combined(with: .opacity))
                        .zIndex(30)
                }
            }
        }
        .background(Color.black)
        .tint(.white)
        .persistentSystemOverlays(.hidden)
        .onAppear {
            video.play()
            // 読み上げ機能を使っている場合は、操作ボタンを最初から出しておく
            if voiceOverEnabled { controlsVisible = true }
        }
        .task {
            try? await Task.sleep(nanoseconds: 6_500_000_000)
            hideHint()
        }
        .onChange(of: scenePhase) { _, phase in
            switch phase {
            case .active:
                model.timer.refresh()
                if model.mixer.isPlaying { video.play() }
            case .background:
                // 裏に回ったら映像だけ止める（環境音は鳴り続ける）
                video.pause()
            default:
                break
            }
        }
        .onChange(of: model.mixer.isPlaying) { _, playing in
            if playing { video.play() } else { video.pause() }
        }
        .onChange(of: model.timer.endAt) { _, endAt in
            if let endAt {
                TimerNotifier.schedule(mode: model.timer.mode.id, at: endAt)
            } else {
                TimerNotifier.cancel()
            }
        }
    }

    // MARK: - 部品

    private var topBar: some View {
        HStack(alignment: .top) {
            Text("Yohaku")
                .font(.system(size: 15, weight: .semibold))
                .tracking(1)
                .foregroundStyle(Color.white)
                .shadow(color: .black.opacity(0.6), radius: 1, x: 0, y: 1)
                .padding(.top, 16)
                .padding(.leading, 16)
                .allowsHitTesting(false)
                .accessibilityAddTraits(.isHeader)

            Spacer()

            // 右上：再生中のサウンド・タイマー残り時間
            HStack(spacing: 8) {
                if !model.mixer.mix.isEmpty {
                    Button {
                        openMixer()
                    } label: {
                        Text(model.mixer.mix.emojis.prefix(4).joined(separator: " "))
                            .font(.system(size: 13))
                            .pillBadge()
                    }
                    .buttonStyle(PressScaleStyle())
                    .accessibilityLabel("サウンドミキサーを開く")
                }
                if model.timer.status != .idle {
                    Button {
                        openPanel(.timer)
                    } label: {
                        HStack(spacing: 5) {
                            Image(systemName: model.timer.status == .running ? model.timer.mode.symbol : "pause.fill")
                                .font(.system(size: 12))
                            Text(formatTime(model.timer.remaining))
                                .font(.system(size: 13))
                                .monospacedDigit()
                        }
                        .pillBadge()
                    }
                    .buttonStyle(PressScaleStyle())
                    .accessibilityLabel("タイマーを開く、残り \(formatTime(model.timer.remaining))")
                }
            }
            .padding(.top, 10)
            .padding(.trailing, 12)
        }
        .frame(maxHeight: .infinity, alignment: .top)
    }

    private var hint: some View {
        Text("↑ スワイプで操作　・　↓ スワイプでサウンド")
            .font(.system(size: 13))
            .tracking(0.5)
            .foregroundStyle(Color.white.opacity(0.85))
            .softTextShadow()
            .frame(maxHeight: .infinity, alignment: .bottom)
            .padding(.bottom, 40)
            .allowsHitTesting(false)
    }

    // MARK: - 画面全体のタッチ

    private var backgroundGesture: some Gesture {
        DragGesture(minimumDistance: 0)
            .onChanged { value in
                guard !dragHandled else { return }
                let dx = value.translation.width
                let dy = value.translation.height
                if panel != nil {
                    if dy > 40 {
                        dragHandled = true
                        closePanel()
                    }
                    return
                }
                guard abs(dy) > abs(dx) * 1.2 else { return }
                if dy > 28 {
                    dragHandled = true
                    openMixer()
                } else if dy < -20 {
                    dragHandled = true
                    showControls()
                }
            }
            .onEnded { value in
                let tapped = !dragHandled
                    && abs(value.translation.width) < 10
                    && abs(value.translation.height) < 10
                dragHandled = false
                if tapped { backgroundTapped() }
            }
    }

    // MARK: - 操作

    private func hideHint() {
        guard hintVisible else { return }
        withAnimation(.easeOut(duration: 0.5)) { hintVisible = false }
    }

    private func openMixer(search: Bool = false) {
        hideHint()
        focusSearch = search
        withAnimation(.easeOut(duration: 0.3)) {
            panel = nil
            mixerOpen = true
        }
    }

    private func closeMixer() {
        withAnimation(.easeIn(duration: 0.26)) { mixerOpen = false }
        focusSearch = false
    }

    private func showControls() {
        hideHint()
        withAnimation(.easeOut(duration: 0.22)) { controlsVisible = true }
    }

    private func openPanel(_ p: Panel) {
        Haptics.tap()
        hideHint()
        withAnimation(.easeOut(duration: 0.24)) { panel = p }
    }

    private func closePanel() {
        withAnimation(.easeIn(duration: 0.2)) { panel = nil }
    }

    private func backgroundTapped() {
        hideHint()
        withAnimation(.easeInOut(duration: 0.22)) {
            if panel != nil {
                panel = nil
            } else {
                controlsVisible.toggle()
            }
        }
    }
}

private extension View {
    /// 右上の小さな丸いラベル
    func pillBadge() -> some View {
        foregroundStyle(Color.white)
            .padding(.horizontal, 11)
            .frame(height: 30)
            .background(Capsule().fill(Color.black.opacity(0.25)))
            .overlay(Capsule().stroke(Palette.glassStroke, lineWidth: 1))
    }
}
