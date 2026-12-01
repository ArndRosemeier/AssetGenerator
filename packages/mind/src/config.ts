/**
 * The knobs of a mind. Times are in game minutes (as in Conversations). Defaults are a starting point for a
 * medieval town and are meant to be tuned by watching, not by theory.
 */

export interface MindConfig {
  /** How long a fact told or seen stays half remembered, before salience stretches it. 3 days. */
  evidenceHalfLife: number;
  /** The same for experiences (episodes). 7 days. */
  episodeHalfLife: number;
  /** Half-life multiplier at salience 0 and at salience 1: halfLife * lerp(min, max, salience). */
  salienceStretch: [number, number];
  /** Each rehearsal (retelling, recalling) multiplies the half-life by this, up to 60 days. */
  spacing: number;
  maxHalfLife: number;
  /** Below this strength a memory is gone. */
  forgetBelow: number;
  /** How far a fading memory's confidence falls: confidence * (1 - fadeDoubt * (1 - strength)). */
  fadeDoubt: number;
  /** Seeded spread of half-lives per memory, +-. */
  jitter: number;
  /** Default staleness of a claim, minutes (1 day). */
  staleness: number;
  /** A rival claim this close to the best (by score) makes the belief a conflict. */
  conflictRatio: number;
  /** How many facts and episodes a person holds; past this the weakest go. */
  evidenceCapacity: number;
  episodeCapacity: number;
  /** Episodes less salient than this that repeat (same kind, same people, same place) merge into one habit. */
  habitualBelow: number;
  /** Feelings: the quick part of an impression cools with this half-life (12 h); `lasting` of it stays. */
  heatHalfLife: number;
  lasting: number;
  /** Familiarity: each meeting brings it this much closer to 1; it fades over this half-life (30 days). */
  familiarityGain: number;
  familiarityHalfLife: number;
  /** Starting relation to a stranger. */
  strangerTrust: number;
  /** Talk: minutes per piece of news passed in a meeting. */
  minutesPerTelling: number;
  /** Nothing is passed on that its teller holds with less confidence than this. */
  shareBelow: number;
  /** News is fresh for about this long (half-life, 2 days). */
  freshHalfLife: number;
  /** A told claim arrives with the teller's confidence times this. */
  tellFidelity: number;
  /** Chance per telling that a detail changes, before the teller's memory strength and the hops scale it. */
  mutationBase: number;
  /** How much less sure a bystander who overheard is than the one told. */
  overhearClarity: number;
  /** How strongly retelling refreshes the teller's memory. */
  rehearseOnTell: number;
  /** Trust in a teller rises this much when their word proves true, falls `trustLoss` when it proves false. */
  trustGain: number;
  trustLoss: number;
  /** What was heard counts this much towards judging someone, against what was seen. */
  hearsayWeight: number;
  /** Mood drifts back to where a person's traits make it rest with this half-life (6 h), longer for the anxious. */
  moodHalfLife: number;
  /** How far one emotion moves the mood: PAD of the emotion times its intensity times this. */
  moodGain: number;
  /** How far traits move the resting mood: Mehrabian's trait-to-mood weights times this. */
  moodRest: number;
  /** Below this an emotion is over; a person holds at most `emotionCapacity` at once, the faintest go. */
  emotionBelow: number;
  emotionCapacity: number;
  /** How near a danger that names nobody they know and none of their places feels (a troll somewhere). */
  distantThreat: number;
  /**
   * How long the chronicle (the ground truth's log, for the audit) keeps who met whom, and happenings nobody holds
   * anything of any more, minutes (3 days). Older ones are let go, so a long game's saves do not grow without end.
   */
  chronicleKeep: number;
}

export const DEFAULT_CONFIG: MindConfig = {
  evidenceHalfLife: 3 * 1440,
  episodeHalfLife: 7 * 1440,
  salienceStretch: [0.5, 3],
  spacing: 1.5,
  maxHalfLife: 60 * 1440,
  forgetBelow: 0.05,
  fadeDoubt: 0.4,
  jitter: 0.2,
  staleness: 1440,
  conflictRatio: 0.6,
  evidenceCapacity: 256,
  episodeCapacity: 128,
  habitualBelow: 0.3,
  heatHalfLife: 720,
  lasting: 0.25,
  familiarityGain: 0.15,
  familiarityHalfLife: 30 * 1440,
  strangerTrust: 0,
  minutesPerTelling: 3,
  shareBelow: 0.25,
  freshHalfLife: 2 * 1440,
  tellFidelity: 0.9,
  mutationBase: 0.08,
  overhearClarity: 0.6,
  rehearseOnTell: 0.3,
  trustGain: 0.05,
  trustLoss: 0.2,
  hearsayWeight: 0.5,
  moodHalfLife: 360,
  moodGain: 0.5,
  moodRest: 0.5,
  emotionBelow: 0.05,
  emotionCapacity: 16,
  distantThreat: 0.3,
  chronicleKeep: 3 * 1440,
};

/**
 * A person's dispositions, 0..1, 0.5 ordinary: the ones beliefs and talk read. They follow from a person's traits
 * (`dispositionsFrom` in traits.ts) unless a game sets them by hand.
 */
export interface Dispositions {
  /** Believes what they are told. */
  credulity: number;
  /** Passes news on. */
  talkativeness: number;
  /** Asks for news (an innkeeper, a busybody): others tell them more readily. */
  inquisitiveness: number;
  /** Keeps quiet about friends' faults and private things. */
  discretion: number;
  /** Remembers long. */
  retention: number;
  /** Gets details right when retelling. */
  precision: number;
}

export const ORDINARY: Dispositions = { credulity: 0.5, talkativeness: 0.5, inquisitiveness: 0.5, discretion: 0.5, retention: 0.5, precision: 0.5 };
