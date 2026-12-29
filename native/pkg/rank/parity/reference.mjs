import * as original from "./palette.gen.mjs";
import { calcCase, collationCase, fileQueryCase, longCase, rankCase, recentsCase, trainCase } from "./cases.mjs";

const fileSearch = (query) => {
  const o = original.parseFileQuery(query);
  return {
    ...(o.query ? { query: o.query } : {}),
    ...(o.extensions ? { extensions: o.extensions } : {}),
    images: o.category === "image",
    folders: !!o.folders,
    newest_first: !!o.sort_by_mtime,
    ...(o.limit ? { limit: o.limit } : {}),
  };
};
const touched = ({ recents, key, now_ms }) =>
  Object.entries(original.touch(recents, key, now_ms)).map(([key, at_ms]) => ({ key, at_ms }));

const cases = (n, make) => Array.from({ length: n }, () => make(original));
const answered = (n, make, answer) => cases(n, make).map((input) => ({ input, want: answer(input) }));

const training = cases(300, trainCase);
print(JSON.stringify({
  training,
  rank: answered(4000, rankCase, original.rank),
  collation: answered(1500, collationCase, original.rank),
  calc: answered(6000, calcCase, original.evaluateMath),
  files: answered(1000, fileQueryCase, fileSearch),
  recents: answered(500, recentsCase, touched),
  long: answered(1000, longCase, original.rank),
}));
