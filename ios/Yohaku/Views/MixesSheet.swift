import SwiftUI

/// ミックス一覧（お気に入り＋おすすめ）。下部のリストアイコンから開く。
struct MixesSheet: View {
    let model: AppModel
    let onClose: () -> Void

    var body: some View {
        GeometryReader { geo in
            ZStack(alignment: .bottom) {
                LinearGradient(
                    stops: [
                        .init(color: .black.opacity(0), location: 0),
                        .init(color: .black.opacity(0.62), location: 0.2),
                        .init(color: .black.opacity(0.8), location: 1),
                    ],
                    startPoint: .top,
                    endPoint: .bottom
                )
                .frame(height: (geo.size.height + geo.safeAreaInsets.bottom) * 0.86)
                .offset(y: geo.safeAreaInsets.bottom)
                .allowsHitTesting(false)

                VStack(spacing: 0) {
                    PanelHeader(title: "ミックス", onClose: onClose)
                    ScrollView {
                        list
                            .frame(maxWidth: 480)
                            .frame(maxWidth: .infinity)
                    }
                }
                .padding(.horizontal, 24)
                .padding(.bottom, 16)
                .frame(height: geo.size.height * 0.72)
                // 余白をタップしても閉じないように、ここで受け止める
                .contentShape(Rectangle())
                .onTapGesture {}
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottom)
        }
    }

    private var list: some View {
        let current = model.mixer.mix
        let favorites = model.favorites.items

        return VStack(alignment: .leading, spacing: 8) {
            sectionTitle("お気に入り")
            if favorites.isEmpty {
                Text("\(Image(systemName: "heart")) をタップすると、今鳴らしているミックスをここに保存できます")
                    .font(.system(size: 13))
                    .lineSpacing(4)
                    .foregroundStyle(Color.white.opacity(0.6))
            } else {
                ForEach(favorites) { favorite in
                    MixRow(
                        title: favorite.name,
                        mix: favorite.mix,
                        active: favorite.mix.isSame(as: current),
                        onTap: {
                            Haptics.tap()
                            model.apply(favorite.mix, name: favorite.name)
                        },
                        onDelete: {
                            Haptics.tap()
                            withAnimation { model.favorites.remove(favorite.id) }
                        }
                    )
                }
            }

            sectionTitle("おすすめ")
                .padding(.top, 14)
            ForEach(Catalog.presets) { preset in
                MixRow(
                    title: preset.name,
                    mix: preset.mix,
                    active: preset.mix.isSame(as: current),
                    onTap: {
                        Haptics.tap()
                        model.apply(preset.mix, name: preset.name)
                    },
                    onDelete: nil
                )
            }
        }
        .padding(.top, 14)
        .padding(.bottom, 8)
    }

    private func sectionTitle(_ text: String) -> some View {
        Text(text)
            .font(.system(size: 12))
            .tracking(1)
            .foregroundStyle(Color.white.opacity(0.65))
            .softTextShadow()
            .accessibilityAddTraits(.isHeader)
    }
}

private struct MixRow: View {
    let title: String
    let mix: Mix
    let active: Bool
    let onTap: () -> Void
    let onDelete: (() -> Void)?

    var body: some View {
        HStack(spacing: 0) {
            Button(action: onTap) {
                HStack(spacing: 0) {
                    HStack(spacing: 2) {
                        ForEach(Array(mix.emojis.prefix(3)), id: \.self) { emoji in
                            Text(emoji).font(.system(size: 18))
                        }
                    }
                    .frame(width: 74, alignment: .leading)

                    VStack(alignment: .leading, spacing: 2) {
                        Text(title)
                            .font(.system(size: 15, weight: .semibold))
                            .foregroundStyle(Color.white)
                            .lineLimit(1)
                        Text(mix.labels.joined(separator: "・"))
                            .font(.system(size: 12))
                            .foregroundStyle(Color.white.opacity(0.6))
                            .lineLimit(1)
                    }
                    Spacer(minLength: 8)
                    if active {
                        Image(systemName: "speaker.wave.2.fill")
                            .font(.system(size: 15))
                            .foregroundStyle(Color.white)
                            .accessibilityLabel("再生中")
                    }
                }
                .padding(.vertical, 10)
                .padding(.leading, 12)
                .padding(.trailing, onDelete == nil ? 12 : 4)
                .contentShape(Rectangle())
            }
            .buttonStyle(PressScaleStyle())

            if let onDelete {
                Button(action: onDelete) {
                    Image(systemName: "trash")
                        .font(.system(size: 15))
                        .foregroundStyle(Color.white.opacity(0.6))
                        .frame(width: 44, height: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel("\(title)をお気に入りから削除")
            }
        }
        .background(RoundedRectangle(cornerRadius: 14).fill(Color.white.opacity(active ? 0.18 : 0.08)))
        .overlay(RoundedRectangle(cornerRadius: 14).stroke(Color.white.opacity(active ? 0.4 : 0.06), lineWidth: 1))
    }
}
