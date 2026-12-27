import Cocoa
import WebKit

// MARK: - Открытие заметок: Tolaria, Obsidian, программа по умолчанию, Finder

enum OpenTarget: String, CaseIterable {
    case auto, tolaria, obsidian, defaultApp, finder
    var title: String {
        switch self {
        case .auto: return "Автоматически (Tolaria для её хранилищ)"
        case .tolaria: return "Tolaria"
        case .obsidian: return "Obsidian"
        case .defaultApp: return "Программа по умолчанию"
        case .finder: return "Показать в Finder"
        }
    }
}

enum Opener {
    static let tolariaID = "club.refactoring.tolaria"

    struct Vault: Equatable {
        let path: String, alias: String?, label: String?
        /// без косой черты в конце
        var root: String { var p = path; while p.hasSuffix("/") { p.removeLast() }; return p }
    }

    /// Хранилища Tolaria из её настроек
    static func tolariaVaults() -> [Vault] {
        let url = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Application Support/com.tolaria.app/vaults.json")
        return (try? Data(contentsOf: url)).map(vaults(fromJSON:)) ?? []
    }
    static func vaults(fromJSON d: Data) -> [Vault] {
        guard let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let vs = j["vaults"] as? [[String: Any]] else { return [] }
        return vs.compactMap { v in
            guard let p = v["path"] as? String, !p.isEmpty else { return nil }
            return Vault(path: p, alias: v["alias"] as? String, label: v["label"] as? String)
        }
    }

    static func isTolariaVault(_ folder: String) -> Bool {
        if tolariaVaults().contains(where: { folder == $0.root || folder.hasPrefix($0.root + "/") }) { return true }
        let agents = folder + "/AGENTS.md"
        if let s = try? String(contentsOfFile: agents, encoding: .utf8), s.contains("Tolaria") { return true }
        return false
    }

    static func open(_ path: String, root: String, target: OpenTarget, reveal: Bool) {
        let url = URL(fileURLWithPath: path)
        if reveal || target == .finder { NSWorkspace.shared.activateFileViewerSelecting([url]); return }
        var t = target
        if t == .auto { t = isTolariaVault(root) ? .tolaria : .defaultApp }
        switch t {
        case .tolaria: openInTolaria(path)
        case .obsidian:
            var c = URLComponents(); c.scheme = "obsidian"; c.host = "open"
            c.queryItems = [URLQueryItem(name: "path", value: path)]
            if let u = c.url { NSWorkspace.shared.open(u) }
        default: NSWorkspace.shared.open(url)
        }
    }

    /// Ссылка tolaria://<хранилище>/<путь внутри него>. Имя хранилища строится так же, как в самой Tolaria (src/utils/deepLinks.ts):
    /// латиница и цифры из названия, а если у нескольких хранилищ вышло одно имя (кириллица даёт «workspace»), добавляется хеш пути.
    static func tolariaLink(_ path: String, vaults list: [Vault]) -> URL? {
        func slug(_ v: Vault) -> String {
            var name = (v.alias ?? v.label ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            if name.isEmpty { name = v.path.split(separator: "/").last.map(String.init) ?? "Workspace" }
            let parts = name.lowercased().unicodeScalars.split { !(("a"..."z").contains($0) || ("0"..."9").contains($0)) }
            return parts.isEmpty ? "workspace" : parts.map { String(String.UnicodeScalarView($0)) }.joined(separator: "-")
        }
        var seen = Set<Data>()
        let vaults = list.filter { seen.insert(Data($0.root.lowercased().utf8)).inserted }
        guard let v = vaults.filter({ path.hasPrefix($0.root + "/") }).max(by: { $0.root.count < $1.root.count }) else { return nil }
        var name = slug(v)
        if vaults.filter({ slug($0) == name }).count > 1 {
            var h: UInt32 = 0x811c9dc5
            for u in v.root.lowercased().unicodeScalars { h ^= u.value; h = h &* 0x01000193 }
            let t = String(h, radix: 36)
            name += "-" + String((String(repeating: "0", count: max(0, 6 - t.count)) + t).suffix(6))
        }
        let ok = CharacterSet(charactersIn: "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.!~*'()")
        let rel = path.dropFirst(v.root.count + 1).split(separator: "/").map { $0.addingPercentEncoding(withAllowedCharacters: ok) ?? "" }
        return URL(string: "tolaria://\(name)/" + rel.joined(separator: "/"))
    }

    static func openInTolaria(_ path: String) {
        guard let link = tolariaLink(path, vaults: tolariaVaults()), let app = NSWorkspace.shared.urlForApplication(withBundleIdentifier: tolariaID) else {
            // папки нет в списке хранилищ Tolaria: ссылку она не примет, показываем файл
            NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: path)]); return
        }
        NSWorkspace.shared.open([link], withApplicationAt: app, configuration: NSWorkspace.OpenConfiguration())
    }
}

