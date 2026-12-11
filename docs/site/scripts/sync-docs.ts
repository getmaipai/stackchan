// Builds content/docs and content/release.json from the repo's own files, so the site never holds a second copy.
// Run: bun scripts/sync-docs.ts [--require-gate]
//
// 0. Extra page roots (docs-sources.json) are included and gated the same way as the repo's own pages.
// 1. Publish rule: a file under <repo>/docs is a page only if its front matter has `type:` and `audience:`.
//    No front matter means a log, plan or note: skipped, never published. Half a front matter fails the sync.
// 2. Docs gate: runs the org standards core's docs gate (std-v0.4.2) on this repo and on each repo that owns a shared
//    source folder, then its publish check on every file copied. Missing core: a warning, or a stop with --require-gate.
// 3. Release highlights: the newest released CHANGELOG.md section becomes content/release.json for the landing page.
import { spawnSync } from 'node:child_process';
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';

const STD_TAG = 'std-v0.4.2';
const repoRoot = resolve('../..'); // <repo>/docs/site -> <repo>
const docsRoot = join(repoRoot, 'docs');
const out = resolve('content');
const requireGate = process.argv.includes('--require-gate');

// --- docs gate -------------------------------------------------------------------------------
// The org standards core's docs gate (std-v0.4.2): `bun <core>/standards/bin/docs-gate.ts <repo-root>` checks every
// page of one repo against docs/.docs-gate-baseline.json; `--publishable <file>...` refuses a file with no front matter.
// A shared source folder belongs to another repo, so that repo is gated too (its own baseline applies).
// Adopting an existing repo: write the baseline once with `bun <core>/standards/bin/docs-gate.ts . --write-baseline`.
let gateScript = '';
function findGate() {
  const stdRepo = resolve(process.env.MAIPAI_STANDARDS_DIR ?? join(repoRoot, '..', '.github'));
  const ensure = join(stdRepo, 'standards/bin/ensure-tag.sh');
  const tagged = existsSync(ensure) ? spawnSync('bash', [ensure, STD_TAG], { encoding: 'utf8' }) : null;
  const dir = tagged && tagged.status === 0 ? tagged.stdout.trim().split('\n').pop()! : '';
  const script = dir ? join(dir, 'standards/bin/docs-gate.ts') : '';
  if (script && existsSync(script)) return script;
  const msg = `docs gate not available: ${STD_TAG} was not found through ${stdRepo} (set MAIPAI_STANDARDS_DIR to a getmaipai/.github checkout).`;
  if (requireGate) { console.error(`${msg} --require-gate is set, so the sync stops.`); process.exit(1); }
  console.warn(`WARNING: ${msg} Local build continues; publishing needs the gate.`);
  return '';
}
function runDocsGate(extraDirs: string[]) {
  gateScript = findGate();
  if (!gateScript) return;
  const roots = new Set([repoRoot]);
  for (const d of extraDirs) {
    const top = spawnSync('git', ['-C', d, 'rev-parse', '--show-toplevel'], { encoding: 'utf8' });
    if (top.status !== 0) { console.error(`${d} is not inside a git repository, so the docs gate cannot check it. Point "from" at a checked-out repo.`); process.exit(1); }
    roots.add(top.stdout.trim());
  }
  for (const root of roots) {
    const r = spawnSync('bun', [gateScript, root], { stdio: 'inherit' });
    if (r.status !== 0) { console.error(`docs gate failed for ${root}. Fix the pages listed above, then run the sync again.`); process.exit(1); }
  }
}
/** Publish check: every file about to be copied must have type and audience front matter. */
function runPublishable(files: string[]) {
  if (!gateScript || !files.length) return;
  const r = spawnSync('bun', [gateScript, '--publishable', ...files], { stdio: 'inherit' });
  if (r.status !== 0) { console.error('A file without type and audience front matter cannot be published.'); process.exit(1); }
}

