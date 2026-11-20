import Foundation

/// Собирает граф папки с Markdown: те же правила, что build.py.
/// Ссылки [[...]] в тексте и во frontmatter, [..](..md), теги; цель — по пути, имени файла или заголовку H1.
enum Scanner {
    static let skipDirs: Set<String> = [".git", ".obsidian", ".trash", ".tolaria", "node_modules", ".venv", "__pycache__", "graphify-out"]

    static let wikilink = try! NSRegularExpression(pattern: #"!?\[\[([^\]\|#\^\n]*)(?:[#\^][^\]\|\n]*)?(?:\|[^\]\n]*)?\]\]"#)
    static let mdlink = try! NSRegularExpression(pattern: #"!?\[[^\]\n]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)"#)
    static let tag = try! NSRegularExpression(pattern: #"(?:(?<=\s)|^)#([^\s#.,;:!?()\[\]{}"'`]+)"#, options: [.anchorsMatchLines])
    static let code = try! NSRegularExpression(pattern: "```.*?```|`[^`\\n]*`", options: [.dotMatchesLineSeparators])
    static let front = try! NSRegularExpression(pattern: "\\A---\\n(.*?)\\n---\\n?", options: [.dotMatchesLineSeparators])
    static let h1 = try! NSRegularExpression(pattern: "^#\\s+(.+?)\\s*#*\\s*$", options: [.anchorsMatchLines])

    static func norm(_ s: String) -> String {
        s.trimmingCharacters(in: .whitespaces).lowercased().replacingOccurrences(of: "ё", with: "е")
    }

    static func groups(_ re: NSRegularExpression, _ s: String) -> [String] {
        let ns = s as NSString
        return re.matches(in: s, range: NSRange(location: 0, length: ns.length)).compactMap {
            $0.range(at: 1).location == NSNotFound ? nil : ns.substring(with: $0.range(at: 1))
        }
    }

    static func fmValue(_ fm: String, _ key: String) -> String {
        guard let re = try? NSRegularExpression(pattern: "^" + NSRegularExpression.escapedPattern(for: key) + ":\\s*(.+?)\\s*$", options: [.anchorsMatchLines]),
              let v = groups(re, fm).first else { return "" }
        return v.trimmingCharacters(in: CharacterSet(charactersIn: "\"' "))
    }

    static func fmTags(_ fm: String) -> [String] {
        let lines = fm.components(separatedBy: "\n")
        guard let i = lines.firstIndex(where: { $0.hasPrefix("tags:") || $0.hasPrefix("tag:") }) else { return [] }
        var rest = lines[i]; rest = String(rest[rest.index(after: rest.firstIndex(of: ":")!)...]).trimmingCharacters(in: .whitespaces)
        let clean = { (t: String) in t.trimmingCharacters(in: CharacterSet(charactersIn: " '\"#[]")) }
        if !rest.isEmpty { return rest.components(separatedBy: CharacterSet(charactersIn: ", ")).map(clean).filter { !$0.isEmpty } }
        var out: [String] = []
        for l in lines[(i + 1)...] {
            let t = l.trimmingCharacters(in: .whitespaces)
            guard t.hasPrefix("- ") else { break }
            out.append(clean(String(t.dropFirst(2))))
        }
        return out.filter { !$0.isEmpty }
    }

    /// Значения поля-списка: `key: [a, b]`, `key: a` или YAML-список `- a` на следующих строках.
    static func fmList(_ fm: String, _ key: String) -> [String] {
        let lines = fm.components(separatedBy: "\n")
        guard let i = lines.firstIndex(where: { $0.hasPrefix(key + ":") }) else { return [] }
        let rest = String(lines[i].dropFirst(key.count + 1)).trimmingCharacters(in: .whitespaces)
        var items: [String] = []
        if !rest.isEmpty { items = [rest] }
        else {
            for l in lines[(i + 1)...] {
                let t = l.trimmingCharacters(in: .whitespaces)
                guard t.hasPrefix("- ") || t == "-" else { break }
                items.append(String(t.dropFirst(1)))
            }
        }
        return items.flatMap { item -> [String] in
            let w = groups(wikilink, item)
            if !w.isEmpty { return w }
            let v = item.trimmingCharacters(in: CharacterSet(charactersIn: " '\"[]"))
            return v.isEmpty ? [] : [v]
        }
    }

    struct Result { let json: String; let notes: Int; let links: Int }

    static func scan(_ root: URL) -> Result {
        let fm = FileManager.default
        let rootPath = root.standardizedFileURL.path
        var files: [String] = []
        if let en = fm.enumerator(at: root, includingPropertiesForKeys: [.isDirectoryKey], options: []) {
            for case let url as URL in en {
                let name = url.lastPathComponent
                let isDir = (try? url.resourceValues(forKeys: [.isDirectoryKey]).isDirectory) ?? false
                if isDir { if name.hasPrefix(".") || skipDirs.contains(name) { en.skipDescendants() }; continue }
                if name.hasPrefix(".") { continue }
                var rel = url.standardizedFileURL.path
                if rel.hasPrefix(rootPath + "/") { rel = String(rel.dropFirst(rootPath.count + 1)) }
                files.append(rel)
            }
        }
        files.sort()

        var texts: [String: String] = [:], titles: [String: String] = [:], types: [String: String] = [:], typeColors: [String: String] = [:]
        var fronts: [String: String] = [:], bodies: [String: String] = [:]
        for f in files where f.lowercased().hasSuffix(".md") {
            guard let data = fm.contents(atPath: rootPath + "/" + f) else { continue }
            let t = String(decoding: data, as: UTF8.self)
            texts[f] = t
            let ns = t as NSString
            var front = "", body = t
            if let m = Scanner.front.firstMatch(in: t, range: NSRange(location: 0, length: ns.length)) {
                front = ns.substring(with: m.range(at: 1)); body = ns.substring(from: m.range.location + m.range.length)
            }
            fronts[f] = front; bodies[f] = body
            let title = groups(h1, body).first?.trimmingCharacters(in: .whitespaces)
            if let title { titles[f] = title }
            let tp = fmValue(front, "type")
            if !tp.isEmpty { types[f] = tp }
            if tp == "Type", let title {
                var c = fmValue(front, "_color"); if c.isEmpty { c = fmValue(front, "color") }
                if !c.isEmpty { typeColors[title] = c }
            }
        }

        // индекс целей: путь, путь без .md, имя файла, заголовок (ближе к корню — главнее)
        var byKey: [String: String] = [:]
        let put = { (k: String, f: String) in if byKey[k] == nil { byKey[k] = f } }
        for f in files.sorted(by: { ($0.filter { $0 == "/" }.count, $0) < ($1.filter { $0 == "/" }.count, $1) }) {
            let low = norm(f); put(low, f)
            if low.hasSuffix(".md") { put(String(low.dropLast(3)), f) }
            let name = String(low.split(separator: "/").last ?? Substring(low)); put(name, f)
            if name.hasSuffix(".md") { put(String(name.dropLast(3)), f) }
        }
        for (f, t) in titles { put(norm(t), f) }

        func resolve(_ raw: String, _ src: String) -> (String, Bool)? {
            let link = raw.trimmingCharacters(in: .whitespaces).replacingOccurrences(of: "%20", with: " ")
            if link.isEmpty || link.contains("://") || link.hasPrefix("mailto:") { return nil }
            var cands = [link]
            if let slash = src.lastIndex(of: "/") {
                let base = String(src[..<slash])
                cands.append((URL(fileURLWithPath: "/" + base + "/" + link).standardizedFileURL.path as NSString).substring(from: 1))
            }
            for c in cands { if let f = byKey[norm(c)] { return (f, true) } }
            let n = norm(String(link.split(separator: "/").last ?? Substring(link)))
            if let f = byKey[n] { return (f, true) }
            return (link, false)
        }

        var fileList: [[String: Any]] = []
        var resolved: [String: [String: Int]] = [:], unresolved: [String: [String: Int]] = [:], tags: [String: [String]] = [:]
        var nLinks = 0
        for f in files {
            let attrs = (try? fm.attributesOfItem(atPath: rootPath + "/" + f)) ?? [:]
            let c = ((attrs[.creationDate] as? Date) ?? Date()).timeIntervalSince1970 * 1000
            let m = ((attrs[.modificationDate] as? Date) ?? Date()).timeIntervalSince1970 * 1000
            fileList.append(["path": f, "ctime": Int(c), "mtime": Int(m)])
            guard texts[f] != nil else { continue }
            let front = fronts[f] ?? "", rawBody = bodies[f] ?? ""
            let nb = rawBody as NSString
            let body = code.stringByReplacingMatches(in: rawBody, range: NSRange(location: 0, length: nb.length), withTemplate: " ")
            var links = groups(wikilink, front) + groups(wikilink, body)
            links += groups(mdlink, body).map { String($0.split(separator: "#", maxSplits: 1, omittingEmptySubsequences: false).first ?? "") }
            var res: [String: Int] = [:], unres: [String: Int] = [:]
            for l in links {
                guard let (target, ok) = resolve(l, f), target != f else { continue }
                if ok { res[target, default: 0] += 1 } else { unres[target, default: 0] += 1 }
            }
            var tg = fmTags(front) + groups(tag, body).filter { !$0.allSatisfy(\.isNumber) }
            var seen = Set<String>(); tg = tg.filter { seen.insert($0).inserted }
            if !res.isEmpty { resolved[f] = res; nLinks += res.count }
            if !unres.isEmpty { unresolved[f] = unres }
            if !tg.isEmpty { tags[f] = tg.map { "#" + $0.trimmingCharacters(in: CharacterSet(charactersIn: "#")) } }
        }

        // противоречия (тип «Противоречие» из навыка kb-contradictions): пары заметок, статус, важность
        var conflicts: [[String: Any]] = []
        for f in files where types[f] == "Противоречие" {
            let front = fronts[f] ?? ""
            let between = fmList(front, "между").compactMap { raw -> String? in
                guard let (t, ok) = resolve(raw, f), ok else { return nil }
                return t
            }
            var likely: Any = NSNull()
            if let l = fmList(front, "вероятно_верно").first, let (t, ok) = resolve(l, f), ok { likely = t }
            conflicts.append(["note": f, "between": between, "status": fmValue(front, "статус"),
                              "severity": fmValue(front, "важность"), "likely": likely,
                              "title": titles[f] ?? String((f as NSString).lastPathComponent.dropLast(3))])
        }

        let data: [String: Any] = ["title": root.lastPathComponent, "root": rootPath, "files": fileList,
                                   "resolvedLinks": resolved, "unresolvedLinks": unresolved, "tags": tags,
                                   "titles": titles, "types": types, "typeColors": typeColors, "conflicts": conflicts]
        let json = (try? JSONSerialization.data(withJSONObject: data)).map { String(decoding: $0, as: UTF8.self) } ?? "null"
        return Result(json: json, notes: texts.count, links: nLinks)
    }
}