// MARK: - Слежение за папкой

final class FolderWatcher {
    private var stream: FSEventStreamRef?
    private let onChange: () -> Void
    private var pending: DispatchWorkItem?

    init(path: String, onChange: @escaping () -> Void) {
        self.onChange = onChange
        var ctx = FSEventStreamContext(version: 0, info: Unmanaged.passUnretained(self).toOpaque(), retain: nil, release: nil, copyDescription: nil)
        let cb: FSEventStreamCallback = { _, info, count, paths, _, _ in
            guard let info else { return }
            let me = Unmanaged<FolderWatcher>.fromOpaque(info).takeUnretainedValue()
            let list = unsafeBitCast(paths, to: NSArray.self) as? [String] ?? []
            if list.contains(where: { $0.hasSuffix(".md") || !$0.contains(".") }) { me.schedule() }
        }
        stream = FSEventStreamCreate(nil, cb, &ctx, [path] as CFArray, FSEventStreamEventId(kFSEventStreamEventIdSinceNow), 1.0,
                                     FSEventStreamCreateFlags(kFSEventStreamCreateFlagFileEvents | kFSEventStreamCreateFlagUseCFTypes))
        if let stream { FSEventStreamSetDispatchQueue(stream, .main); FSEventStreamStart(stream) }
    }
    private func schedule() {
        pending?.cancel()
        let w = DispatchWorkItem { [weak self] in self?.onChange() }
        pending = w
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.2, execute: w)
    }
    deinit { if let stream { FSEventStreamStop(stream); FSEventStreamInvalidate(stream); FSEventStreamRelease(stream) } }
}

// MARK: - Договор со страницей графа: всё, что она может прислать, и всё, что приложение в ней вызывает

/// Страница → приложение. Тот же список в checks/types.d.ts (PageMessage), расхождение — ошибка проверки.
enum PageAction: String, CaseIterable { case log, choose, theme, semantic, open }

enum PageTheme: String { case auto, light, dark }

/// Приложение → страница. Каждый вызов выполняется в тесте на настоящей странице, поэтому переименование не пройдёт молча.
enum PageCall: String, CaseIterable {
    case fit = "ObsidianGraph.fitView(false)"
    case toggleShape = "ObsidianGraph.toggleShape()"
    case toggleSemantic = "ObsidianGraph.toggleSemantic()"
    case onReturn = "ObsidianGraph.onReturn()"
    case themeAuto = "ObsidianGraph.setTheme('auto')"
    case themeLight = "ObsidianGraph.setTheme('light')"
    case themeDark = "ObsidianGraph.setTheme('dark')"
    case timelapse = "document.getElementById('btnTimelapse').click()"
    case togglePanel = "document.getElementById('btnToggle').click()"
    case focusSearch = "document.getElementById('panel').classList.remove('closed');document.getElementById('search').focus()"
    static func theme(_ t: PageTheme) -> PageCall {
        switch t { case .auto: return .themeAuto; case .light: return .themeLight; case .dark: return .themeDark }
    }
}

/// Не больше одной работы сразу. Просьба, пришедшая во время работы, не теряется: работа повторится ещё раз.
final class OneAtATime {
    private let work: (_ done: @escaping () -> Void) -> Void
    private var busy = false, again = false
    init(_ work: @escaping (_ done: @escaping () -> Void) -> Void) { self.work = work }
    func request() {
        if busy { again = true; return }
        busy = true
        work { [weak self] in
            guard let self else { return }
            self.busy = false
            if self.again { self.again = false; self.request() }
        }
    }
}

// MARK: - Граф одной папки (своя страница, свой наблюдатель; живёт, пока папка в списке)

/// WKUserContentController держит обработчик сильно — прокладка, чтобы не было цикла
final class WeakHandler: NSObject, WKScriptMessageHandler {
    weak var target: WKScriptMessageHandler?
    init(_ t: WKScriptMessageHandler) { target = t }
    func userContentController(_ c: WKUserContentController, didReceive m: WKScriptMessage) { target?.userContentController(c, didReceive: m) }
}