// --- pages -----------------------------------------------------------------------------------
// Sources: this repo's docs/ (served as /docs/user and /docs/developers by audience) plus any extra roots
// declared in docs-sources.json, so pages shared by several repos live once and are included at build time:
//   { "sources": [ { "from": "../other-repo/docs/user/shared", "into": "user/shared" } ] }
// `from` is relative to this repo's root and must exist (a sibling checkout); `into` is the folder under /docs.
type Doc = { abs: string; slug: string; type: string; body: string; shared: boolean };
type Source = { from: string; into: string };
const SKIP_DIRS = new Set(['site', 'node_modules', 'images', 'design', 'plans', 'reports', 'archive']);
const manifestFile = resolve('docs-sources.json');
const extra: Source[] = existsSync(manifestFile) ? (JSON.parse(readFileSync(manifestFile, 'utf8')).sources ?? []) : [];
const extraDirs = extra.map((e) => resolve(repoRoot, e.from));
for (const [i, e] of extra.entries()) {
  if (!e.from || !e.into || e.into.startsWith('/') || e.into.includes('..')) {
    console.error(`docs-sources.json entry ${i + 1}: needs "from" and a relative "into" with no "..".`); process.exit(1);
  }
  if (!existsSync(extraDirs[i]!)) {
    console.error(`docs-sources.json: ${e.from} does not exist (resolved to ${extraDirs[i]}). Check out that repo next to this one and retry.`); process.exit(1);
  }
}
runDocsGate(extraDirs);

