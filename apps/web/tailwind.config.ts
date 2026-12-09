import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        // 墨色正文 + 暖米背景 + 深墨绿主色 + 黄铜点缀（参考家居品牌站的配色）
        ink: "#211d19",
        "ink-soft": "#4a423a",
        muted: "#786f63",
        line: "#e6ddcf",
        "line-strong": "#d5c8b3",
        canvas: "#f7f3ec",
        "canvas-deep": "#efe6d7",
        surface: "#fffdf8",
        brand: "#1f4a3d",
        "brand-dark": "#163a2f",
        "brand-soft": "#e9eee7",
        brass: "#a9855a",
        "brass-soft": "#f2e7d6",
        accent: "#a9855a",
        "accent-soft": "#f5ecdd",
      },
      fontFamily: {
        display: [
          '"Songti SC"',
          '"Noto Serif SC"',
          '"Source Han Serif SC"',
          '"STSong"',
          '"SimSun"',
          "Georgia",
          "serif",
        ],
      },
      boxShadow: {
        xs: "0 1px 2px rgba(45, 38, 28, 0.045)",
        card: "0 1px 2px rgba(45, 38, 28, 0.04), 0 24px 60px -40px rgba(45, 38, 28, 0.35)",
        soft: "0 1px 3px rgba(45, 38, 28, 0.05), 0 20px 44px -30px rgba(45, 38, 28, 0.32)",
      },
      borderRadius: {
        xl2: "1.125rem",
      },
    },
  },
  plugins: [],
};

export default config;
