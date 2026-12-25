// The six classes used in the paper, as returned by the API
export const EMOTIONS = ['happiness', 'sadness', 'anger', 'fear', 'surprise', 'neutral'] as const;
export type Emotion = (typeof EMOTIONS)[number];

// Older records may use other names; contempt and disgust are part of fear in the paper's dataset
const ALIASES: Record<string, Emotion> = {
  happy: 'happiness', sad: 'sadness', angry: 'anger', surprised: 'surprise',
  fearful: 'fear', disgust: 'fear', disgusted: 'fear', contempt: 'fear',
};

export const EMOTION_EMOJI: Record<Emotion, string> = {
  happiness: '😊', sadness: '😢', anger: '😠', fear: '😨', surprise: '😲', neutral: '😐',
};

export const EMOTION_COLOR: Record<Emotion, string> = {
  happiness: 'bg-[#10B981]', sadness: 'bg-[#3B82F6]', anger: 'bg-[#EF4444]',
  fear: 'bg-[#8B5CF6]', surprise: 'bg-[#F59E0B]', neutral: 'bg-[#6B7280]',
};

export function toEmotion(name: string | null | undefined): Emotion | undefined {
  const key = (name ?? '').toLowerCase();
  return EMOTIONS.find((e) => e === key) ?? ALIASES[key];
}

export const emotionEmoji = (name: string | null | undefined) => {
  const emotion = toEmotion(name);
  return emotion ? EMOTION_EMOJI[emotion] : '🤔';
};
