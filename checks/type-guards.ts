/* Проверка самих типов: каждая строка под @ts-expect-error повторяет старую ошибку.
   Если кто-то ослабит types.d.ts и ошибка перестанет быть ошибкой, tsc упадёт здесь. */
declare const anyNode: GraphNode;
declare const bridge: NativeBridge;

// @ts-expect-error серый узел и тег — не файл, открыть их нельзя (клик ничего не делал)
bridge.postMessage({action: "open", path: anyNode.id, reveal: false});
if (isFile(anyNode)) bridge.postMessage({action: "open", path: anyNode.id, reveal: false});

// @ts-expect-error приложение не запускает индексацию DigUp, такой команды нет
bridge.postMessage({action: "index"});

const hiddenTypes = new Set(opt.hiddenTypes);
// @ts-expect-error у заметки без типа typeOf() пустой, фильтр её пропускал; нужен typeKey()
hiddenTypes.has(typeOf("a.md"));
hiddenTypes.has(typeKey("a.md"));

// @ts-expect-error новый вид узла надо сначала добавить в NodeType, тогда tsc укажет на clickAction
const unknownKind: NodeType = "folder";

// @ts-expect-error такого элемента на странице нет
$("serach");
