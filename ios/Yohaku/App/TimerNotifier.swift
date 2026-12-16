import Foundation
import UserNotifications

/// タイマーの終了を通知でも知らせる。
/// アプリが前面にあるときは通知は表示されず、アプリ内の風鈴やトーストだけになる。
@MainActor
enum TimerNotifier {
    private static let identifier = "yohaku.timer"
    /// 予約し直したり取り消したりしたあとに、古い予約が遅れて登録されないように
    private static var generation = 0

    private struct Content {
        let title: String
        let body: String
        let sound: Bool
    }

    private static func content(for mode: TimerModeID) -> Content? {
        switch mode {
        case .timer:
            return Content(title: "Yohaku", body: "タイマーが終了しました", sound: false)
        case .focus:
            return Content(title: "集中タイム終了", body: "おつかれさまでした 🍵", sound: true)
        case .alarm:
            return Content(title: "おはようございます ☀️", body: "アラームの時間です", sound: true)
        case .sleep:
            // 寝ている人を通知で起こさない
            return nil
        }
    }

    static func schedule(mode: TimerModeID, at date: Date) {
        cancel()
        guard let content = content(for: mode) else { return }
        let token = generation
        let center = UNUserNotificationCenter.current()
        center.requestAuthorization(options: [.alert, .sound]) { granted, _ in
            guard granted else { return }
            DispatchQueue.main.async {
                MainActor.assumeIsolated {
                    guard token == generation else { return }
                    let request = UNMutableNotificationContent()
                    request.title = content.title
                    request.body = content.body
                    if content.sound { request.sound = .default }
                    let interval = max(1, date.timeIntervalSinceNow)
                    let trigger = UNTimeIntervalNotificationTrigger(timeInterval: interval, repeats: false)
                    UNUserNotificationCenter.current().add(
                        UNNotificationRequest(identifier: identifier, content: request, trigger: trigger)
                    )
                }
            }
        }
    }

    static func cancel() {
        generation += 1
        UNUserNotificationCenter.current().removePendingNotificationRequests(withIdentifiers: [identifier])
    }
}
