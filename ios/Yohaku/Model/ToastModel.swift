import Foundation
import Observation

/// 画面上部にふわっと出る短いお知らせ
@MainActor
@Observable
final class ToastModel {
    private(set) var message = ""
    private(set) var isVisible = false

    @ObservationIgnored private var hideTask: Task<Void, Never>?

    func show(_ text: String, seconds: Double = 2.2) {
        hideTask?.cancel()
        message = text
        isVisible = true
        hideTask = Task { [weak self] in
            try? await Task.sleep(nanoseconds: UInt64(seconds * 1_000_000_000))
            guard let self, !Task.isCancelled else { return }
            self.isVisible = false
        }
    }
}
