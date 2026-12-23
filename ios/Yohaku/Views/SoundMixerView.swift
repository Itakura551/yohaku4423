import SwiftUI

/// 下スワイプで上から降りてくるサウンドミキサー。
/// タップでオン/オフ、オンの音は下のスライダーで音量を調整。複数同時に鳴らせる。
struct SoundMixerView: View {
    let mixer: Mixer
    let focusSearch: Bool
    let onClose: () -> Void

    @State private var filter: SoundFilter = .all
    @State private var query = ""
    @FocusState private var searchFocused: Bool

    private let horizontalPadding: CGFloat = 20
    private let gap: CGFloat = 14

    var body: some View {
        GeometryReader { geo in
            let contentWidth = min(geo.size.width, 520) - horizontalPadding * 2
            let cell = ((contentWidth - gap * 2) / 3).rounded(.down)
            let button = min(cell - 8, 104)
            let list = Catalog.sounds.filter { filter.includes($0) && $0.matches(query) }

            VStack(spacing: 0) {
                header
                    .padding(.top, 6)
                searchBox
                    .padding(.top, 8)
                    .padding(.horizontal, horizontalPadding)
                filterTabs
                    .padding(.top, 14)

                ScrollView {
                    LazyVGrid(
                        columns: Array(repeating: GridItem(.fixed(cell), spacing: gap), count: 3),
                        spacing: 14
                    ) {
                        ForEach(list) { sound in
                            SoundCell(
                                sound: sound,
                                volume: mixer.mix[sound.id],
                                size: button,
                                onToggle: {
                                    Haptics.tap()
                                    mixer.toggle(sound.id)
                                },
                                onVolume: { mixer.setVolume(sound.id, $0) }
                            )
                        }
                    }
                    .padding(.top, 22)
                    .padding(.bottom, 12)

                    if list.isEmpty {
                        Text("「\(query)」に合うサウンドが見つかりませんでした")
                            .font(.system(size: 14))
                            .foregroundStyle(Color.white.opacity(0.6))
                            .multilineTextAlignment(.center)
                            .padding(.horizontal, horizontalPadding)
                            .padding(.top, 8)
                    }
                }
                .scrollDismissesKeyboard(.interactively)

                footer
            }
            .frame(maxWidth: 520)
            .frame(maxWidth: .infinity)
        }
        .background {
            LinearGradient(
                stops: [
                    .init(color: Palette.mixerTop, location: 0),
                    .init(color: Palette.mixerMiddle, location: 0.5),
                    .init(color: Palette.mixerBottom, location: 1),
                ],
                startPoint: .top,
                endPoint: .bottom
            )
            .ignoresSafeArea()
        }
        .task {
            guard focusSearch else { return }
            try? await Task.sleep(nanoseconds: 350_000_000)
            searchFocused = true
        }
    }

    /// 見出しや下の取っ手を上にスワイプすると閉じる
    private var swipeUpToClose: some Gesture {
        DragGesture(minimumDistance: 10)
            .onEnded { value in
                if value.translation.height < -30, abs(value.translation.height) > abs(value.translation.width) {
                    onClose()
                }
            }
    }

    private var header: some View {
        ZStack {
            Text("サウンドミキサー")
                .font(.system(size: 18, weight: .semibold))
                .foregroundStyle(Color.white.opacity(0.95))
                .accessibilityAddTraits(.isHeader)
            HStack {
                Spacer()
                CloseButton(action: onClose)
                    .padding(.trailing, 16)
            }
        }
        .frame(height: 44)
        .contentShape(Rectangle())
        .gesture(swipeUpToClose)
    }

