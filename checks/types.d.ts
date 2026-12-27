/* Типы страницы графа. Код остаётся обычным JavaScript, tsc только проверяет его (npm run check).
   Главное здесь — «клеймёные» строки: путь файла и тип заметки нельзя перепутать с просто строкой. */

/** Путь существующего файла внутри папки. Имя серого узла или тега сюда не подходит: открывать там нечего. */
type FilePath = string & {readonly __file: unique symbol};
/** Ключ типа заметки, «Без типа» тоже ключ. Получить можно только через typeKey(). */
type TypeKey = string & {readonly __typeKey: unique symbol};

/** То, что присылает Scanner.swift. Настоящий ответ сканера сверяется с этим типом в build.noindex/contract.ts. */
interface RawGraph<P = FilePath> {
  title: string;
  root: string;
  files: {path: P; ctime: number; mtime: number}[];
  resolvedLinks: Record<string, Record<string, number>>;
  unresolvedLinks: Record<string, Record<string, number>>;
  tags: Record<string, string[]>;
  titles: Record<string, string>;
  types: Record<string, string>;
  typeColors: Record<string, string>;
  conflicts: Conflict<P>[];
}
interface Conflict<P = FilePath> {note: P; between: P[]; status: string; severity: string; likely: P | null; title: string}

/** Страница → приложение. Список action обязан совпадать с enum PageAction в main.swift (contract.ts). */
type PageMessage =
  | {action: "open"; path: FilePath; reveal: boolean}
  | {action: "semantic"; q: string; seq: number}
  | {action: "theme"; theme: Theme}
  | {action: "choose"}
  | {action: "log"; text: string};

type Theme = "auto" | "light" | "dark";
interface NativeBridge {postMessage(message: PageMessage): void}

interface NodeBase {
  color: string | null; x: number; y: number; vx: number; vy: number; fx: number | null; fy: number | null;
  fade: number; weight: number; index: number; forward: Record<string, GraphLink>; reverse: Record<string, GraphLink>;
  /** место на модели мозга */ b?: any; c?: any; front?: any;
}
interface FileNode extends NodeBase {type: "" | "focused" | "attachment"; id: FilePath}
interface NameNode extends NodeBase {type: "unresolved" | "tag"; id: string}
type GraphNode = FileNode | NameNode;
type NodeType = GraphNode["type"];
interface GraphLink {source: GraphNode; target: GraphNode; alpha: number; bias?: any; base?: any}
type NodeDraft = {type: NodeType; color?: string | null; links: Record<string, boolean>};
type GraphDraft = {nodes: Record<string, NodeDraft>; weights?: Record<string, number>; numLinks?: number};

/** Что делает клик по узлу. «Ничего» здесь нет намеренно: у каждого вида узла есть видимый ответ. */
type ClickAction =
  | {do: "open"; path: FilePath; note: string}
  | {do: "filter"; query: string}
  | {do: "explain"; text: string};

interface Options {
  mode: "global" | "local"; localFile: string | null; localJumps: number; localForelinks: boolean; localBacklinks: boolean; localInterlinks: boolean;
  search: string; showTags: boolean; showAttachments: boolean; hideUnresolved: boolean; showOrphans: boolean; colorGroups: {query: string; color: string}[];
  showArrow: boolean; textFadeMultiplier: number; nodeSizeMultiplier: number; lineSizeMultiplier: number;
  centerStrength: number; repelStrength: number; linkStrength: number; linkDistance: number;
  colorByType: boolean; hiddenTypes: TypeKey[]; timelapseSpeed: "vslow" | "slow" | "mid" | "fast" | "vfast";
  shape: "brain" | "flat"; theme: Theme; brainSolid: number; brainSpin: boolean; brainPulse: boolean; brainLabels: boolean;
  showConflicts: boolean; showResolvedConflicts: boolean; brainSeen?: boolean;
}

