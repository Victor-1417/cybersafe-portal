// Generates narration WAV files with macOS `say`, measures them, and writes
// props/<slug>.json (scene frame counts) and WebVTT captions for the website.
// Usage: node scripts/narrate.mjs [slug ...]   (env VOICE, RATE)
import {execFileSync} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const FPS = 30;
const VOICE = process.env.VOICE || 'Tara';
const RATE = process.env.RATE || '168';
const PAD = 0.9; // seconds of breathing room after each scene's narration
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const outVideos = path.resolve(root, '../app/static/videos');
fs.mkdirSync(outVideos, {recursive: true});
fs.mkdirSync(path.join(root, 'props'), {recursive: true});

const wavSeconds = (file) => {
  const b = fs.readFileSync(file);
  // walk RIFF chunks to find fmt and data
  let off = 12, byteRate = 0, dataLen = 0;
  while (off + 8 <= b.length) {
    const id = b.toString('ascii', off, off + 4);
    const len = b.readUInt32LE(off + 4);
    if (id === 'fmt ') byteRate = b.readUInt32LE(off + 16);
    if (id === 'data') { dataLen = Math.min(len, b.length - off - 8); break; }
    off += 8 + len + (len % 2);
  }
  return dataLen / byteRate;
};

const ts = (s) => {
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = (s % 60).toFixed(3);
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${sec.padStart(6, '0')}`;
};

// split narration into caption chunks of <= ~90 chars at sentence/comma boundaries
const chunks = (text) => {
  const sentences = text.match(/[^.!?]+[.!?]*/g).map((s) => s.trim()).filter(Boolean);
  const out = [];
  for (const s of sentences) {
    if (s.length <= 90) { out.push(s); continue; }
    let cur = '';
    for (const part of s.split(/(?<=,)\s+/)) {
      if ((cur + ' ' + part).trim().length > 90 && cur) { out.push(cur.trim()); cur = part; }
      else cur = (cur + ' ' + part).trim();
    }
    if (cur) out.push(cur.trim());
  }
  return out;
};

const all = JSON.parse(fs.readFileSync(path.join(root, 'scripts.json'), 'utf8'));
const wanted = process.argv.slice(2);
for (const video of all.filter((v) => !wanted.length || wanted.includes(v.slug))) {
  const dir = path.join(root, 'public/audio', video.slug);
  fs.mkdirSync(dir, {recursive: true});
  let t = 0;
  const cues = [];
  video.scenes.forEach((scene, i) => {
    const wav = path.join(dir, `${i}.wav`);
    execFileSync('say', ['-v', VOICE, '-r', RATE, '-o', wav, '--data-format=LEI16@22050', scene.say]);
    const secs = wavSeconds(wav);
    scene.audio = `audio/${video.slug}/${i}.wav`;
    scene.frames = Math.ceil((secs + PAD) * FPS) + 6;
    // captions: spread chunks across the spoken part proportional to length
    const parts = chunks(scene.say);
    const total = parts.reduce((n, p) => n + p.length, 0);
    let start = t + 0.2;
    for (const p of parts) {
      const d = (secs * p.length) / total;
      cues.push([start, start + d, p]);
      start += d;
    }
    t += scene.frames / FPS;
  });
  const vtt = 'WEBVTT\n\n' + cues.map(([a, b, txt], i) => `${i + 1}\n${ts(a)} --> ${ts(b)}\n${txt}\n`).join('\n');
  fs.writeFileSync(path.join(outVideos, `${video.slug}.vtt`), vtt);
  fs.writeFileSync(path.join(root, 'props', `${video.slug}.json`), JSON.stringify({video}, null, 1));
  console.log(`${video.slug}: ${video.scenes.length} scenes, ${t.toFixed(1)}s`);
}