    private var searchBox: some View {
        HStack(spacing: 10) {
            Image(systemName: "magnifyingglass")
                .font(.system(size: 16))
                .foregroundStyle(Color.white.opacity(0.6))
            TextField(
                "サウンドを検索",
                text: $query,
                prompt: Text("サウンドを検索（例：あめ、海）").foregroundStyle(Color.white.opacity(0.45))
            )
            .font(.system(size: 15))
            .foregroundStyle(Color.white)
            .tint(.white)
            .focused($searchFocused)
            .submitLabel(.search)
            .autocorrectionDisabled()
            .textInputAutocapitalization(.never)
            if !query.isEmpty {
                Button {
                    query = ""
                } label: {
                    Image(systemName: "xmark.circle.fill")
                        .font(.system(size: 16))
                        .foregroundStyle(Color.white.opacity(0.6))
                        .frame(width: 32, height: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel("検索をクリア")
            }
        }
        .padding(.horizontal, 14)
        .frame(height: 44)
        .background(RoundedRectangle(cornerRadius: 12).fill(Color.white.opacity(0.08)))
    }

    private var filterTabs: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(SoundFilter.allCases) { f in
                    Button {
                        Haptics.tap()
                        filter = f
                    } label: {
                        Text(f.label)
                            .font(.system(size: 14))
                            .foregroundStyle(Color.white)
                            .padding(.vertical, 9)
                            .padding(.horizontal, 16)
                            .background(Capsule().fill(Color.white.opacity(filter == f ? 0.2 : 0.08)))
                    }
                    .buttonStyle(PressScaleStyle())
                    .accessibilityAddTraits(filter == f ? .isSelected : [])
                }
            }
            .padding(.horizontal, horizontalPadding)
        }
    }

    private var footer: some View {
        VStack(spacing: 0) {
            Rectangle()
                .fill(Color.white.opacity(0.12))
                .frame(height: 0.5)
            Group {
                if mixer.mix.isEmpty {
                    Text("好きな音をタップして重ねてみましょう")
                        .font(.system(size: 13))
                        .foregroundStyle(Color.white.opacity(0.6))
                        .frame(maxWidth: .infinity)
                } else {
                    HStack {
                        Text("再生中　\(mixer.mix.emojis.joined(separator: " "))")
                            .font(.system(size: 14))
                            .foregroundStyle(Color.white)
                            .lineLimit(1)
                        Spacer(minLength: 12)
                        Button {
                            Haptics.tap()
                            mixer.stopAll()
                        } label: {
                            HStack(spacing: 6) {
                                Image(systemName: "stop.fill")
                                    .font(.system(size: 10))
                                Text("すべて停止")
                                    .font(.system(size: 13))
                            }
                            .foregroundStyle(Color.white)
                            .padding(.vertical, 7)
                            .padding(.horizontal, 12)
                            .background(Capsule().fill(Color.white.opacity(0.12)))
                        }
                        .buttonStyle(PressScaleStyle())
                    }
                }
            }
            .frame(minHeight: 34)
            .padding(.top, 10)
            .padding(.horizontal, horizontalPadding)

            VStack(spacing: 1) {
                Image(systemName: "chevron.up")
                    .font(.system(size: 14, weight: .semibold))
                Text("上にスワイプで閉じる")
                    .font(.system(size: 11))
            }
            .foregroundStyle(Color.white.opacity(0.5))
            .padding(.top, 6)
            .padding(.bottom, 4)
            .accessibilityHidden(true)
        }
        .contentShape(Rectangle())
        .gesture(swipeUpToClose)
    }
}

/// サウンド 1 つ分（丸いボタン・名前・音量スライダー）
private struct SoundCell: View {
    let sound: Sound
    let volume: Double?
    let size: CGFloat
    let onToggle: () -> Void
    let onVolume: (Double) -> Void

    var body: some View {
        let on = volume != nil
        VStack(spacing: 0) {
            Button(action: onToggle) {
                Text(sound.emoji)
                    .font(.system(size: (size * 0.4).rounded()))
                    .opacity(on ? 1 : 0.85)
                    .frame(width: size, height: size)
                    .background(Circle().fill(Color.white.opacity(on ? 0.22 : 0.08)))
                    .overlay(Circle().stroke(Color.white.opacity(on ? 0.65 : 0.06), lineWidth: 1.5))
                    .shadow(color: on ? Palette.glow.opacity(0.45) : .clear, radius: 7)
            }
            .buttonStyle(PressScaleStyle())
            .accessibilityLabel(sound.label)
            .accessibilityValue(on ? "オン" : "オフ")
            .accessibilityAddTraits(on ? .isSelected : [])

            Text(sound.label)
                .font(.system(size: 14, weight: on ? .semibold : .regular))
                .foregroundStyle(on ? Color.white : Color.white.opacity(0.8))
                .lineLimit(1)
                .minimumScaleFactor(0.75)
                .padding(.top, 10)
                .accessibilityHidden(true)

            Slider(
                value: Binding(get: { volume ?? 0 }, set: { onVolume($0) }),
                in: 0...1
            )
            .tint(Color.white.opacity(0.9))
            .frame(width: min(size, 96))
            .opacity(on ? 1 : 0)
            .disabled(!on)
            .accessibilityLabel("\(sound.label)の音量")
            .accessibilityHidden(!on)
        }
        .animation(.easeOut(duration: 0.15), value: on)
    }
}
