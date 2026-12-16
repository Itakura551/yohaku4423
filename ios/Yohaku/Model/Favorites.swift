import Foundation
import Observation

struct Favorite: Identifiable, Codable, Equatable, Sendable {
    let id: String
    var name: String
    var mix: Mix
}

/// お気に入りミックス（端末内に保存）
@MainActor
@Observable
final class FavoritesStore {
    private(set) var items: [Favorite] = []

    private let defaults: UserDefaults
    private let key = "yohaku.favorites.v1"

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
        if let data = defaults.data(forKey: key),
           let saved = try? JSONDecoder().decode([Favorite].self, from: data) {
            items = saved
        }
    }

    func add(_ mix: Mix) {
        items.insert(Favorite(id: UUID().uuidString, name: mix.title, mix: mix), at: 0)
        save()
    }

    func remove(_ id: String) {
        items.removeAll { $0.id == id }
        save()
    }

    func find(_ mix: Mix) -> Favorite? {
        items.first { $0.mix.isSame(as: mix) }
    }

    private func save() {
        if let data = try? JSONEncoder().encode(items) {
            defaults.set(data, forKey: key)
        }
    }
}
