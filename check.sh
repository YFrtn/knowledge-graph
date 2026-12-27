#!/bin/zsh
# Все проверки разом: одинаково на Mac и в GitHub Actions. Что от чего защищает — checks/README.md.
#   ./check.sh             всё (части независимы и идут одновременно)
#   ./check.sh page types  только названные части: lint, types, page, swift, bundle
cd "$(dirname "$0")"
OUT=build.noindex; mkdir -p $OUT/log
[ -d node_modules ] || npm ci || exit 1

# правила линтера, их собственные тесты, и graph.html, собранный из patch.py, а не поправленный руками
lint() {
  npx ast-grep test -c checks/sgconfig.yml --skip-snapshot-tests | tail -1 &&
  npx ast-grep scan -c checks/sgconfig.yml app engine --globs '!engine/base.html' --globs '!engine/brain-data.js' &&
  python3 -W error engine/patch.py --check &&
  python3 -W error -c 'import ast, pathlib; [ast.parse(p.read_text(encoding="utf-8"), str(p)) for d in ("app", "engine") for p in pathlib.Path(d).glob("*.py")]'
}
# код страницы
types() { node checks/page-script.mjs && npx tsc -p checks && echo "ok: типы" }
# поведение страницы в WebKit
page() { node --test --test-reporter=spec checks/page.test.mjs }
# сборка программы и её содержимое
bundle() { app/build.sh && zsh checks/bundle.sh "$OUT/Граф знаний.app" }
# Swift-часть вместе с настоящей страницей в WKWebView; заодно пишет contract.ts и сверяет его с types.d.ts
swift() {
  local t=$OUT/tests
  rm -rf $t && mkdir -p $t && cp engine/graph.html engine/*.js $t/ &&
  swiftc -D TESTS -swift-version 5 -target arm64-apple-macos14.0 -framework Cocoa -framework WebKit -framework CoreServices \
    -o $t/GrafTests app/*.swift checks/Tests.swift &&
  $t/GrafTests checks/fixture $OUT/contract.ts &&
  { defaults delete GrafTests >/dev/null 2>&1; rm -f ~/Library/Preferences/GrafTests.plist; true } &&   # положение тестового окна
  npx tsc -p checks/tsconfig.contract.json && echo "ok: ответ сканера и сообщения совпадают с types.d.ts"
}

parts=($@); (( $#parts )) || parts=(lint types page swift bundle)
pids=()
for p in $parts; do
  (( $+functions[$p] )) || { echo "нет части «$p»"; exit 2 }
  $p > $OUT/log/$p.txt 2>&1 &
  pids+=($!)
done
bad=()
for i in {1..$#parts}; do
  wait $pids[$i] || bad+=($parts[$i])
  print -P "\n%B— $parts[$i]%b"; cat $OUT/log/$parts[$i].txt
done
if (( $#bad )); then print -P "\n%B%F{red}Не прошли: $bad%f%b"; exit 1; fi
print -P "\n%B%F{green}Все проверки пройдены%f%b"