function front(text: string): Record<string, string> | null {
  const m = text.match(/^---\n([\s\S]*?)\n---\n/);
  if (!m) return null;
  const fm: Record<string, string> = {};
  for (const line of m[1]!.split('\n')) {
    const kv = line.match(/^([a-z_-]+):\s*(.*)$/);
    if (kv) fm[kv[1]!] = kv[2]!.replace(/^["']|["']$/g, '');
  }
  return fm;
}

const docs: Doc[] = [];
let skipped = 0;
function collect(root: string, slugFor: (rel: string, fm: Record<string, string>) => string, shared: boolean) {
  const walk = (d: string) => {
    for (const name of readdirSync(d).sort()) {
      const p = join(d, name);
      if (statSync(p).isDirectory()) { if (!SKIP_DIRS.has(name)) walk(p); continue; }
      if (!name.endsWith('.md')) continue;
      const text = readFileSync(p, 'utf8');
      const fm = front(text);
      if (!fm || (!fm.type && !fm.audience)) { skipped++; continue; }
      if (!fm.type || !fm.audience) {
        console.error(`${p}: front matter needs both type and audience; fix it or remove it.`);
        process.exit(1);
      }
      docs.push({ abs: p, slug: slugFor(relative(root, p).replace(/\.md$/, ''), fm), type: fm.type, body: text.replace(/^---\n[\s\S]*?\n---\n+/, ''), shared });
    }
  };
  walk(root);
}
// The repo's own pages: by audience, flat by file name (as before).
collect(docsRoot, (rel, fm) => `${fm.audience === 'developer' ? 'developers' : 'user'}/${rel.split('/').pop()}`, false);
// Extra roots: keep their folder shape under `into`. The repo's own docs/ comes first, so a clash is reported, not silently won.
extra.forEach((e, i) => {
  if (resolve(extraDirs[i]!).startsWith(docsRoot + '/')) return; // already collected as the repo's own
  collect(extraDirs[i]!, (rel) => `${e.into}/${rel}`, true);
});
const seen = new Map<string, string>();
for (const d of docs) {
  const prev = seen.get(d.slug);
  if (prev) { console.error(`Two sources publish /docs/${d.slug}: ${prev} and ${d.abs}. Rename one or change "into".`); process.exit(1); }
  seen.set(d.slug, d.abs);
}

// Relative links between pages become site links; a relative link to anything unpublished fails (the gate's link-dead rule).
const urlBySource = new Map(docs.map((d) => [d.abs, `/docs/${d.slug.replace(/\/index$/, '')}`]));
// Pictures: docs/images is copied to public/docs-images and `../images/x` references point there (the base path is added for a project site).
const imgBase = '/docs-images/';
const imagesSrc = join(docsRoot, 'images');
if (existsSync(imagesSrc)) { rmSync('public/docs-images', { recursive: true, force: true }); cpSync(imagesSrc, 'public/docs-images', { recursive: true }); }
function relink(d: Doc, body: string): string {
  body = body.replace(/ ?<!-- prose-lint: allow -->/g, ''); // gate markers are not page content
  // A tag inside a heading breaks the table of contents; say it in words there.
  body = body.replace(/^(#{1,6} .*?) ?<span class="[^"]*">([^<]*)<\/span>/gm, '$1 ($2)');
  // Raw HTML pictures (src="...") are not touched by Next's base path; markdown pictures are.
  body = body.replace(/src="((?:\.\.\/)+)images\//g, `src="${process.env.DOCS_BASE_PATH ?? ''}/docs-images/`);
  body = body.replace(/((?:\.\.\/)+)images\//g, imgBase);
  return body.replace(/\]\(([^)\s]+?)(#[^)\s]*)?\)/g, (m, target: string, hash = '') => {
    if (/^(https?:|mailto:|#|\/)/.test(target) || !/\.md$/.test(target)) return m;
    const hit = urlBySource.get(resolve(dirname(d.abs), target));
    if (hit) return `](${hit}${hash})`;
    console.error(`${d.abs}: link "${target}" points to a file that is not a published page. Link a published page or use a full web address.`);
    process.exit(1);
  });
}

runPublishable(docs.map((d) => d.abs));

const clean = (s: string) => s.replace(/\[([^\]]+)\]\([^)]*\)/g, '$1').replace(/[`*_]/g, '').replace(/\s+/g, ' ').trim();
rmSync(out, { recursive: true, force: true });
const pagesIn = new Map<string, Set<string>>(); // folder under docs -> entries (pages, then sub-folders)
const add = (dir: string, entry: string) => pagesIn.set(dir, (pagesIn.get(dir) ?? new Set()).add(entry));
for (const d of docs) {
  const h1 = d.body.match(/^# (.+)$/m);
  const title = h1 ? clean(h1[1]!) : d.slug;
  const body = relink(d, d.body.replace(/^# .+\n+/m, ''));
  const para = body.split(/\n\s*\n/).map((x) => x.trim()).find((x) => x && !/^(#|<|[-*>|]|\d+\.|```)/.test(x)) ?? '';
  let description = clean(para);
  if (description.length > 160) description = description.slice(0, 157).replace(/\s+\S*$/, '') + '...';
  const file = join(out, 'docs', `${d.slug}.md`);
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, `---\ntitle: ${JSON.stringify(title)}\ndescription: ${JSON.stringify(description)}\n---\n\n${body}`);
  const parts = d.slug.split('/');
  add(parts.slice(0, -1).join('/'), parts[parts.length - 1]!);
  for (let i = parts.length - 1; i > 0; i--) add(parts.slice(0, i - 1).join('/'), parts[i - 1]!);
}
const titles: Record<string, string> = { user: 'User guide', developers: 'Developer guide' };
for (const [dir, entries] of pagesIn) {
  if (!dir) continue;
  const pages = [...entries].sort((a, b) => (a === 'index' ? -1 : b === 'index' ? 1 : 0));
  writeFileSync(join(out, 'docs', dir, 'meta.json'), JSON.stringify({ title: titles[dir] ?? dir.split('/').pop()!.replace(/-/g, ' ').replace(/^./, (c) => c.toUpperCase()), pages }, null, 2) + '\n');
}
mkdirSync(join(out, 'docs'), { recursive: true });
writeFileSync(join(out, 'docs', 'meta.json'), JSON.stringify({ pages: ['index', ...[...(pagesIn.get('') ?? [])]] }, null, 2) + '\n');
const feat = JSON.parse(readFileSync(resolve('features.json'), 'utf8')) as { hero: { lead: string } };
writeFileSync(join(out, 'docs', 'index.md'), `---\ntitle: Documentation\ndescription: ${JSON.stringify(feat.hero.lead)}\n---\n\n**No robot yet?** [Try the playground](https://getmaipai.github.io/stackchan/playground/): a StackChan in your browser (the virtual renderer, not a real unit; nothing leaves the page, physics mode is not included). The guide is [Try the virtual playground](/docs/user/try-the-virtual-playground).\n\n![The virtual StackChan playground: a 3D robot, its screen and the tool panel.](/docs-images/hero-playground.gif)\n\nStart with the user guide. The developer guide is for people who build on or work on the project.\n`);

// --- release highlights ------------------------------------------------------------------------
const release = { version: '', date: '', bullets: [] as string[] };
const changelog = join(repoRoot, 'CHANGELOG.md');
if (existsSync(changelog)) {
  const lines = readFileSync(changelog, 'utf8').split('\n');
  const start = lines.findIndex((l) => /^## /.test(l) && !/unreleased/i.test(l));
  if (start >= 0) {
    const head = lines[start]!.replace(/^## /, '');
    release.version = (head.match(/\[?v?(\d+\.\d+\.\d+[^\]\s]*)\]?/) ?? [])[1] ?? head;
    release.date = (head.match(/\d{4}-\d{2}-\d{2}/) ?? [''])[0];
    for (const l of lines.slice(start + 1)) {
      if (/^## /.test(l)) break;
      const b = l.match(/^[-*] (.+)$/);
      if (b && release.bullets.length < 5) release.bullets.push(clean(b[1]!));
    }
  }
}
writeFileSync(join(out, 'release.json'), JSON.stringify(release, null, 2) + '\n');
console.log(`Wrote ${docs.length} doc pages (${skipped} files without front matter skipped), release ${release.version || 'none'}.`);