final class FolderGraph: NSObject, WKScriptMessageHandler, WKNavigationDelegate {
    let folder: URL
    let web: WKWebView
    var watcher: FolderWatcher?
    var pageReady = false, loadedOnce = false
    var pendingJSON: (String, Bool)?
    var status = "собираю связи…" { didSet { onStatus?() } }
    var onStatus: (() -> Void)?

    init(folder: URL) {
        self.folder = folder
        let cfg = WKWebViewConfiguration()
        #if TESTS
        cfg.websiteDataStore = .nonPersistent()
        #endif
        cfg.preferences.setValue(true, forKey: "allowFileAccessFromFileURLs")
        web = WKWebView(frame: .zero, configuration: cfg)
        super.init()
        cfg.userContentController.add(WeakHandler(self), name: "graph")
        web.navigationDelegate = self
        web.setValue(false, forKey: "drawsBackground")
        let html = Bundle.main.url(forResource: "graph", withExtension: "html")!
        web.loadFileURL(html, allowingReadAccessTo: html.deletingLastPathComponent())
        rescan()
        watcher = FolderWatcher(path: folder.path) { [weak self] in
            self?.rescan()
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        pageReady = true
        if ProcessInfo.processInfo.environment["GRAF_PULSE"] != nil { web.evaluateJavaScript("window.__pulse()") }
        if let (j, fresh) = pendingJSON { pendingJSON = nil; push(j, fresh: fresh) }
    }

    func userContentController(_ c: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let body = message.body as? [String: Any], let action = (body["action"] as? String).flatMap(PageAction.init) else { return }
        switch action {
        case .log: FileHandle.standardError.write(("pulse " + (body["text"] as? String ?? "") + "\n").data(using: .utf8)!)
        case .choose: (NSApp.delegate as? AppDelegate)?.addFolder(nil)
        case .theme: // рамка окна и список папок в той же теме, что и граф; остальные открытые графы тоже
            let theme = PageTheme(rawValue: body["theme"] as? String ?? "") ?? .auto
            switch theme {
            case .auto: NSApp.appearance = nil
            case .light: NSApp.appearance = NSAppearance(named: .aqua)
            case .dark: NSApp.appearance = NSAppearance(named: .darkAqua)
            }
            (NSApp.delegate as? AppDelegate)?.main?.graphs.values.forEach { if $0 !== self { $0.call(.theme(theme)) } }
        case .semantic:
            guard let q = body["q"] as? String else { return }
            let seq = body["seq"] as? Int ?? 0
            Semantic.search(q, in: folder.path) { [weak self] items, status in
                self?.web.callAsyncJavaScript("ObsidianGraph.semanticResults(seq, items, status)",
                                              arguments: ["seq": seq, "items": items as Any? ?? NSNull(), "status": status], in: nil, in: .page) { _ in }
            }
        case .open:
            guard let rel = body["path"] as? String else { return }
            Opener.open(folder.path + "/" + rel, root: folder.path, target: AppDelegate.openTarget, reveal: body["reveal"] as? Bool ?? false)
        }
    }

    func rescan() { scans.request() }
    private lazy var scans = OneAtATime { [weak self] done in
        guard let self else { return }
        if !self.loadedOnce { self.status = "собираю связи…" }
        let folder = self.folder
        DispatchQueue.global(qos: .userInitiated).async {
            let r = Scanner.scan(folder)
            DispatchQueue.main.async {
                self.status = "\(r.notes) заметок · \(r.links) связей"
                self.push(r.json, fresh: !self.loadedOnce)
                self.loadedOnce = true
                done()
            }
        }
    }

    func push(_ json: String, fresh: Bool) {
        guard pageReady else { pendingJSON = (json, fresh); return }
        web.callAsyncJavaScript("ObsidianGraph[fresh ? 'load' : 'update'](JSON.parse(s))",
                                arguments: ["s": json, "fresh": fresh], in: nil, in: .page) { _ in }
        if fresh, let q = ProcessInfo.processInfo.environment["GRAF_SEMTEST"] {
            DispatchQueue.main.asyncAfter(deadline: .now() + 4) {
                self.web.callAsyncJavaScript("ObsidianGraph.openSemantic(); const i = document.getElementById('semQ'); i.value = q; i.dispatchEvent(new Event('input'));",
                                             arguments: ["q": q], in: nil, in: .page) { _ in }
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + 10) {
                self.web.callAsyncJavaScript("const b = document.querySelector('.sem-box'), cs = getComputedStyle(b), r = b.getBoundingClientRect(); return JSON.stringify({cls: document.getElementById('sem').className, w: cs.width, h: cs.height, rect: [r.left, r.top, r.width, r.height], vw: innerWidth, vh: innerHeight, pad: getComputedStyle(document.getElementById('sem')).padding})",
                                             arguments: [:], in: nil, in: .page) { r in FileHandle.standardError.write("semcss \(r)\n".data(using: .utf8)!) }
            }
        }
        // самопроверка: GRAF_EVAL — выполнить код страницы через 9 с (для проверки наведения и т.п.)
        if fresh, let code = ProcessInfo.processInfo.environment["GRAF_EVAL"] {
            DispatchQueue.main.asyncAfter(deadline: .now() + 9) { self.web.evaluateJavaScript(code) }
        }
        // самопроверка: GRAF_SELFTEST=путь/к/заметке.md — через 3 с «кликнуть» по этому узлу
        if fresh, let t = ProcessInfo.processInfo.environment["GRAF_SELFTEST"] {
            DispatchQueue.main.asyncAfter(deadline: .now() + 3) {
                self.web.callAsyncJavaScript("return ObsidianGraph.clickNode(id)", arguments: ["id": t], in: nil, in: .page) { r in
                    FileHandle.standardError.write("selftest click: \(r)\n".data(using: .utf8)!)
                }
            }
        }
    }

    func call(_ c: PageCall) { web.evaluateJavaScript(c.rawValue) }
    func stop() { watcher = nil; web.stopLoading() }
}

// MARK: - Список папок слева

final class SidebarController: NSViewController, NSTableViewDataSource, NSTableViewDelegate, NSMenuDelegate {
    let table = NSTableView()
    var onSelect: ((Int) -> Void)?
    var onAdd: (() -> Void)?
    var onRemove: ((Int) -> Void)?
    var onDropFolders: (([URL]) -> Void)?
    var folders: [String] { AppDelegate.folders }
    var statusFor: ((String) -> String?)?

