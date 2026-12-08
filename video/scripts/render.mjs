// Renders each topic video to ../app/static/videos/<slug>.mp4 (+ poster) and
// writes manifest.json for the Flask seed. Usage: node scripts/render.mjs [slug ...]
import {bundle} from '@remotion/bundler';
import {renderMedia, renderStill, selectComposition} from '@remotion/renderer';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const outVideos = path.resolve(root, '../app/static/videos');
const all = JSON.parse(fs.readFileSync(path.join(root, 'scripts.json'), 'utf8'));
const args = process.argv.slice(2);
const postersOnly = args.includes('--posters');
const wanted = args.filter((a) => !a.startsWith('--'));
const POSTER_FRAME = 120; // title scene fully settled
// Use an installed Chrome when the downloaded headless shell can't run (set BROWSER='' to disable)
const DEFAULT_CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const browserExecutable = process.env.BROWSER ?? (fs.existsSync(DEFAULT_CHROME) ? DEFAULT_CHROME : null);

const serveUrl = await bundle({entryPoint: path.join(root, 'src/index.jsx'), publicDir: path.join(root, 'public')});
for (const meta of all.filter((v) => !wanted.length || wanted.includes(v.slug))) {
  const propsFile = path.join(root, 'props', `${meta.slug}.json`);
  if (!fs.existsSync(propsFile)) { console.log(`skip ${meta.slug}: run narrate first`); continue; }
  const inputProps = JSON.parse(fs.readFileSync(propsFile, 'utf8'));
  const composition = await selectComposition({serveUrl, id: 'Topic', inputProps, browserExecutable});
  const t0 = Date.now();
  if (!postersOnly) await renderMedia({
    composition, serveUrl, inputProps, browserExecutable, codec: 'h264', crf: 27, audioBitrate: '96k',
    outputLocation: path.join(outVideos, `${meta.slug}.mp4`),
    concurrency: 4,
    onProgress: ({progress}) => process.stdout.write(`\r${meta.slug} ${(progress * 100).toFixed(0)}%   `),
  });
  await renderStill({composition, serveUrl, inputProps, browserExecutable, frame: POSTER_FRAME, imageFormat: 'jpeg', jpegQuality: 80,
    output: path.join(outVideos, `${meta.slug}.jpg`)});
  console.log(`\n${meta.slug} done in ${((Date.now() - t0) / 1000).toFixed(0)}s`);
}

// manifest of every rendered video
const manifest = all.filter((v) => fs.existsSync(path.join(outVideos, `${v.slug}.mp4`))).map((v) => {
  const p = JSON.parse(fs.readFileSync(path.join(root, 'props', `${v.slug}.json`), 'utf8'));
  const frames = p.video.scenes.reduce((n, s) => n + s.frames, 0);
  return {slug: v.slug, title: `${v.title}: ${v.subtitle}`, file: `videos/${v.slug}.mp4`,
    captions: `videos/${v.slug}.vtt`, poster: `videos/${v.slug}.jpg`, duration: Math.round((frames / 30) * 10) / 10};
});
fs.writeFileSync(path.join(outVideos, 'manifest.json'), JSON.stringify(manifest, null, 1));
console.log(`manifest: ${manifest.length} videos`);
