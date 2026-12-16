import Foundation

extension Bundle {
    /// アプリに同梱した音源・映像の場所。Xcode はふつうフォルダ分けをなくして
    /// アプリの直下にコピーするが、フォルダごと入った場合にも見つかるようにしておく。
    func resource(_ name: String, ext: String) -> URL? {
        let folders: [String?] = [nil, "Sounds", "Video", "Resources/Sounds", "Resources/Video"]
        for folder in folders {
            if let url = url(forResource: name, withExtension: ext, subdirectory: folder) {
                return url
            }
        }
        return nil
    }
}