    override func loadView() {
        let root = NSVisualEffectView(); root.material = .sidebar; root.blendingMode = .behindWindow
        let title = NSTextField(labelWithString: "ПАПКИ")
        title.font = .systemFont(ofSize: 11, weight: .semibold); title.textColor = .secondaryLabelColor

        table.headerView = nil
        table.style = .sourceList
        table.rowHeight = 40
        table.backgroundColor = .clear
        table.addTableColumn(NSTableColumn(identifier: .init("f")))
        table.dataSource = self; table.delegate = self
        table.registerForDraggedTypes([.fileURL])
        let menu = NSMenu(); menu.delegate = self; table.menu = menu
        let scroll = NSScrollView(); scroll.documentView = table; scroll.drawsBackground = false; scroll.hasVerticalScroller = true

        let add = NSButton(image: NSImage(systemSymbolName: "plus", accessibilityDescription: "Добавить папку")!, target: self, action: #selector(addTapped))
        let remove = NSButton(image: NSImage(systemSymbolName: "minus", accessibilityDescription: "Убрать из списка")!, target: self, action: #selector(removeTapped))
        for b in [add, remove] { b.bezelStyle = .accessoryBarAction; b.isBordered = false }
        add.toolTip = "Добавить папку (⌘O)"; remove.toolTip = "Убрать папку из списка (сама папка не удаляется)"
        let addLabel = NSButton(title: "Добавить папку", target: self, action: #selector(addTapped))
        addLabel.isBordered = false; addLabel.font = .systemFont(ofSize: 12); addLabel.contentTintColor = .secondaryLabelColor
        let bar = NSStackView(views: [add, addLabel, NSView(), remove]); bar.orientation = .horizontal; bar.spacing = 2
        let line = NSBox(); line.boxType = .separator

        for v in [title, scroll, line, bar] { v.translatesAutoresizingMaskIntoConstraints = false; root.addSubview(v) }
        NSLayoutConstraint.activate([
            title.topAnchor.constraint(equalTo: root.safeAreaLayoutGuide.topAnchor, constant: 10),
            title.leadingAnchor.constraint(equalTo: root.leadingAnchor, constant: 16),
            scroll.topAnchor.constraint(equalTo: title.bottomAnchor, constant: 6),
            scroll.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            scroll.trailingAnchor.constraint(equalTo: root.trailingAnchor),
            scroll.bottomAnchor.constraint(equalTo: line.topAnchor),
            line.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            line.trailingAnchor.constraint(equalTo: root.trailingAnchor),
            line.bottomAnchor.constraint(equalTo: bar.topAnchor, constant: -4),
            bar.leadingAnchor.constraint(equalTo: root.leadingAnchor, constant: 8),
            bar.trailingAnchor.constraint(equalTo: root.trailingAnchor, constant: -8),
            bar.bottomAnchor.constraint(equalTo: root.bottomAnchor, constant: -6),
            bar.heightAnchor.constraint(equalToConstant: 26),
        ])
        view = root
    }

    func reload(select: Int?) {
        table.reloadData()
        if let i = select, i >= 0, i < folders.count { table.selectRowIndexes([i], byExtendingSelection: false) }
    }
    func refreshStatus() {
        table.reloadData(forRowIndexes: IndexSet(integersIn: 0..<folders.count), columnIndexes: [0])
    }

    func numberOfRows(in tableView: NSTableView) -> Int { folders.count }

    func tableView(_ tableView: NSTableView, viewFor tableColumn: NSTableColumn?, row: Int) -> NSView? {
        let path = folders[row]
        let cell = NSTableCellView()
        let icon = NSImageView(image: NSImage(systemSymbolName: "circle.hexagongrid", accessibilityDescription: nil)!)
        icon.contentTintColor = .controlAccentColor
        let name = NSTextField(labelWithString: (path as NSString).lastPathComponent)
        name.font = .systemFont(ofSize: 13, weight: .medium); name.lineBreakMode = .byTruncatingTail
        let sub = NSTextField(labelWithString: statusFor?(path) ?? (FileManager.default.fileExists(atPath: path) ? "не открывалась" : "папка не найдена"))
        sub.font = .systemFont(ofSize: 11); sub.textColor = .secondaryLabelColor; sub.lineBreakMode = .byTruncatingTail
        for v in [icon, name, sub] { v.translatesAutoresizingMaskIntoConstraints = false; cell.addSubview(v) }
        NSLayoutConstraint.activate([
            icon.leadingAnchor.constraint(equalTo: cell.leadingAnchor, constant: 4),
            icon.centerYAnchor.constraint(equalTo: cell.centerYAnchor),
            icon.widthAnchor.constraint(equalToConstant: 18),
            name.leadingAnchor.constraint(equalTo: icon.trailingAnchor, constant: 8),
            name.trailingAnchor.constraint(lessThanOrEqualTo: cell.trailingAnchor, constant: -4),
            name.topAnchor.constraint(equalTo: cell.topAnchor, constant: 3),
            sub.leadingAnchor.constraint(equalTo: name.leadingAnchor),
            sub.trailingAnchor.constraint(lessThanOrEqualTo: cell.trailingAnchor, constant: -4),
            sub.topAnchor.constraint(equalTo: name.bottomAnchor, constant: 1),
        ])
        cell.toolTip = path
        return cell
    }

    func tableViewSelectionDidChange(_ n: Notification) {
        let r = table.selectedRow
        if r >= 0 { onSelect?(r) }
    }

    // перетаскивание папок из Finder в список
    func tableView(_ t: NSTableView, validateDrop info: NSDraggingInfo, proposedRow row: Int, proposedDropOperation op: NSTableView.DropOperation) -> NSDragOperation {
        t.setDropRow(-1, dropOperation: .on); return .copy
    }
    func tableView(_ t: NSTableView, acceptDrop info: NSDraggingInfo, row: Int, dropOperation: NSTableView.DropOperation) -> Bool {
        let urls = (info.draggingPasteboard.readObjects(forClasses: [NSURL.self]) as? [URL] ?? [])
            .filter { (try? $0.resourceValues(forKeys: [.isDirectoryKey]).isDirectory) == true }
        if urls.isEmpty { return false }
        onDropFolders?(urls); return true
    }

    // правый клик по строке
    func menuNeedsUpdate(_ menu: NSMenu) {
        menu.removeAllItems()
        let r = table.clickedRow; guard r >= 0 else { return }
        let reveal = NSMenuItem(title: "Показать в Finder", action: #selector(revealClicked), keyEquivalent: ""); reveal.target = self
        let remove = NSMenuItem(title: "Убрать из списка", action: #selector(removeClicked), keyEquivalent: ""); remove.target = self
        menu.addItem(reveal); menu.addItem(.separator()); menu.addItem(remove)
    }
    @objc func revealClicked() { let r = table.clickedRow; if r >= 0 { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: folders[r])]) } }
    @objc func removeClicked() { let r = table.clickedRow; if r >= 0 { onRemove?(r) } }
    @objc func addTapped() { onAdd?() }
    @objc func removeTapped() { let r = table.selectedRow; if r >= 0 { onRemove?(r) } }
}

// MARK: - Окно: слева папки, справа граф выбранной

final class MainWindow: NSObject, NSWindowDelegate, NSToolbarDelegate {
    let window: NSWindow
    let split = NSSplitViewController()
    let sidebar = SidebarController()
    let content = NSViewController()
    var graphs: [String: FolderGraph] = [:]
    var current: FolderGraph?

    override init() {
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1400, height: 860),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                          backing: .buffered, defer: false)
        super.init()
        content.view = NSView()
        content.view.wantsLayer = true
        let side = NSSplitViewItem(sidebarWithViewController: sidebar)
        side.minimumThickness = 180; side.maximumThickness = 340; side.canCollapse = true
        let main = NSSplitViewItem(viewController: content)
        split.addSplitViewItem(side); split.addSplitViewItem(main)
        split.splitView.autosaveName = "GraphSplit"
        window.contentViewController = split
        window.setContentSize(NSSize(width: 1400, height: 860))
        window.title = "Граф знаний"
        window.toolbarStyle = .unified
        let tb = NSToolbar(identifier: "main"); tb.displayMode = .iconOnly; tb.delegate = self
        tb.allowsUserCustomization = false; window.toolbar = tb
        window.center()
        window.setFrameAutosaveName("GraphMainWindow")
        window.delegate = self
        window.tabbingMode = .disallowed

        sidebar.statusFor = { [weak self] p in self?.graphs[p]?.status }
        sidebar.onSelect = { [weak self] i in self?.show(index: i) }
        sidebar.onAdd = { (NSApp.delegate as? AppDelegate)?.addFolder(nil) }
        sidebar.onRemove = { [weak self] i in self?.remove(index: i) }
        sidebar.onDropFolders = { [weak self] urls in urls.forEach { self?.add($0) } }
        _ = sidebar.view
    }

