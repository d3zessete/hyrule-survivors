import AppKit

final class Setup: NSObject, NSApplicationDelegate, NSWindowDelegate {
    private let window = NSWindow(
        contentRect: NSRect(x: 0, y: 0, width: 660, height: 380),
        styleMask: [.titled, .closable, .miniaturizable, .resizable],
        backing: .buffered,
        defer: false
    )
    private let romfs = NSTextField(string: "")
    private let mods = NSTextField(string: "")
    private let log = NSTextView()
    private lazy var browseRomfs = NSButton(title: "Browse…", target: self, action: #selector(chooseRomfs))
    private lazy var browseMods = NSButton(title: "Browse…", target: self, action: #selector(chooseMods))
    private lazy var install = NSButton(title: "Install", target: self, action: #selector(installClicked))
    private var installing = false

    func applicationDidFinishLaunching(_ notification: Notification) {
        window.title = "Hylian Survivors Setup"
        window.delegate = self
        window.contentMinSize = NSSize(width: 530, height: 300)
        romfs.placeholderString = "Select the complete game romfs folder"
        romfs.setAccessibilityLabel("ROMFS folder")
        mods.placeholderString = "Select or create the mods folder"
        mods.setAccessibilityLabel("Mods folder")
        browseRomfs.setAccessibilityLabel("Browse for ROMFS")
        browseMods.setAccessibilityLabel("Browse for mods")

        let folders = NSGridView(views: [
            [NSTextField(labelWithString: "ROMFS folder"), romfs, browseRomfs],
            [NSTextField(labelWithString: "Mods folder"), mods, browseMods]
        ])
        folders.column(at: 1).xPlacement = .fill
        folders.rowSpacing = 10

        let scroll = NSScrollView()
        scroll.borderType = .bezelBorder
        scroll.hasVerticalScroller = true
        log.isEditable = false
        log.isRichText = false
        log.isVerticallyResizable = true
        log.autoresizingMask = [.width]
        log.textContainer?.widthTracksTextView = true
        log.textContainerInset = NSSize(width: 5, height: 5)
        log.setAccessibilityLabel("Installation progress")
        scroll.documentView = log

        install.keyEquivalent = "\r"
        guard let content = window.contentView else { return }
        for view in [folders, scroll, install] as [NSView] {
            view.translatesAutoresizingMaskIntoConstraints = false
            content.addSubview(view)
        }
        NSLayoutConstraint.activate([
            folders.topAnchor.constraint(equalTo: content.topAnchor, constant: 16),
            folders.leadingAnchor.constraint(equalTo: content.leadingAnchor, constant: 16),
            folders.trailingAnchor.constraint(equalTo: content.trailingAnchor, constant: -16),
            scroll.topAnchor.constraint(equalTo: folders.bottomAnchor, constant: 14),
            scroll.leadingAnchor.constraint(equalTo: folders.leadingAnchor),
            scroll.trailingAnchor.constraint(equalTo: folders.trailingAnchor),
            scroll.bottomAnchor.constraint(equalTo: install.topAnchor, constant: -12),
            install.trailingAnchor.constraint(equalTo: folders.trailingAnchor),
            install.bottomAnchor.constraint(equalTo: content.bottomAnchor, constant: -14)
        ])

        append("Close your game first. Setup installs HylianSurvivors and backs up the old split folders.\n")
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    @objc private func chooseRomfs() {
        chooseFolder(romfs, title: "Select the complete game romfs folder", canCreate: false)
    }

    @objc private func chooseMods() {
        chooseFolder(mods, title: "Select or create the mods folder", canCreate: true)
    }

    private func chooseFolder(_ field: NSTextField, title: String, canCreate: Bool) {
        let panel = NSOpenPanel()
        panel.message = title
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.canCreateDirectories = canCreate
        panel.directoryURL = selectedDirectory(field)
        panel.beginSheetModal(for: window) { result in
            if result == .OK, let url = panel.url {
                field.stringValue = url.path
            }
        }
    }

    private func selectedDirectory(_ field: NSTextField) -> URL? {
        let value = field.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !value.isEmpty else { return nil }
        let url: URL
        if let pastedURL = URL(string: value), pastedURL.isFileURL {
            url = pastedURL
        } else {
            url = URL(fileURLWithPath: (value as NSString).expandingTildeInPath)
        }
        var isDirectory: ObjCBool = false
        guard FileManager.default.fileExists(atPath: url.path, isDirectory: &isDirectory),
              isDirectory.boolValue else { return nil }
        return url
    }

    @objc private func installClicked() {
        log.string = ""
        guard let romfsFolder = selectedDirectory(romfs) else {
            append("Choose an existing ROMFS folder.\n")
            window.makeFirstResponder(romfs)
            return
        }
        guard let modsFolder = selectedDirectory(mods) else {
            append("Choose or create the mods folder using Browse.\n")
            window.makeFirstResponder(mods)
            return
        }
        guard let resources = Bundle.main.resourceURL else {
            append("The installer bundle is missing its resources.\n")
            return
        }

        setInstalling(true)
        append("Preparing the installer…\n")
        let process = Process()
        process.executableURL = resources.appendingPathComponent("python/bin/python3.13")
        process.arguments = ["-I", "-B", "-u", "-X", "utf8", resources.appendingPathComponent("install.py").path,
                             "--romfs", romfsFolder.path, "--mods", modsFolder.path]
        process.currentDirectoryURL = resources
        process.environment = ProcessInfo.processInfo.environment.filter { !$0.key.hasPrefix("PYTHON") }
        let pipe = Pipe()
        process.standardOutput = pipe
        process.standardError = pipe

        do {
            try process.run()
        } catch {
            append("Could not start the installer. \(error.localizedDescription)\n")
            setInstalling(false)
            return
        }
        try? pipe.fileHandleForWriting.close()
        DispatchQueue.global(qos: .userInitiated).async {
            let reader = pipe.fileHandleForReading
            var pending = Data()
            while true {
                let chunk = reader.availableData
                guard !chunk.isEmpty else { break }
                pending.append(chunk)
                if let newline = pending.lastIndex(of: 10) {
                    let end = pending.index(after: newline)
                    let lines = String(decoding: pending[..<end], as: UTF8.self)
                    pending.removeSubrange(..<end)
                    DispatchQueue.main.async { self.append(lines) }
                }
            }
            process.waitUntilExit()
            let tail = String(decoding: pending, as: UTF8.self)
            let succeeded = process.terminationReason == .exit && process.terminationStatus == 0
            DispatchQueue.main.async {
                self.append(tail)
                self.append(succeeded
                    ? "\nInstalled HylianSurvivors. You can start your game/launcher (e.g. Longshot).\n"
                    : "\nInstallation stopped. Review the error above and try again.\n")
                self.setInstalling(false)
            }
        }
    }

    private func append(_ text: String) {
        let storage = log.textStorage
        storage?.append(NSAttributedString(string: text, attributes: [
            .font: NSFont.monospacedSystemFont(ofSize: NSFont.smallSystemFontSize, weight: .regular),
            .foregroundColor: NSColor.textColor
        ]))
        log.scrollRangeToVisible(NSRange(location: storage?.length ?? 0, length: 0))
    }

    private func setInstalling(_ active: Bool) {
        installing = active
        for control in [romfs, mods, browseRomfs, browseMods, install] as [NSControl] {
            control.isEnabled = !active
        }
        install.title = active ? "Installing…" : "Install"
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool { !installing }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        installing ? .terminateCancel : .terminateNow
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

let application = NSApplication.shared
let setup = Setup()
application.setActivationPolicy(.regular)
application.delegate = setup
application.run()
