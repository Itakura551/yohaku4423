import SwiftUI

@main
struct YohakuApp: App {
    var body: some Scene {
        WindowGroup {
            HomeView()
                .preferredColorScheme(.dark)
                .statusBarHidden(false)
        }
    }
}
