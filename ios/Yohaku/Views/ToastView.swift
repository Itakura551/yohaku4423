import SwiftUI
import UIKit

/// 画面上部にふわっと出る短いお知らせ
struct ToastView: View {
    let toast: ToastModel

    var body: some View {
        Text(toast.message)
            .font(.system(size: 14))
            .foregroundStyle(Color.white)
            .padding(.vertical, 9)
            .padding(.horizontal, 18)
            .background(Capsule().fill(Color(red: 20 / 255, green: 24 / 255, blue: 30 / 255).opacity(0.72)))
            .overlay(Capsule().stroke(Color.white.opacity(0.14), lineWidth: 1))
            .opacity(toast.isVisible && !toast.message.isEmpty ? 1 : 0)
            .animation(.easeOut(duration: toast.isVisible ? 0.18 : 0.26), value: toast.isVisible)
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
            .padding(.top, 52)
            .allowsHitTesting(false)
            .accessibilityHidden(!toast.isVisible)
            .onChange(of: toast.message) { _, message in
                // 読み上げ機能を使っている人にもお知らせを伝える
                if toast.isVisible, !message.isEmpty {
                    UIAccessibility.post(notification: .announcement, argument: message)
                }
            }
    }
}