    func start() {
        let folders = AppDelegate.folders
        let last = AppDelegate.lastFolder.flatMap { folders.firstIndex(of: $0) } ?? 0
        sidebar.reload(select: folders.isEmpty ? nil : last)
        if folders.isEmpty { showEmpty() }
    }

    /// Добавить папку в список (если её там нет) и открыть
    func add(_ url: URL) {
        let p = url.standardizedFileURL.path
        var f = AppDelegate.folders
        if !f.contains(p) { f.append(p); AppDelegate.folders = f }
        sidebar.reload(select: f.firstIndex(of: p))
    }

    func remove(index i: Int) {
        var f = AppDelegate.folders; guard i < f.count else { return }
        let p = f.remove(at: i); AppDelegate.folders = f
        if let g = graphs.removeValue(forKey: p) { g.stop(); g.web.removeFromSuperview() }
        if current?.folder.path == p { current = nil }
        if f.isEmpty { sidebar.reload(select: nil); showEmpty() } else { sidebar.reload(select: min(i, f.count - 1)) }
    }

    func show(index i: Int) {
        let folders = AppDelegate.folders; guard i < folders.count else { return }
        let p = folders[i]
        guard FileManager.default.fileExists(atPath: p) else { window.subtitle = "папка не найдена"; return }
        let g = graphs[p] ?? {
            let g = FolderGraph(folder: URL(fileURLWithPath: p))
            g.onStatus = { [weak self, weak g] in
                self?.sidebar.refreshStatus()
                if let g, self?.current === g { self?.window.subtitle = g.status }
            }
            graphs[p] = g; return g
        }()
        if current !== g {
            current?.web.removeFromSuperview()
            content.view.subviews.forEach { $0.removeFromSuperview() }
            g.web.translatesAutoresizingMaskIntoConstraints = false
            content.view.addSubview(g.web)
            let safe = content.view.safeAreaLayoutGuide   // граф — под строкой заголовка, а не за ней
            NSLayoutConstraint.activate([
                g.web.topAnchor.constraint(equalTo: safe.topAnchor),
                g.web.bottomAnchor.constraint(equalTo: content.view.bottomAnchor),
                g.web.leadingAnchor.constraint(equalTo: safe.leadingAnchor),
                g.web.trailingAnchor.constraint(equalTo: content.view.trailingAnchor),
            ])
            current = g
        }
        window.title = (p as NSString).lastPathComponent
        window.subtitle = g.status
        AppDelegate.lastFolder = p
        window.makeFirstResponder(g.web)
    }

