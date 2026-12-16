import SwiftUI

/// 上スワイプで出る操作ボタン（影のグラデーション＋再生コントロール＋下の小アイコン）
struct ControlsOverlay: View {
    let model: AppModel
    /// 画面全体の大きさ（セーフエリアを含む）
    let screen: CGSize
    let safeBottom: CGFloat
    let onSearch: () -> Void
    let onTimer: () -> Void
    let onMixes: () -> Void

    var body: some View {
        let overlayHeight = (screen.height * 0.54).rounded()
        let controlsBottom = (overlayHeight * 0.3).rounded()
        let favorite = model.currentFavorite != nil

        ZStack(alignment: .bottom) {
            // 画面下半分のグラデーション影
            LinearGradient(
                stops: [
                    .init(color: .black.opacity(0), location: 0),
                    .init(color: .black.opacity(0.2), location: 0.58),
                    .init(color: .black.opacity(0.2), location: 0.78),
                    .init(color: .black.opacity(0), location: 1),
                ],
                startPoint: .top,
                endPoint: .bottom
            )
            .frame(height: overlayHeight)
            .allowsHitTesting(false)

            // アイコン行用の下部影
            LinearGradient(colors: [.black.opacity(0.18), .black.opacity(0)], startPoint: .top, endPoint: .bottom)
                .frame(height: (overlayHeight * 0.6).rounded())
                .allowsHitTesting(false)

            Text(model.mixName ?? "下にスワイプしてサウンドを選ぶ")
                .font(.system(size: 15))
                .tracking(1)
                .foregroundStyle(Color.white.opacity(0.9))
                .lineLimit(1)
                .softTextShadow()
                .padding(.horizontal, 32)
                .padding(.bottom, controlsBottom + 98)
                .allowsHitTesting(false)

            // 再生コントロール（中央）：⏮ ⏭ はおすすめミックスの切り替え
            HStack(spacing: 0) {
                sideButton(symbol: "backward.end.fill", label: "前のミックス") { model.stepPreset(-1) }
                Button {
                    Haptics.tap()
                    model.togglePlay()
                } label: {
                    Image(systemName: model.mixer.isPlaying ? "pause.fill" : "play.fill")
                        .font(.system(size: 30))
                        .foregroundStyle(Color.white)
                        .softTextShadow()
                        .glassCircle(size: 80, fill: Color.white.opacity(0.18), stroke: Color.white.opacity(0.16))
                }
                .buttonStyle(PressScaleStyle())
                .padding(.horizontal, 24)
                .accessibilityLabel(model.mixer.isPlaying ? "一時停止" : "再生")
                sideButton(symbol: "forward.end.fill", label: "次のミックス") { model.stepPreset(1) }
            }
            .padding(.bottom, controlsBottom)

            // 下部の小アイコン群
            HStack {
                smallButton(symbol: "magnifyingglass", label: "サウンドを検索", action: onSearch)
                Spacer()
                smallButton(symbol: "clock", label: "タイマー", action: onTimer)
                Spacer()
                smallButton(symbol: "list.bullet", label: "ミックス一覧", action: onMixes)
                Spacer()
                smallButton(
                    symbol: favorite ? "heart.fill" : "heart",
                    label: favorite ? "お気に入りから外す" : "お気に入りに保存",
                    tint: favorite ? Color(red: 1, green: 0.62, blue: 0.69) : .white
                ) {
                    model.toggleFavorite()
                }
            }
            .padding(.horizontal, 24)
            .padding(.bottom, max(56, safeBottom + 28))
        }
        .frame(width: screen.width, height: screen.height, alignment: .bottom)
    }

    private func sideButton(symbol: String, label: String, action: @escaping () -> Void) -> some View {
        Button {
            Haptics.tap()
            action()
        } label: {
            Image(systemName: symbol)
                .font(.system(size: 22))
                .foregroundStyle(Color.white)
                .glassCircle(size: 54, fill: Color.white.opacity(0.14))
        }
        .buttonStyle(PressScaleStyle())
        .padding(.horizontal, 20)
        .accessibilityLabel(label)
    }

    private func smallButton(symbol: String, label: String, tint: Color = .white, action: @escaping () -> Void) -> some View {
        Button {
            Haptics.tap()
            action()
        } label: {
            Image(systemName: symbol)
                .font(.system(size: 19))
                .foregroundStyle(tint)
                .glassCircle(size: 44)
        }
        .buttonStyle(PressScaleStyle())
        .accessibilityLabel(label)
    }
}
