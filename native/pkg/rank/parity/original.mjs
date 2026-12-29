import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import ts from "typescript";

const here = (p) => fileURLToPath(new URL(p, import.meta.url));
const src = here("../../../../desktop/src/");
const file = src + "components/Palette.tsx";
const tree = ts.createSourceFile(file, readFileSync(file, "utf8"), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);

const FUNCTIONS = [
  "recommenderKey", "parseFileQuery", "touchRecent", "entryKey", "startsWord",
  "searchBucket", "byBucket", "kindPriority", "nameOf", "shortName",
];
const CONSTANTS = ["RECENTS_KEY", "MAX_RECENTS", "MAX_VISIBLE", "MAX_VISIBLE_EMPTY", "MAIN_FILE_ROWS", "FUSE_OPTIONS"];
const HOOKS = ["baseFiltered", "filtered"];

const found = new Map();
const visit = (node) => {
  if (ts.isFunctionDeclaration(node) && FUNCTIONS.includes(node.name?.text)) found.set(node.name.text, node.getText());
  if (ts.isVariableStatement(node)) {
    const decl = node.declarationList.declarations[0];
    const name = decl.name.getText();
    if (CONSTANTS.includes(name)) found.set(name, node.getText());
    if (HOOKS.includes(name)) found.set(name, decl.initializer.arguments[0].getText());
  }
  ts.forEachChild(node, visit);
};
visit(tree);
const take = (name) => {
  if (!found.has(name)) throw new Error(`${name} is gone from Palette.tsx`);
  return found.get(name);
};

const module = `
import Fuse from "./node_modules/fuse.js/dist/fuse.mjs";
import { isAgent, isApp, isClipboard, isCommand, isDocker, isFile, isGitHubIssue, isGitHubPr, isSkill, isVite } from "./types.gen.mjs";
import { evaluateMath } from "./calc.gen.mjs";
let recentsCache: any = {};
let clock = 0;
const loadRecents = () => recentsCache;
const localStorage = { setItem() {} };
const Date = { now: () => clock };
${CONSTANTS.map(take).join("\n")}
${FUNCTIONS.map(take).join("\n")}
export { evaluateMath, parseFileQuery, entryKey, recommenderKey };
export function touch(recents: any, key: string, now: number) {
  recentsCache = recents;
  clock = now;
  touchRecent(key);
  return recentsCache;
}
export function rank({ entries, files, recents, scores, query, filter }: any) {
  recentsCache = recents;
  const kindFilter = filter;
  const deferredQuery = query;
  const visibleEntries = kindFilter ? entries.filter((e: any) => e.kind === kindFilter) : entries;
  const recommenderEnabled = true;
  const scoreMap = new Map<string, number>(Object.entries(scores));
  const getFuse = () => new Fuse(visibleEntries, FUSE_OPTIONS);
  const fileEntries = files;
  const fileEntriesFor = query;
  const baseFiltered = (${take("baseFiltered")})();
  const filtered = (${take("filtered")})();
  return filtered.map(entryKey);
}
`;

const emit = (name, text) =>
  writeFileSync(here(`${name}.gen.mjs`), ts.transpile(text, { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext }));
emit("palette", module);
emit("types", readFileSync(src + "types.ts", "utf8"));
emit("calc", readFileSync(src + "calc.ts", "utf8"));
