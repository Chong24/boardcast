export type Cover = {
  /** 封面主标题（话题） */
  title: string;
  /** 封面副标题 */
  subtitle: string;
  /** 封面 emoji 图标 */
  emoji: string;
  /** 渐变起始色（十六进制） */
  from: string;
  /** 渐变结束色（十六进制） */
  to: string;
};

/**
 * 默认示例数据：5 张封面，今日封面固定在中间（index = 2）。
 * 实际生产时由后端每日传入：把「今日话题」放在 todayIndex 位置，
 * 其余位置放同账号调性的其他话题封面（用于横移铺垫）。
 */
export const sampleCovers: Cover[] = [
  {
    title: "为什么越努力越焦虑",
    subtitle: "普通人的内耗真相",
    emoji: "🌀",
    from: "#5b6bff",
    to: "#3a2f8f",
  },
  {
    title: "30 岁该不该换行",
    subtitle: "人生第二曲线",
    emoji: "🌅",
    from: "#ff8a5b",
    to: "#ff5e7a",
  },
  {
    title: "AI 会不会抢走我的工作",
    subtitle: "普通人的生存指南",
    emoji: "🤖",
    from: "#4f8cff",
    to: "#2b5fd6",
  },
  {
    title: "攒钱还是搞钱",
    subtitle: "钱包保卫战",
    emoji: "💰",
    from: "#ffc24b",
    to: "#ff8a3d",
  },
  {
    title: "独居是自由还是孤独",
    subtitle: "一个人的生活",
    emoji: "🌿",
    from: "#3fcf9b",
    to: "#1f9e8f",
  },
];

export const openingProps = {
  channelName: "普通人的播客",
  handle: "@普通人的播客",
  tagline: "每天一个真问题",
  covers: sampleCovers,
  /** 今日话题在 covers 中的下标；页面上选了第几个话题就传几 */
  todayIndex: 2,
  accent: "#4f8cff",
  gradientFrom: "#10122a",
  gradientTo: "#070710",
  /** 集数，如 12 */
  episodeNumber: 12,
  /** 顶部标签条，如 ["个人观点·仅供参考", "认知觉醒 | 提升自己 | 思维模式"] */
  tags: ["个人观点·仅供参考", "认知觉醒 | 提升自己 | 思维模式"],
  durationInFrames: 240,
};
