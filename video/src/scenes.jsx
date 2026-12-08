import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {Icon} from './icons';

export const C = {
  y: '#ffcf2e', y2: '#fff4c7', ink: '#15161b', ink2: '#2a2c33', mute: '#5d6068', bg: '#f6f6f8',
  g: '#15a35f', g2: '#dcf4e7', r: '#e23b3b', r2: '#fde2e2', a: '#e0a800', a2: '#fff1bf', white: '#ffffff',
};
export const DISPLAY = '"Avenir Next", "Helvetica Neue", Arial, sans-serif';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};

// Fade/slide-in helper. Returns a style that appears at frame `at`.
const useIn = (at, dist = 30) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = spring({frame: f - at, fps, config: {damping: 200}, durationInFrames: 18});
  return {opacity: s, transform: `translateY(${(1 - s) * dist}px)`};
};

// Times at which n items appear, spread over the first 70% of the scene
const stagger = (n, dur, start = 14) => {
  const span = Math.max(dur * 0.7 - start, n * 8);
  return Array.from({length: n}, (_, i) => Math.round(start + (span * i) / Math.max(n, 1)));
};

const Heading = ({children, at = 0, color = C.ink, size = 58}) => (
  <h1 style={{...useIn(at), margin: 0, fontFamily: DISPLAY, fontWeight: 800, fontSize: size,
    letterSpacing: -1.5, lineHeight: 1.04, color}}>{children}</h1>
);

const Chip = ({children, css = 'g', big}) => {
  const map = {g: [C.g2, '#0d7a45'], r: [C.r2, '#b32222'], y: [C.a2, '#7d5a00']};
  const [bg, fg] = map[css] || map.g;
  return <span style={{background: bg, color: fg, fontFamily: DISPLAY, fontWeight: 700,
    fontSize: big ? 26 : 22, padding: big ? '8px 18px' : '6px 14px', borderRadius: 99, whiteSpace: 'nowrap'}}>{children}</span>;
};

const Pane = ({children, style}) => (
  <AbsoluteFill style={{background: C.white, padding: '118px 90px 70px', ...style}}>{children}</AbsoluteFill>
);

// ------------------------------------------------------------------ title
export const TitleScene = ({video, dur}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const pop = spring({frame: f - 6, fps, config: {damping: 14}});
  const bob = Math.sin(f / 12) * 8;
  return (
    <AbsoluteFill style={{background: C.y}}>
      <div style={{position: 'absolute', left: 90, top: 190, width: 650}}>
        <div style={useIn(4)}><span style={{background: C.ink, color: C.y, fontFamily: DISPLAY, fontWeight: 700,
          fontSize: 24, padding: '8px 18px', borderRadius: 99}}>{video.level} topic</span></div>
        <h1 style={{...useIn(10, 40), fontFamily: DISPLAY, fontWeight: 800, fontSize: 92, lineHeight: 0.98,
          letterSpacing: -3, margin: '26px 0 18px', color: C.ink}}>{video.title}</h1>
        <p style={{...useIn(18), fontFamily: DISPLAY, fontWeight: 500, fontSize: 36, margin: 0, color: C.ink}}>{video.subtitle}</p>
      </div>
      <svg width="470" height="420" viewBox="0 0 470 420" style={{position: 'absolute', right: 70, top: 170,
        transform: `scale(${0.6 + 0.4 * pop})`, transformOrigin: '50% 80%'}}>
        <polygon points="235,10 460,400 10,400" fill={C.ink} />
        <polygon points="235,58 420,378 50,378" fill={C.y} />
      </svg>
      <div style={{position: 'absolute', right: 70 + 235 - 75, top: 170 + 200 + bob, opacity: pop}}>
        <Icon name={video.icon} size={150} stroke={2.2} />
      </div>
    </AbsoluteFill>
  );
};

