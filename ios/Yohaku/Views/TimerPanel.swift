import SwiftUI

/// タイマーパネル（下部の時計アイコンから開く）。
/// 4 つのモード（タイマー / 集中 / おやすみ / アラーム）と時間を選んでスタート。
struct TimerPanel: View {
    let timer: TimerModel
    let onClose: () -> Void

    var body: some View {
        ZStack(alignment: .bottom) {
            GeometryReader { geo in
                LinearGradient(
                    stops: [
                        .init(color: .black.opacity(0), location: 0),
                        .init(color: .black.opacity(0.48), location: 0.25),
                        .init(color: .black.opacity(0.64), location: 0.6),
                        .init(color: .black.opacity(0.72), location: 1),
                    ],
                    startPoint: .top,
                    endPoint: .bottom
                )
                .frame(height: geo.size.height * 0.74)
                .frame(maxHeight: .infinity, alignment: .bottom)
            }
            .ignoresSafeArea()
            .allowsHitTesting(false)

            content
        }
    }

    private var content: some View {
        let mode = timer.mode
        let status = timer.status
        let running = status == .running

        return VStack(spacing: 0) {
            PanelHeader(title: mode.label, onClose: onClose)

            HStack(spacing: 0) {
                ForEach(TimerMode.all) { m in
                    modeButton(m, active: m.id == mode.id)
                        .frame(maxWidth: .infinity)
                }
            }
            .frame(maxWidth: 420)
            .padding(.top, 18)

            Text(formatTime(timer.remaining))
                .font(.system(size: 64, weight: .ultraLight))
                .monospacedDigit()
                .tracking(2)
                .foregroundStyle(Color.white)
                .softTextShadow()
                .padding(.top, 20)
                .accessibilityLabel("残り \(formatTime(timer.remaining))")

            Text(running ? "残り時間" : status == .paused ? "一時停止中" : " ")
                .font(.system(size: 12))
                .foregroundStyle(Color.white.opacity(0.7))
                .softTextShadow()
                .padding(.top, 2)

            Group {
                if status == .idle {
                    durationChips(mode)
                } else {
                    Color.clear
                }
            }
            .frame(height: 36)
            .padding(.top, 18)

            HStack(spacing: 18) {
                Button {
                    Haptics.tap()
                    timer.reset()
                } label: {
                    Image(systemName: "arrow.counterclockwise")
                        .font(.system(size: 18, weight: .medium))
                        .foregroundStyle(Color.white)
                        .glassCircle(size: 48)
                }
                .buttonStyle(PressScaleStyle())
                .disabled(status == .idle)
                .opacity(status == .idle ? 0.35 : 1)
                .accessibilityLabel("リセット")

                Button {
                    Haptics.tap()
                    if running {
                        timer.pause()
                    } else {
                        timer.start()
                    }
                } label: {
                    HStack(spacing: 8) {
                        Image(systemName: running ? "pause.fill" : "play.fill")
                            .font(.system(size: 16))
                        Text(running ? "一時停止" : status == .paused ? "再開" : "スタート")
                            .font(.system(size: 16, weight: .semibold))
                    }
                    .foregroundStyle(Color.white)
                    .padding(.horizontal, 28)
                    .frame(minWidth: 150, minHeight: 52)
                    .background(Capsule().fill(Color.white.opacity(0.22)))
                    .overlay(Capsule().stroke(Color.white.opacity(0.35), lineWidth: 1))
                }
                .buttonStyle(PressScaleStyle())

                // 左右のバランス用
                Color.clear.frame(width: 48, height: 48)
            }
            .padding(.top, 20)

            Text(mode.hint)
                .font(.system(size: 12))
                .lineSpacing(4)
                .multilineTextAlignment(.center)
                .foregroundStyle(Color.white.opacity(0.72))
                .softTextShadow()
                .frame(maxWidth: 360)
                .padding(.top, 16)
        }
        .padding(.horizontal, 24)
        .padding(.bottom, 26)
        // 余白をタップしても閉じないように、ここで受け止める。下にスワイプすると閉じる
        .contentShape(Rectangle())
        .onTapGesture {}
        .gesture(
            DragGesture(minimumDistance: 20)
                .onEnded { value in
                    if value.translation.height > 40 { onClose() }
                }
        )
    }

    private func modeButton(_ m: TimerMode, active: Bool) -> some View {
        Button {
            Haptics.tap()
            timer.select(mode: m.id)
        } label: {
            VStack(spacing: 6) {
                Image(systemName: m.symbol)
                    .font(.system(size: 19))
                    .foregroundStyle(Color.white)
                    .softTextShadow()
                    .glassCircle(
                        size: 44,
                        fill: active ? Color.white.opacity(0.28) : Palette.glassFill,
                        stroke: active ? Color.white.opacity(0.6) : Palette.glassStroke
                    )
                Text(m.label)
                    .font(.system(size: 12, weight: active ? .semibold : .regular))
                    .foregroundStyle(active ? Color.white : Color.white.opacity(0.7))
                    .softTextShadow()
            }
            .frame(minWidth: 64)
        }
        .buttonStyle(PressScaleStyle())
        .accessibilityLabel(m.label)
        .accessibilityAddTraits(active ? .isSelected : [])
    }

    /// 時間の選択肢。画面に収まれば中央に並べ、収まらなければ横にスクロール
    private func durationChips(_ mode: TimerMode) -> some View {
        ViewThatFits(in: .horizontal) {
            chipRow(mode)
            ScrollView(.horizontal, showsIndicators: false) {
                chipRow(mode)
            }
        }
    }

    private func chipRow(_ mode: TimerMode) -> some View {
        HStack(spacing: 8) {
            ForEach(mode.durations, id: \.self) { minutes in
                let selected = timer.durationSeconds == minutes * 60
                Button {
                    Haptics.tap()
                    timer.select(minutes: minutes)
                } label: {
                    Text(durationLabel(minutes: minutes))
                        .font(.system(size: 14, weight: selected ? .semibold : .regular))
                        .foregroundStyle(selected ? Color(white: 0.07) : Color.white)
                        .padding(.horizontal, 14)
                        .frame(height: 36)
                        .background(Capsule().fill(selected ? Color.white.opacity(0.9) : Palette.glassFill))
                        .overlay(Capsule().stroke(selected ? Color.white.opacity(0.9) : Palette.glassStroke, lineWidth: 1))
                }
                .buttonStyle(PressScaleStyle())
                .accessibilityAddTraits(selected ? .isSelected : [])
            }
        }
        .padding(.horizontal, 4)
    }
}
