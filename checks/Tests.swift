import Cocoa
import WebKit

// Проверки Swift-части. Собираются вместе с app/*.swift с флагом TESTS (см. check.sh):
//   GrafTests <папка checks/fixture> <куда записать contract.ts>
// Окно не показывается, настройки программы не затрагиваются.

private var failures = 0
private func check(_ ok: Bool, _ what: String, line: Int = #line) {
    print(ok ? "  ✓ \(what)" : "  ✗ \(what)  (Tests.swift:\(line))")
    if !ok { failures += 1 }
}
private func equal<T: Equatable>(_ got: T, _ want: T, _ what: String, line: Int = #line) {
    check(got == want, got == want ? what : "\(what): получено \(got), нужно \(want)", line: line)
}
/// Крутит главный цикл, пока условие не выполнится или не выйдет время
private func wait(_ seconds: Double = 20, until ok: () -> Bool) -> Bool {
    let end = Date().addingTimeInterval(seconds)
    while !ok() { if Date() > end { return false }; RunLoop.main.run(until: Date().addingTimeInterval(0.02)) }
    return true
}

/// Настройки в памяти: тест не читает и не пишет ничего на диске
private final class MemorySettings: UserDefaults {
    private var values: [String: Any] = [:]
    override func set(_ value: Any?, forKey key: String) { values[key] = value }
    override func string(forKey key: String) -> String? { values[key] as? String }
    override func stringArray(forKey key: String) -> [String]? { values[key] as? [String] }
}

func runTests() -> Never {
    let args = CommandLine.arguments
    guard args.count == 3 else { print("нужно: GrafTests <fixture> <contract.ts>"); exit(2) }
    let fixture = URL(fileURLWithPath: args[1])
    _ = NSApplication.shared; NSApp.setActivationPolicy(.prohibited)
    AppDelegate.settings = MemorySettings()
    testScanner(fixture, contract: URL(fileURLWithPath: args[2]))
    testExcerpts(); testDigUp(); testTolariaLinks(); testOneAtATime(); testWindow(fixture)
    print(failures == 0 ? "Swift: всё верно" : "Swift: ошибок \(failures)")
    exit(failures == 0 ? 0 : 1)
}

// MARK: -

private func testScanner(_ fixture: URL, contract: URL) {
    print("Сканер")
    let r = Scanner.scan(fixture)
    guard let g = try? JSONSerialization.jsonObject(with: Data(r.json.utf8)) as? [String: Any] else { return check(false, "JSON не разобран") }
    equal(r.notes, 6, "все заметки прочитаны")
    let links = g["resolvedLinks"] as? [String: [String: Int]] ?? [:], none = g["unresolvedLinks"] as? [String: [String: Int]] ?? [:]
    equal(Set((links["сад.md"] ?? [:]).keys), ["полив.md", "почва.md", "проекты/план.md"], "ссылки по имени файла, заголовку H1 и пути")
    equal(Set((none["сад.md"] ?? [:]).keys), ["Компост"], "ссылка без заметки отдельно, ссылка в коде не считается")
    equal((g["types"] as? [String: String])?["почва.md"], nil, "у заметки без type нет записи в types")
    equal((g["typeColors"] as? [String: String])?["Блог"], "#3fb27f", "цвет типа")
    let c = (g["conflicts"] as? [[String: Any]])?.first
    equal(c?["between"] as? [String] ?? [], ["сад.md", "полив.md"], "противоречие: пара заметок")
    // Настоящий ответ сканера и список сообщений уходят в tsc: он сверит их с types.d.ts
    let actions = PageAction.allCases.map { "\"\($0.rawValue)\"" }.joined(separator: " | ")
    let ts = """
    // Создано checks/Tests.swift, руками не править
    const scanned: RawGraph<string> = \(r.json.replacingOccurrences(of: fixture.standardizedFileURL.path, with: "/fixture"));
    type SwiftAction = \(actions);
    const swiftKnowsAll: Record<PageMessage["action"], 1> = {} as Record<SwiftAction, 1>;
    const pageKnowsAll: Record<SwiftAction, 1> = {} as Record<PageMessage["action"], 1>;

    """
    do { try ts.write(to: contract, atomically: true, encoding: .utf8) } catch { check(false, "contract.ts не записан: \(error)") }
}