// ------------------------------------------------------------------ bullet points
export const PointsScene = ({scene, dur}) => {
  const times = stagger(scene.items.length, dur);
  return (
    <Pane>
      <div style={{display: 'flex', gap: 60}}>
        <div style={{flex: 1}}>
          <Heading>{scene.heading}</Heading>
          <div style={{marginTop: 44, display: 'grid', gap: 20}}>
            {scene.items.map((it, i) => (
              <div key={i} style={{...useIn(times[i]), display: 'flex', alignItems: 'center', gap: 22,
                background: C.bg, borderRadius: 18, padding: '20px 26px'}}>
                <span style={{width: 18, height: 18, background: C.y, border: `3px solid ${C.ink}`,
                  transform: 'rotate(45deg)', flex: 'none'}} />
                <span style={{fontFamily: DISPLAY, fontWeight: 600, fontSize: 33, color: C.ink}}>{it}</span>
              </div>
            ))}
          </div>
        </div>
        <div style={{...useIn(6), width: 300, height: 300, borderRadius: '50%', background: C.y, flex: 'none',
          display: 'grid', placeItems: 'center', marginTop: 60}}>
          <Icon name={scene.icon} size={150} />
        </div>
      </div>
    </Pane>
  );
};

// ------------------------------------------------------------------ big statement
export const BigScene = ({scene}) => {
  const f = useCurrentFrame();
  const w = interpolate(f, [10, 40], [0, 100], clamp);
  return (
    <AbsoluteFill style={{background: C.ink, justifyContent: 'center', padding: '0 110px'}}>
      <h1 style={{...useIn(4, 50), fontFamily: DISPLAY, fontWeight: 800, fontSize: 96, lineHeight: 1.02,
        letterSpacing: -3, color: C.y, margin: 0}}>{scene.text}</h1>
      <div style={{height: 10, width: `${w * 0.5}%`, background: C.y, margin: '34px 0 30px', borderRadius: 99}} />
      <p style={{...useIn(22), fontFamily: DISPLAY, fontWeight: 500, fontSize: 40, color: '#e8e9ec', margin: 0}}>{scene.sub}</p>
    </AbsoluteFill>
  );
};

// ------------------------------------------------------------------ message mock with red flags
const MessageBody = ({scene, shown}) => (
  <div style={{fontSize: 30, lineHeight: 1.55, color: C.ink, fontFamily: DISPLAY, fontWeight: 500}}>
    {scene.body.map((seg, i) => seg.flag ? (
      <span key={i} style={{background: shown >= seg.flag ? C.r2 : 'transparent',
        borderBottom: `4px solid ${shown >= seg.flag ? C.r : 'transparent'}`, borderRadius: 4, padding: '0 3px'}}>
        {seg.t}{shown >= seg.flag && <sup style={{background: C.r, color: '#fff', borderRadius: 99, fontSize: 18,
          fontWeight: 800, padding: '1px 8px', marginLeft: 4}}>{seg.flag}</sup>}
      </span>
    ) : <span key={i}>{seg.t}</span>)}
  </div>
);

