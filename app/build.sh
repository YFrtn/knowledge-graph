#!/bin/zsh
# Собирает «Граф знаний.app» и кладёт копию в /Applications.
set -e
cd "$(dirname "$0")"
ROOT=..
APP="$ROOT/Граф знаний.app"
BUILD=build
mkdir -p "$BUILD"

# graph.html уже лежит готовым; пересобираем, только если есть эталонная страница навыка obsidian-graph
if [ -f "$HOME/.claude/skills/obsidian-graph/assets/graph.html" ]; then python3 "$ROOT/engine/patch.py" >/dev/null; fi
python3 make_icon.py "$BUILD" >/dev/null
rm -rf "$BUILD/car" && mkdir -p "$BUILD/car"
xcrun actool "$BUILD/AppIcon.icon" --compile "$BUILD/car" --platform macosx --minimum-deployment-target 14.0 \
  --app-icon AppIcon --output-partial-info-plist "$BUILD/car/partial.plist" >/dev/null

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
swiftc -O -swift-version 5 -target arm64-apple-macos14.0 \
  -framework Cocoa -framework WebKit -framework CoreServices \
  -o "$APP/Contents/MacOS/GrafZnaniy" main.swift Scanner.swift Semantic.swift
cp "$ROOT/engine/graph.html" "$ROOT/engine/brain.js" "$ROOT/engine/brain-data.js" "$APP/Contents/Resources/"
cp "$BUILD/AppIcon.icns" "$APP/Contents/Resources/AppIcon.icns"
cp "$BUILD/car/Assets.car" "$APP/Contents/Resources/Assets.car"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Граф знаний</string>
  <key>CFBundleDisplayName</key><string>Граф знаний</string>
  <key>CFBundleIdentifier</key><string>kz.yeraly.graf-znaniy</string>
  <key>CFBundleExecutable</key><string>GrafZnaniy</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundleIconName</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>LSMinimumSystemVersion</key><string>14.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSPrincipalClass</key><string>NSApplication</string>
  <key>LSApplicationCategoryType</key><string>public.app-category.productivity</string>
  <key>CFBundleDocumentTypes</key><array><dict>
    <key>CFBundleTypeName</key><string>Папка</string>
    <key>CFBundleTypeRole</key><string>Viewer</string>
    <key>LSItemContentTypes</key><array><string>public.folder</string></array>
    <key>LSHandlerRank</key><string>Alternate</string>
  </dict></array>
</dict></plist>
PLIST
codesign --force --deep -s - "$APP" >/dev/null 2>&1
echo "собрано: $APP"
if [ "$1" = "install" ]; then
  rm -rf "/Applications/Граф знаний.app" && mv "$APP" /Applications/ && echo "установлено в /Applications"
fi
