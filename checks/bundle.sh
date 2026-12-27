#!/bin/zsh
# Собранная программа: то, что actool и codesign пропускают молча.
set -e
APP="$1"
fail(){ echo "✗ $1"; exit 1 }

# программа вне *.noindex появляется в Spotlight второй копией
extra=$(find . -name node_modules -prune -o -name '*.noindex' -prune -o -name '.claude' -prune -o -name '*.app' -print)
[ -z "$extra" ] || fail "программа собрана там, где её видит Spotlight: $extra"
# Рисунок тёмной иконки однажды не попал в Assets.car (actool молча выбросил вариант, заданный через image-name-specializations), а сборка прошла без ошибок
ICON="${APP:h}/AppIcon.icon"
car=$(xcrun assetutil --info "$APP/Contents/Resources/Assets.car")
for layer in "$ICON"/Assets/*.png; do
  echo "$car" | grep -q "AppIcon_Assets.*/${layer:t:r}\"" || fail "в Assets.car нет рисунка иконки ${layer:t}"
done
looks=$(echo "$car" | grep '"Appearance"' | sort -u)
for want in NSAppearanceNameAqua NSAppearanceNameDarkAqua; do
  echo "$looks" | grep -q "\"$want\"" || fail "в Assets.car нет иконки для $want. Есть: $looks"
done

# страница зовёт соседние файлы по имени, их легко забыть в build.sh
for f in $(grep -oE '<script src="[^"]+"' engine/graph.html | cut -d'"' -f2); do
  [ -f "$APP/Contents/Resources/$f" ] || fail "graph.html просит $f, а в программе его нет"
done
codesign --verify --deep "$APP" || fail "подпись не сходится"

echo "ok: иконки, файлы страницы, подпись, место сборки"
