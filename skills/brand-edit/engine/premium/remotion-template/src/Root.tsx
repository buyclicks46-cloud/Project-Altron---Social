import React from 'react';
import {Composition} from 'remotion';
import {Reel} from './Reel';
import planJson from './plan.json';
import type {Plan} from './types';

const plan = planJson as unknown as Plan;

export const RemotionRoot: React.FC = () => (
  <Composition
    id="Reel"
    component={Reel}
    durationInFrames={Math.max(1, Math.round(plan.durationInSeconds * plan.fps))}
    fps={plan.fps}
    width={plan.width}
    height={plan.height}
  />
);