export const MessageScene = ({scene, dur}) => {
  const f = useCurrentFrame();
  const times = stagger(scene.flags.length, dur, Math.round(dur * 0.22));
  const shown = times.filter((t) => f >= t).length;
  const isPhone = scene.channel !== 'email';
  const label = {email: 'Email', sms: 'Text message', chat: 'Chat message', call: 'Phone call'}[scene.channel];
  return (
    <Pane style={{background: C.bg}}>
      <div style={{display: 'flex', gap: 50, alignItems: 'flex-start'}}>
        <div style={{...useIn(0), flex: 'none', width: isPhone ? 540 : 680}}>
          <div style={{fontFamily: DISPLAY, fontWeight: 700, fontSize: 24, color: C.mute, marginBottom: 12}}>
            Example {label.toLowerCase()} · fictional
          </div>
          <div style={{background: C.white, borderRadius: isPhone ? 36 : 16, border: `${isPhone ? 10 : 3}px solid ${C.ink}`,
            overflow: 'hidden', boxShadow: '0 20px 40px rgba(0,0,0,.12)'}}>
            <div style={{background: scene.channel === 'call' ? C.ink : '#eceef1', color: scene.channel === 'call' ? '#fff' : C.ink,
              padding: '18px 26px', fontFamily: DISPLAY}}>
              <div style={{fontWeight: 700, fontSize: 24}}>{scene.from}</div>
              <div style={{fontWeight: 500, fontSize: 22, opacity: 0.8, marginTop: 4}}>{scene.subject}</div>
            </div>
            <div style={{padding: '26px 28px 32px'}}>
              {isPhone ? <div style={{background: scene.channel === 'call' ? C.y2 : '#e9e9ee', borderRadius: 22, padding: '18px 22px'}}>
                <MessageBody scene={scene} shown={shown} /></div> : <MessageBody scene={scene} shown={shown} />}
            </div>
          </div>
        </div>
        <div style={{flex: 1}}>
          <Heading size={50} at={4}>Spot the red flags</Heading>
          <div style={{marginTop: 30, display: 'grid', gap: 18}}>
            {scene.flags.map((fl, i) => (
              <div key={i} style={{...useIn(times[i]), display: 'flex', gap: 18, alignItems: 'center',
                background: C.white, borderRadius: 16, padding: '18px 22px', borderLeft: `8px solid ${C.r}`}}>
                <span style={{width: 44, height: 44, borderRadius: '50%', background: C.r, color: '#fff', flex: 'none',
                  display: 'grid', placeItems: 'center', fontFamily: DISPLAY, fontWeight: 800, fontSize: 24}}>{i + 1}</span>
                <span style={{fontFamily: DISPLAY, fontWeight: 600, fontSize: 28, color: C.ink}}>{fl}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </Pane>
  );
};

// ------------------------------------------------------------------ table of verdicts
export const TableScene = ({scene, dur}) => {
  const times = stagger(scene.rows.length, dur, 16);
  return (
    <Pane>
      <Heading>{scene.heading}</Heading>
      <div style={{marginTop: 40, display: 'grid', gap: 16}}>
        {scene.rows.map((r, i) => (
          <div key={i} style={{...useIn(times[i]), display: 'flex', justifyContent: 'space-between', alignItems: 'center',
            gap: 30, background: C.bg, borderRadius: 16, padding: '22px 28px',
            borderLeft: `10px solid ${r.css === 'g' ? C.g : r.css === 'y' ? C.a : C.r}`}}>
            <span style={{fontFamily: '"SF Mono", Menlo, monospace', fontSize: 31, color: C.ink, fontWeight: 600}}>{r.left}</span>
            <Chip css={r.css} big>{r.right}</Chip>
          </div>
        ))}
      </div>
    </Pane>
  );
};

// ------------------------------------------------------------------ do / don't
export const DoDontScene = ({scene, dur}) => {
  const n = Math.max(scene.do.length, scene.dont.length);
  const times = stagger(n * 2, dur, 14);
  const col = (items, good, offset) => (
    <div style={{flex: 1, background: good ? C.g2 : C.r2, borderRadius: 26, padding: '30px 34px'}}>
      <div style={{display: 'flex', alignItems: 'center', gap: 14, marginBottom: 20}}>
        <span style={{width: 56, height: 56, borderRadius: '50%', background: good ? C.g : C.r, display: 'grid', placeItems: 'center'}}>
          <Icon name={good ? 'check' : 'x'} size={34} color="#fff" stroke={3} /></span>
        <span style={{fontFamily: DISPLAY, fontWeight: 800, fontSize: 46, color: C.ink}}>{good ? 'Do' : "Don't"}</span>
      </div>
      {items.map((it, i) => (
        <div key={i} style={{...useIn(times[i * 2 + offset]), fontFamily: DISPLAY, fontWeight: 600, fontSize: 31,
          color: C.ink, padding: '12px 0', borderTop: i ? '2px solid rgba(0,0,0,.08)' : 'none'}}>{it}</div>
      ))}
    </div>
  );
  return (
    <Pane style={{paddingTop: 130}}>
      <div style={{display: 'flex', gap: 34}}>{col(scene.do, true, 0)}{col(scene.dont, false, 1)}</div>
    </Pane>
  );
};

// ------------------------------------------------------------------ numbered steps
export const StepsScene = ({scene, dur}) => {
  const times = stagger(scene.items.length, dur, 16);
  return (
    <Pane>
      <Heading>{scene.heading}</Heading>
      <div style={{marginTop: 44, display: 'grid', gridTemplateColumns: `repeat(${scene.items.length}, 1fr)`, gap: 22}}>
        {scene.items.map((it, i) => (
          <div key={i} style={{...useIn(times[i], 40), background: C.bg, borderRadius: 22, padding: '28px 26px', minHeight: 260}}>
            <div style={{width: 74, height: 74, borderRadius: '50%', background: C.ink, color: C.y, display: 'grid',
              placeItems: 'center', fontFamily: DISPLAY, fontWeight: 800, fontSize: 38, marginBottom: 22}}>{i + 1}</div>
            <div style={{fontFamily: DISPLAY, fontWeight: 600, fontSize: 31, lineHeight: 1.25, color: C.ink}}>{it}</div>
          </div>
        ))}
      </div>
    </Pane>
  );
};

// ------------------------------------------------------------------ ransomware lock screen
export const LockScene = () => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const secs = Math.max(0, 47 * 3600 + 59 * 60 + 59 - Math.floor(f / fps));
  const hh = String(Math.floor(secs / 3600)).padStart(2, '0');
  const mm = String(Math.floor((secs % 3600) / 60)).padStart(2, '0');
  const ss = String(secs % 60).padStart(2, '0');
  const files = ['Project_report.docx', 'Photos_2026', 'Marksheet.pdf', 'Thesis_final.pptx'];
  return (
    <AbsoluteFill style={{background: '#1b0a0a', padding: '120px 90px', color: '#fff'}}>
      <div style={{display: 'flex', gap: 60}}>
        <div style={{flex: 1}}>
          <div style={{...useIn(0), display: 'flex', alignItems: 'center', gap: 20}}>
            <Icon name="lock" size={80} color={C.r} stroke={2.4} />
            <span style={{fontFamily: DISPLAY, fontWeight: 800, fontSize: 60, color: C.r}}>Your files are encrypted</span>
          </div>
          <p style={{...useIn(14), fontFamily: DISPLAY, fontSize: 32, lineHeight: 1.45, color: '#f1d2d2', margin: '30px 0'}}>
            Pay 0.05 BTC within the time limit to get the key. After that, your files will be deleted.
          </p>
          <div style={{...useIn(24), fontFamily: '"SF Mono", Menlo, monospace', fontSize: 80, fontWeight: 700, color: '#fff'}}>{hh}:{mm}:{ss}</div>
          <div style={{...useIn(34), marginTop: 26, fontFamily: DISPLAY, fontSize: 24, color: '#c99'}}>Fictional example of a ransom note</div>
        </div>
        <div style={{width: 380, display: 'grid', gap: 16, alignContent: 'start'}}>
          {files.map((n, i) => (
            <div key={n} style={{...useIn(10 + i * 8), background: '#2a1212', border: '2px solid #5a2222', borderRadius: 14,
              padding: '16px 20px', display: 'flex', alignItems: 'center', gap: 14}}>
              <Icon name="lock" size={30} color={C.r} />
              <span style={{fontFamily: '"SF Mono", Menlo, monospace', fontSize: 22, color: '#f1d2d2'}}>{n}.locked</span>
            </div>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ------------------------------------------------------------------ recap
export const RecapScene = ({scene, dur}) => {
  const f = useCurrentFrame();
  const times = stagger(scene.items.length, dur, 14);
  const cta = interpolate(f, [dur * 0.72, dur * 0.72 + 15], [0, 1], clamp);
  return (
    <AbsoluteFill style={{background: C.y, padding: '120px 90px'}}>
      <Heading size={64}>Key takeaways</Heading>
      <div style={{marginTop: 40, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20}}>
        {scene.items.map((it, i) => (
          <div key={i} style={{...useIn(times[i]), display: 'flex', alignItems: 'center', gap: 18, background: C.white,
            borderRadius: 20, padding: '24px 26px'}}>
            <span style={{width: 50, height: 50, borderRadius: '50%', background: C.g, flex: 'none', display: 'grid', placeItems: 'center'}}>
              <Icon name="check" size={30} color="#fff" stroke={3} /></span>
            <span style={{fontFamily: DISPLAY, fontWeight: 700, fontSize: 31, color: C.ink}}>{it}</span>
          </div>
        ))}
      </div>
      <div style={{opacity: cta, transform: `scale(${0.9 + 0.1 * cta})`, transformOrigin: 'left center', marginTop: 46,
        display: 'inline-flex', alignSelf: 'flex-start', background: C.ink, color: C.y, fontFamily: DISPLAY, fontWeight: 800,
        fontSize: 38, padding: '20px 36px', borderRadius: 18}}>Now take the quiz →</div>
    </AbsoluteFill>
  );
};