interface Renderer {
  nodes: GraphNode[]; lookup: Record<string, GraphNode>; links: GraphLink[];
  scale: number; targetScale: number; panX: number; panY: number; zoomX: number | null; zoomY: number | null;
  hover: GraphNode | null; drag: GraphNode | null; colors: Record<string, string>; idle: number; w: number; h: number; dpr: number; focus: string | null;
  autoFit?: boolean; fitTick?: number; lastRadius?: number; focusTo?: {x: number; y: number; b?: any} | null;
  hits?: Set<string> | null; semSel?: GraphNode | null; confSel?: string | null;
}
interface Simulation {
  nodes: GraphNode[]; links: GraphLink[]; alpha: number; alphaTarget: number; alphaMin: number; alphaDecay: number;
  center: number; linkK: number; linkDist: number; repel: number; collideR: number; collideK: number; deg: null;
  setLinks(): void; jiggle(): number; tick(): void; kick(alpha: number): void;
}
interface SearchHit {path: FilePath; excerpt: string; score?: number}
interface SearchState {seq: number; items: SearchHit[]; sel: number; timer: any; open: boolean}
interface TrailState {ids: FilePath[]; last: FilePath | null; beaconUntil: number; pending: boolean; view?: {s: number; x: number; y: number; w: number; h: number}}

/** Вид «Мозг» собирает своё состояние на ходу, поэтому описано только то, чем пользуется страница. */
interface Brain {
  ready: boolean; userView: boolean; lastTouch: number; light?: boolean;
  on(): boolean; init(): void; layout(fresh: boolean): void; data(): void; apply(): void; theme(): void; tellTheme(): void;
  setTheme(theme: Theme, quiet?: boolean): void; toggle(shape?: Options["shape"]): void;
  fit(): void; fitScale(): number; show(nodes: GraphNode[]): void; step(): void; draw(): void; touch(): void;
  pick(x: number, y: number): GraphNode | null; drag(down: any, dx: number, dy: number, e: PointerEvent): void;
  [detail: string]: any;
}

interface ObsidianGraphApi {
  load(raw: RawGraph | null): void; update(raw: RawGraph): void; render(): void; fitView(estimate: boolean, quiet?: boolean): void;
  toggleShape(shape?: Options["shape"]): void; setTheme(theme: Theme): void; onReturn(): void;
  openSemantic(): void; toggleSemantic(): void; closeSemantic(): void; semanticResults(seq: number, items: SearchHit[] | null, status: string): void;
  clickNode(id: string): boolean; [debug: string]: any;
}

/* Событие от элемента страницы: target уже нужного вида, а не «EventTarget или null» */
type Found = {closest(selector: string): HTMLElement | null};
type PageEvent<T> = PointerEvent & WheelEvent & KeyboardEvent & {target: Found & T & HTMLElement};
type Live<T> = Omit<T, "addEventListener" | "onclick" | "onchange" | "oninput"> & {
  addEventListener(type: string, handler: (e: PageEvent<T>) => void, options?: AddEventListenerOptions): void;
  onclick: ((e: PageEvent<T>) => void) | null; onchange: ((e: PageEvent<T>) => void) | null; oninput: ((e: PageEvent<T>) => void) | null;
};
interface FieldElement extends Omit<HTMLInputElement, "value"> {value: any}
interface ChoiceElement extends Omit<HTMLSelectElement, "value"> {value: any}
type Field = Live<FieldElement>;
type Choice = Live<ChoiceElement>;
type Box = Live<HTMLDivElement>;
/** Все id, к которым обращается код. Опечатка или удалённый элемент — ошибка типов (и тест «id на месте»). */
interface PageElements {
  title: Box; panel: Box; types: Box; groups: Box; conflicts: Box; localBox: Box; localJumpsV: Box; trail: Box; sem: Box; semList: Box; semStatus: Box;
  typesBox: Box; confBox: Box; brainBox: Box; forcesBox: Box;
  btnReset: Box; btnToggle: Box; btnTimelapse: Box; btnFit: Box; btnChoose: Box; addGroup: Box; typesAll: Box; typesNone: Box;
  search: Field; semQ: Field; localJumps: Field; colorByType: Field; showConflicts: Field; showResolvedConflicts: Field; brainSolid: Field;
  brainSpin: Field; brainPulse: Field; brainLabels: Field; showTags: Field; showAttachments: Field; hideUnresolved: Field; showOrphans: Field; showArrow: Field;
  localForelinks: Field; localBacklinks: Field; localInterlinks: Field; textFadeMultiplier: Field; nodeSizeMultiplier: Field; lineSizeMultiplier: Field;
  centerStrength: Field; repelStrength: Field; linkStrength: Field; linkDistance: Field;
  mode: Choice; localFile: Choice; shape: Choice; theme: Choice; timelapseSpeed: Choice;
}

interface Window {
  webkit?: {messageHandlers?: {graph?: NativeBridge}};
  ObsidianGraph: ObsidianGraphApi;
  BRAIN_DATA?: any;
  __pulse(): void;
}
declare var ObsidianGraph: ObsidianGraphApi;
