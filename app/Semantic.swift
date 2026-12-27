import Cocoa

/// Поиск по смыслу через DigUp (com.abdurrahim.DigUp): его готовый индекс и модель EmbeddingGemma, всё на этом Mac.
/// Заметки в git-папках (как база Tolaria) DigUp держит в индексе кода — их ищем запросом «code: …»,
/// обычные папки — в общем индексе. Оба поиска идут параллельно, остаётся только то, что лежит в открытой папке.
enum Semantic {
    static let digupID = "com.abdurrahim.DigUp"

    static var helper: String? {
        guard let app = NSWorkspace.shared.urlForApplication(withBundleIdentifier: digupID) else { return nil }
        let p = app.appendingPathComponent("Contents/Helpers/digup").path
        return FileManager.default.isExecutableFile(atPath: p) ? p : nil
    }

    /// Папки, которые DigUp читает (его настройки «Папки» и «Код»)
    static func roots() -> [String] {
        let d = UserDefaults(suiteName: digupID)
        return (d?.stringArray(forKey: "roots") ?? []) + (d?.stringArray(forKey: "codeRoots") ?? [])
    }
    static func covers(_ folder: String, _ roots: [String]) -> Bool {
        roots.contains { folder == $0 || folder.hasPrefix($0.hasSuffix("/") ? $0 : $0 + "/") }
    }

    /// Убирает из отрывка служебные строки заметки: поля frontmatter, «---», скобки ссылок
    static let fmKey = try! NSRegularExpression(pattern: #"(?:^|\s)_?[a-z][a-z_]*:\s*(?:"[^"]*"|\[\[[^\]]*\]\]|[^\s]*)"#)
    static func clean(_ s: String) -> String {
        var t = s
        // отрывок попал на frontmatter: берём текст после заголовка, а если его нет — то, что до полей
        if let r = t.range(of: "type: ") {
            if let h = t.range(of: "# ", range: r.upperBound..<t.endIndex) { t = String(t[h.upperBound...]) }
            else { t = String(t[..<r.lowerBound]) }
        }
        t = t.replacingOccurrences(of: "---", with: " ")
        t = fmKey.stringByReplacingMatches(in: t, range: NSRange(t.startIndex..., in: t), withTemplate: " ")
        t = t.replacingOccurrences(of: "[[", with: "").replacingOccurrences(of: "]]", with: "").replacingOccurrences(of: "# ", with: "")
        t = t.replacingOccurrences(of: #"\s+"#, with: " ", options: .regularExpression)
        return t.trimmingCharacters(in: CharacterSet(charactersIn: " …."))
    }

    /// Единственное, о чём «Граф» просит DigUp. Индексацию он не запускает: ею управляет только сам DigUp,
    /// иначе его пауза и исключения папок не действуют. Поэтому другой команды здесь нет, а Process() вне runDigUp запрещён линтером.
    struct DigUpSearch {
        let query: String
        var arguments: [String] { ["search", query, "-n", "80", "--zgate", "0.5", "--json"] }
    }
    private static func runDigUp(_ helper: String, _ search: DigUpSearch) -> Data? {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: helper)
        p.arguments = search.arguments
        let out = Pipe(); p.standardOutput = out; p.standardError = FileHandle.nullDevice
        lock.lock(); running.append(p); lock.unlock()
        do { try p.run() } catch { return nil }
        let data = out.fileHandleForReading.readDataToEndOfFile()
        p.waitUntilExit()
        return p.terminationReason == .exit ? data : nil
    }

    struct Hit { let path: String; let score: Double; let excerpt: String }

    private static var running: [Process] = []
    private static let lock = NSLock()

    /// Ответ: nil — DigUp недоступен (ищем по названиям), иначе найденное и пояснение
    static func search(_ query: String, in folder: String, helper: String? = Semantic.helper, roots: [String] = Semantic.roots(),
                       done: @escaping ([[String: Any]]?, String) -> Void) {
        guard let helper else { done(nil, "DigUp не найден — ищу по названиям заметок"); return }
        guard covers(folder, roots) else { done(nil, "Эта папка не подключена к DigUp — ищу по названиям. Добавьте её в DigUp → Настройки → Папки."); return }
        // прошлые запросы больше не нужны
        lock.lock(); running.forEach { if $0.isRunning { $0.terminate() } }; running = []; lock.unlock()

        let group = DispatchGroup()
        var hits: [Hit] = []
        let hitsLock = NSLock()
        for q in ["code: " + query, query] {
            group.enter()
            DispatchQueue.global(qos: .userInitiated).async {
                defer { group.leave() }
                guard let data = runDigUp(helper, DigUpSearch(query: q)),
                      let arr = try? JSONSerialization.jsonObject(with: data) as? [[String: Any]] else { return }
                let prefix = folder.hasSuffix("/") ? folder : folder + "/"
                var local: [Hit] = []
                for r in arr {
                    guard let path = r["path"] as? String, path.hasPrefix(prefix), path.lowercased().hasSuffix(".md") else { continue }
                    var ex = (r["excerpt"] as? String ?? "").replacingOccurrences(of: "«", with: "").replacingOccurrences(of: "»", with: "")
                    ex = clean(ex)
                    local.append(Hit(path: String(path.dropFirst(prefix.count)), score: r["score"] as? Double ?? 0, excerpt: ex.trimmingCharacters(in: .whitespaces)))
                }
                hitsLock.lock(); hits += local; hitsLock.unlock()
            }
        }
        group.notify(queue: .main) {
            var best: [String: Hit] = [:]
            for h in hits where (best[h.path]?.score ?? -1) < h.score { best[h.path] = h }
            let top = best.values.sorted { $0.score > $1.score }.prefix(30)
            done(top.map { ["path": $0.path, "excerpt": $0.excerpt, "score": $0.score] }, "")
        }
    }
}