    func showEmpty() {
        content.view.subviews.forEach { $0.removeFromSuperview() }
        let label = NSTextField(labelWithString: "Добавьте папку с заметками: кнопка «+» внизу слева или ⌘O")
        label.textColor = .secondaryLabelColor; label.font = .systemFont(ofSize: 15)
        label.translatesAutoresizingMaskIntoConstraints = false
        content.view.addSubview(label)
        label.centerXAnchor.constraint(equalTo: content.view.centerXAnchor).isActive = true
        label.centerYAnchor.constraint(equalTo: content.view.centerYAnchor).isActive = true
        window.title = "Граф знаний"; window.subtitle = ""
    }

    func selectFolder(number n: Int) { if n < AppDelegate.folders.count { sidebar.reload(select: n) } }

    func windowWillClose(_ notification: Notification) { graphs.values.forEach { $0.stop() } }
    // вернулись в окно (например, из Tolaria) — граф показывает заметку, которую открывали последней
    func windowDidBecomeKey(_ notification: Notification) { current?.call(.onReturn) }

    // кнопка «показать/скрыть список папок» — над списком, как в Finder; разделитель держит её у края списка
    func toolbarDefaultItemIdentifiers(_ t: NSToolbar) -> [NSToolbarItem.Identifier] { [.toggleSidebar, .sidebarTrackingSeparator, .flexibleSpace] }
    func toolbarAllowedItemIdentifiers(_ t: NSToolbar) -> [NSToolbarItem.Identifier] { [.toggleSidebar, .sidebarTrackingSeparator, .flexibleSpace] }
    func toolbar(_ t: NSToolbar, itemForItemIdentifier id: NSToolbarItem.Identifier, willBeInsertedIntoToolbar flag: Bool) -> NSToolbarItem? {
        let item = NSToolbarItem(itemIdentifier: id)
        if id == .toggleSidebar { item.toolTip = "Показать или скрыть список папок (⌥⌘S)" }
        return item
    }
}

// MARK: - Приложение и меню

final class AppDelegate: NSObject, NSApplicationDelegate, NSMenuDelegate {
    var main: MainWindow!
    let openInMenu = NSMenu(title: "Открывать заметки в")

