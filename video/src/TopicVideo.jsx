import React from 'react';
import {AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Logo} from './icons';
import {BigScene, C, DISPLAY, DoDontScene, LockScene, MessageScene, PointsScene, RecapScene,
  StepsScene, TableScene, TitleScene} from './scenes';

const SCENES = {
  title: TitleScene, points: PointsScene, big: BigScene, message: MessageScene, table: TableScene,
  dodont: DoDontScene, steps: StepsScene, lockscreen: LockScene, recap: RecapScene,
};
const DARK = new Set(['big', 'lockscreen']);
const NO_HEADER = new Set(['title']);

const Header = ({video, dark}) => (
  <div style={{position: 'absolute', left: 90, right: 90, top: 34, display: 'flex', alignItems: 'center', gap: 14,
    fontFamily: DISPLAY, color: dark ? '#fff' : C.ink}}>
    <Logo size={38} />
    <span style={{fontWeight: 800, fontSize: 26}}>CyberSafe</span>
    <span style={{opacity: 0.5, fontSize: 26}}>/</span>
    <span style={{fontWeight: 600, fontSize: 24}}>{video.title}</span>
    <span style={{marginLeft: 'auto', fontWeight: 700, fontSize: 20, padding: '6px 14px', borderRadius: 99,
      background: dark ? '#2a2c33' : C.y2, color: dark ? C.y : C.ink}}>{video.level}</span>
  </div>
);

const Progress = ({total}) => {
  const f = useCurrentFrame();
  return (
    <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, height: 8, background: 'rgba(0,0,0,.12)'}}>
      <div style={{height: '100%', width: `${(f / total) * 100}%`, background: C.ink}} />
    </div>
  );
};

const SceneWrap = ({scene, video, dur}) => {
  const f = useCurrentFrame();
  const fadeIn = interpolate(f, [0, 8], [0, 1], {extrapolateRight: 'clamp'});
  const Comp = SCENES[scene.type] || PointsScene;
  return (
    <AbsoluteFill style={{opacity: fadeIn}}>
      <Comp scene={scene} video={video} dur={dur} />
      {!NO_HEADER.has(scene.type) && <Header video={video} dark={DARK.has(scene.type)} />}
      {scene.audio && <Audio src={staticFile(scene.audio)} />}
    </AbsoluteFill>
  );
};

export const TopicVideo = ({video}) => {
  const {durationInFrames} = useVideoConfig();
  let from = 0;
  return (
    <AbsoluteFill style={{background: C.white}}>
      {video.scenes.map((s, i) => {
        const el = (
          <Sequence key={i} from={from} durationInFrames={s.frames}>
            <SceneWrap scene={s} video={video} dur={s.frames} />
          </Sequence>
        );
        from += s.frames;
        return el;
      })}
      <Progress total={durationInFrames} />
    </AbsoluteFill>
  );
};
