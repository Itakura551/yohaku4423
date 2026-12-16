import AVFoundation
import SwiftUI
import UIKit

/// 背景の森の映像（音なしでくり返し再生）
@MainActor
final class BackgroundVideo {
    let player = AVQueuePlayer()
    private var looper: AVPlayerLooper?

    /// 映像ファイルがあるか（Git LFS から取得できていないと、中身のない小さなファイルになる）
    let isAvailable: Bool

    init() {
        player.isMuted = true
        // 寝るときは普通に画面が消えるように
        player.preventsDisplaySleepDuringVideoPlayback = false
        player.allowsExternalPlayback = false

        guard let url = Bundle.main.resource("kesiki", ext: "mp4"),
              let size = (try? url.resourceValues(forKeys: [.fileSizeKey]))?.fileSize,
              size > 100_000 else {
            isAvailable = false
            return
        }
        isAvailable = true
        looper = AVPlayerLooper(player: player, templateItem: AVPlayerItem(url: url))
    }

    func play() {
        guard isAvailable else { return }
        player.play()
    }

    func pause() {
        player.pause()
    }
}

/// AVPlayerLayer を画面いっぱいに（はみ出す分は切り抜いて）表示する
struct VideoLayerView: UIViewRepresentable {
    let player: AVPlayer

    final class PlayerView: UIView {
        override class var layerClass: AnyClass { AVPlayerLayer.self }
        var playerLayer: AVPlayerLayer { layer as! AVPlayerLayer }
    }

    func makeUIView(context: Context) -> PlayerView {
        let view = PlayerView()
        view.backgroundColor = .clear
        view.isUserInteractionEnabled = false
        view.playerLayer.player = player
        view.playerLayer.videoGravity = .resizeAspectFill
        return view
    }

    func updateUIView(_ uiView: PlayerView, context: Context) {}
}

/// 映像と、映像が読み込めないとき用の夜の森っぽいグラデーション
struct VideoBackdrop: View {
    let video: BackgroundVideo

    var body: some View {
        ZStack {
            LinearGradient(
                colors: [
                    Color(red: 0.05, green: 0.10, blue: 0.09),
                    Color(red: 0.03, green: 0.06, blue: 0.08),
                    Color.black,
                ],
                startPoint: .top,
                endPoint: .bottom
            )
            if video.isAvailable {
                VideoLayerView(player: video.player)
            }
        }
    }
}