    static var settings = UserDefaults.standard   // тесты подставляют свои, чтобы не тронуть настоящие
    static var openTarget: OpenTarget {
        get { OpenTarget(rawValue: settings.string(forKey: "openTarget") ?? "") ?? .auto }
        set { settings.set(newValue.rawValue, forKey: "openTarget") }
    }
    /// Сохранённые папки (порядок — как в списке слева)
    static var folders: [String] {
        get {
            if let f = settings.stringArray(forKey: "folders") { return f }
            // первый запуск новой версии: переносим недавние папки
            let old = (settings.stringArray(forKey: "recents") ?? []).filter { FileManager.default.fileExists(atPath: $0) && !$0.contains("/.") }
            return Array(old.prefix(5))
        }
        set { settings.set(newValue, forKey: "folders") }
    }
    static var lastFolder: String? {
        get { settings.string(forKey: "lastFolder") ?? folders.first }
        set { settings.set(newValue, forKey: "lastFolder") }
    }

    var current: FolderGraph? { main?.current }
    private var pendingOpen: [URL] = []

    func applicationDidFinishLaunching(_ n: Notification) {
        buildMenu()
        main = MainWindow()
        main.window.makeKeyAndOrderFront(nil)
        main.start()
        pendingOpen.forEach { main.add($0) }; pendingOpen = []
        NSApp.activate()
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { true }

    func application(_ application: NSApplication, open urls: [URL]) {
        let dirs = urls.filter { (try? $0.resourceValues(forKeys: [.isDirectoryKey]).isDirectory) == true }
        if let main { dirs.forEach { main.add($0) } } else { pendingOpen += dirs }
    }

    @objc func addFolder(_ sender: Any?) {
        let p = NSOpenPanel()
        p.canChooseDirectories = true; p.canChooseFiles = false; p.allowsMultipleSelection = true
        p.prompt = "Добавить"; p.message = "Выберите папку с заметками (Markdown). Она появится в списке слева."
        p.beginSheetModal(for: main.window) { r in if r == .OK { p.urls.forEach { self.main.add($0) } } }
    }
    @objc func refresh(_ sender: Any?) { current?.rescan() }
    @objc func revealFolder(_ sender: Any?) { if let f = current?.folder { NSWorkspace.shared.activateFileViewerSelecting([f]) } }
    @objc func fit(_ sender: Any?) { current?.call(.fit) }
    @objc func timelapse(_ sender: Any?) { current?.call(.timelapse) }
    @objc func togglePanel(_ sender: Any?) { current?.call(.togglePanel) }
    @objc func toggleShape(_ sender: Any?) { current?.call(.toggleShape) }
    @objc func toggleSidebar(_ sender: Any?) { main.split.toggleSidebar(sender) }
    @objc func semanticSearch(_ sender: Any?) { current?.call(.toggleSemantic) }
    @objc func focusSearch(_ sender: Any?) { current?.call(.focusSearch) }
    @objc func selectNumbered(_ sender: NSMenuItem) { main.selectFolder(number: sender.tag) }
    @objc func setOpenTarget(_ sender: NSMenuItem) {
        if let raw = sender.representedObject as? String, let t = OpenTarget(rawValue: raw) { Self.openTarget = t }
    }

    func menuNeedsUpdate(_ menu: NSMenu) {
        if menu === openInMenu {
            for it in menu.items { it.state = (it.representedObject as? String) == Self.openTarget.rawValue ? .on : .off }
        }
    }

    func buildMenu() {
        let mainMenu = NSMenu()
        func sub(_ title: String, _ items: [NSMenuItem]) {
            let m = NSMenu(title: title); items.forEach { m.addItem($0) }
            let it = NSMenuItem(title: title, action: nil, keyEquivalent: ""); it.submenu = m; mainMenu.addItem(it)
        }
        func item(_ t: String, _ a: Selector?, _ k: String = "", _ mods: NSEvent.ModifierFlags = .command, target: AnyObject? = nil, chain: Bool = false) -> NSMenuItem {
            let i = NSMenuItem(title: t, action: a, keyEquivalent: k); i.keyEquivalentModifierMask = mods
            i.target = chain ? nil : (target ?? self); return i
        }
        sub("Граф знаний", [
            item("О программе «Граф знаний»", #selector(NSApplication.orderFrontStandardAboutPanel(_:)), target: NSApp),
            .separator(),
            item("Скрыть", #selector(NSApplication.hide(_:)), "h", target: NSApp),
            item("Завершить", #selector(NSApplication.terminate(_:)), "q", target: NSApp),
        ])
        openInMenu.delegate = self
        for t in OpenTarget.allCases {
            let i = NSMenuItem(title: t.title, action: #selector(setOpenTarget(_:)), keyEquivalent: "")
            i.representedObject = t.rawValue; i.target = self; openInMenu.addItem(i)
        }
        let openInItem = NSMenuItem(title: "Открывать заметки в", action: nil, keyEquivalent: ""); openInItem.submenu = openInMenu
        sub("Файл", [
            item("Добавить папку…", #selector(addFolder(_:)), "o"),
            .separator(),
            item("Обновить граф", #selector(refresh(_:)), "r"),
            item("Показать папку в Finder", #selector(revealFolder(_:)), "r", [.command, .shift]),
            .separator(),
            openInItem,
            .separator(),
            item("Закрыть окно", #selector(NSWindow.performClose(_:)), "w", chain: true),
        ])
        sub("Правка", [
            item("Отменить", Selector(("undo:")), "z", chain: true),
            item("Вырезать", #selector(NSText.cut(_:)), "x", chain: true),
            item("Копировать", #selector(NSText.copy(_:)), "c", chain: true),
            item("Вставить", #selector(NSText.paste(_:)), "v", chain: true),
            item("Выделить всё", #selector(NSText.selectAll(_:)), "a", chain: true),
            .separator(),
            item("Поиск по смыслу…", #selector(semanticSearch(_:)), "k"),
            item("Фильтр по названию", #selector(focusSearch(_:)), "f"),
        ])
        var folderItems: [NSMenuItem] = []
        for n in 0..<9 {
            let i = item("Папка \(n + 1) в списке", #selector(selectNumbered(_:)), "\(n + 1)"); i.tag = n; folderItems.append(i)
        }
        sub("Вид", [
            item("Список папок", #selector(toggleSidebar(_:)), "s", [.command, .option]),
            item("Вписать граф в окно", #selector(fit(_:)), "0"),
            item("Мозг или плоский граф", #selector(toggleShape(_:)), "b"),
            item("Анимация роста", #selector(timelapse(_:)), "p"),
            item("Панель настроек", #selector(togglePanel(_:)), "g"),
            .separator(),
        ] + folderItems + [
            .separator(),
            item("Во весь экран", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control], chain: true),
        ])
        let winMenu = NSMenu(title: "Окно")
        winMenu.addItem(item("Свернуть", #selector(NSWindow.performMiniaturize(_:)), "m", chain: true))
        let wi = NSMenuItem(title: "Окно", action: nil, keyEquivalent: ""); wi.submenu = winMenu; mainMenu.addItem(wi)
        NSApp.windowsMenu = winMenu
        NSApp.mainMenu = mainMenu
    }
}

#if TESTS
runTests()   // checks/Tests.swift
#else
let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
#endif
