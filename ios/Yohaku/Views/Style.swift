import SwiftUI
import UIKit

/// 既存デザインの値をまとめたもの
enum Palette {
    /// 透けたガラスのような丸ボタン
    static let glassFill = Color.white.opacity(0.12)
    static let glassStroke = Color.white.opacity(0.12)
    static let textShadow = Color.black.opacity(0.5)
    /// オンのサウンドのまわりの光
    static let glow = Color(red: 0.81, green: 0.89, blue: 1.0)
    /// サウンドミキサーの紺色
    static let mixerTop = Color(red: 13 / 255, green: 25 / 255, blue: 41 / 255).opacity(0.94)
    static let mixerMiddle = Color(red: 14 / 255, green: 27 / 255, blue: 46 / 255).opacity(0.84)
    static let mixerBottom = Color(red: 6 / 255, green: 13 / 255, blue: 24 / 255).opacity(0.92)
}

/// 軽い触覚フィードバック
enum Haptics {
    @MainActor
    static func tap() {
        UISelectionFeedbackGenerator().selectionChanged()
    }
}

/// 押すと少し縮むボタン
struct PressScaleStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .scaleEffect(configuration.isPressed ? 0.94 : 1)
            .opacity(configuration.isPressed ? 0.85 : 1)
            .animation(.easeOut(duration: 0.12), value: configuration.isPressed)
    }
}

extension View {
    /// 明るい映像の上でも文字が読めるように影をつける
    func softTextShadow() -> some View {
        shadow(color: Palette.textShadow, radius: 3, x: 0, y: 2)
    }

    /// ガラスの丸
    func glassCircle(size: CGFloat, fill: Color = Palette.glassFill, stroke: Color = Palette.glassStroke) -> some View {
        frame(width: size, height: size)
            .background(Circle().fill(fill))
            .overlay(Circle().stroke(stroke, lineWidth: 1))
    }
}

extension AnyTransition {
    /// 下から少し浮かび上がる
    static var panel: AnyTransition {
        .opacity.combined(with: .offset(y: 40))
    }
}

/// 右上の × ボタン（押せる範囲は 44pt）
struct CloseButton: View {
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Image(systemName: "xmark")
                .font(.system(size: 12, weight: .bold))
                .foregroundStyle(Color.white)
                .glassCircle(size: 28, fill: Color.white.opacity(0.10))
                .frame(width: 44, height: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(PressScaleStyle())
        .accessibilityLabel("閉じる")
    }
}

/// パネルの見出し（中央にタイトル、右に ×）
struct PanelHeader: View {
    let title: String
    let onClose: () -> Void

    var body: some View {
        VStack(spacing: 0) {
            ZStack {
                Text(title)
                    .font(.system(size: 16, weight: .semibold))
                    .foregroundStyle(Color.white.opacity(0.92))
                    .softTextShadow()
                    .accessibilityAddTraits(.isHeader)
                HStack {
                    Spacer()
                    CloseButton(action: onClose)
                        .padding(.trailing, -8)
                }
            }
            .frame(height: 44)
            Rectangle()
                .fill(Color.white.opacity(0.18))
                .frame(height: 1)
                .padding(.top, 2)
        }
        .frame(maxWidth: 480)
    }
}
