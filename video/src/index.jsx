import React from 'react';
import {Composition, registerRoot} from 'remotion';
import {TopicVideo} from './TopicVideo';

const FPS = 30;
const sample = {
  slug: 'sample', title: 'Sample topic', subtitle: 'Preview', level: 'Basic', icon: 'shield',
  scenes: [{type: 'title', frames: 90}, {type: 'recap', items: ['One', 'Two'], frames: 120}],
};

const Root = () => (
  <Composition
    id="Topic"
    component={TopicVideo}
    fps={FPS}
    width={1280}
    height={720}
    durationInFrames={210}
    defaultProps={{video: sample}}
    calculateMetadata={({props}) => ({
      durationInFrames: props.video.scenes.reduce((n, s) => n + s.frames, 0),
    })}
  />
);

registerRoot(Root);