private func testExcerpts() {
    print("Отрывки в поиске")
    equal(Semantic.clean(#"--- type: Блог _organized: true related_to: "[[сад]]" --- # Сад на балконе Начал с полива"#), "Сад на балконе Начал с полива", "служебные поля убраны")
    equal(Semantic.clean("Начал с [[полив]] и почвы --- type: Блог status: Active"), "Начал с полив и почвы", "поля после текста убраны")
    equal(Semantic.clean("--- type: Проект описание: долгий план --- # План Посадить весной"), "План Посадить весной", "поля на русском и из нескольких слов убраны")
    equal(Semantic.clean("--- type: Блог status: Active"), "", "отрывок из одних полей пуст")
    equal(Semantic.clean("Обычный текст: без полей"), "Обычный текст: без полей", "обычный текст не тронут")
}

private func testDigUp() {
    print("DigUp")
    let dir = FileManager.default.temporaryDirectory.appendingPathComponent("graf-digup-\(getpid())")
    defer { try? FileManager.default.removeItem(at: dir) }
    try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
    // подставной helper записывает, что у него попросили, и отвечает одной заметкой из папки и одной чужой
    let helper = dir.appendingPathComponent("digup"), log = dir.appendingPathComponent("log")
    let script = """
    #!/bin/sh
    echo "$1" >> '\(log.path)'
    echo '[{"path":"/kb/сад.md","score":0.9,"excerpt":"--- type: Блог --- # Сад «на» балконе"},{"path":"/kb2/чужая.md","score":1,"excerpt":""}]'
    """
    try? script.write(to: helper, atomically: true, encoding: .utf8)
    try? FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: helper.path)
    var got: [[String: Any]]?, finished = false
    Semantic.search("сад", in: "/kb", helper: helper.path, roots: ["/kb"]) { items, _ in got = items; finished = true }
    check(wait { finished }, "поиск ответил")
    let asked = Set(((try? String(contentsOf: log, encoding: .utf8)) ?? "").split(separator: "\n").map(String.init))
    equal(asked, ["search"], "DigUp просят только искать")
    equal(got?.compactMap { $0["path"] as? String } ?? [], ["сад.md"], "только заметки открытой папки, путь относительный")
    equal(got?.first?["excerpt"] as? String, "Сад на балконе", "отрывок очищен")
    var status = ""
    Semantic.search("сад", in: "/other", helper: helper.path, roots: ["/kb"]) { items, s in got = items; status = s }
    check(got == nil && !status.isEmpty, "папка не в DigUp: поиск по названиям и пояснение")
}

private func testTolariaLinks() {
    print("Ссылки Tolaria")
    func link(_ path: String, _ vaults: [Opener.Vault]) -> String? { Opener.tolariaLink(path, vaults: vaults)?.absoluteString }
    func vault(_ path: String, _ label: String?, alias: String? = nil) -> Opener.Vault { .init(path: path, alias: alias, label: label) }
    // первые два примера — из тестов самой Tolaria (src/utils/deepLinks.test.ts)
    let work = vault("/Users/luca/Work Vault", "Work Vault")
    equal(link("/Users/luca/Work Vault/sponsorships/Acme call #1.md", [work]), "tolaria://work-vault/sponsorships/Acme%20call%20%231.md", "пробел и # в имени")
    equal(link("/Users/luca/Work Vault/books/Café & notes?%.md", [work]), "tolaria://work-vault/books/Caf%C3%A9%20%26%20notes%3F%25.md", "é, &, ? и %")
    let a = vault("/Users/u/Projects/Знания", "Знания"), b = vault("/Users/u/Projects/Дневник/", "Дневник")
    equal(link("/Users/u/Projects/Знания/a.md", [a]), "tolaria://workspace/a.md", "одно хранилище с кириллицей")
    equal(link("/Users/u/Projects/Знания/a.md", [a, b]), "tolaria://workspace-716dp0/a.md", "два хранилища с кириллицей: хеш пути")
    equal(link("/Users/u/Projects/Дневник/a.md", [a, b]), "tolaria://workspace-pelpon/a.md", "косая черта в конце пути не меняет хеш")
    equal(link("/kb/in/a.md", [vault("/kb", "Out"), vault("/kb/in", "x", alias: "My KB")]), "tolaria://my-kb/a.md", "вложенное хранилище и alias")
    equal(link("/elsewhere/a.md", [a, b]), nil, "папки нет в Tolaria — ссылки нет")
    equal(Opener.vaults(fromJSON: Data(#"{"vaults":[{"path":"/kb","label":"KB"},{"label":"без пути"}]}"#.utf8)), [vault("/kb", "KB")], "vaults.json")
}

private func testOneAtATime() {
    print("Пересканирование")
    var runs = 0, finish: [() -> Void] = []
    let one = OneAtATime { done in runs += 1; finish.append(done) }
    one.request(); one.request(); one.request()
    equal(runs, 1, "две работы сразу не идут")
    finish.popLast()?(); equal(runs, 2, "просьба во время работы не потеряна")
    finish.popLast()?(); equal(runs, 2, "и выполнена один раз")
    one.request(); equal(runs, 3, "потом снова можно просить")
}

private func testWindow(_ fixture: URL) {
    print("Окно и страница")
    let path = fixture.standardizedFileURL.path
    AppDelegate.folders = [path]; AppDelegate.lastFolder = path
    let main = MainWindow(); main.start()
    guard let g = main.graphs[path] else { return check(false, "граф папки не создан") }
    func page(_ code: String) -> Any? {
        var value: Any?, done = false
        g.web.callAsyncJavaScript(code, arguments: [:], in: nil, in: .page) { r in
            switch r { case .success(let v): value = v; case .failure(let e): value = "ошибка: \(e)" }
            done = true
        }
        _ = wait { done }; return value
    }
    check(wait { g.pageReady && g.loadedOnce }, "страница загружена, папка прочитана")
    check(wait { (page("return RAW ? R.nodes.length : 0") as? Int ?? 0) > 0 }, "заметки дошли до страницы")

    main.window.layoutIfNeeded()
    let web = g.web.convert(g.web.bounds, to: nil), free = main.window.contentLayoutRect
    check(free.height < main.window.frame.height, "у окна есть строка заголовка")
    check(web.maxY <= free.maxY + 0.5, "граф под строкой заголовка, а не за ней (верх \(web.maxY), граница \(free.maxY))")
    check(web.width > 400 && web.height > 400, "граф занимает окно")

    for c in PageCall.allCases {
        let r = page(c.rawValue + "; return 'ok'")
        equal(r as? String, "ok", "страница понимает «\(c)»")
    }
    main.window.close()
}
