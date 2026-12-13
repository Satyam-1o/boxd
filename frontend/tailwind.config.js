/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          bg: "#0a0a0a",
          panel: "#0f0f0f",
          panel2: "#141414",
          line: "#1e1e1e",
          line2: "#2a2a2a",
        },
        fg: {
          DEFAULT: "#e6e6e6",
          muted: "#8a8a8a",
          faint: "#5f5f5f",
        },
        accent: {
          DEFAULT: "#4a9dff",
          rust: "#c1663f",
          green: "#4ade80",
        },
      },
      fontFamily: {
        mono: [
          "JetBrains Mono",
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "monospace",
        ],
        serif: ["Instrument Serif", "Georgia", "serif"],
      },
      keyframes: {
        fadeUp: {
          "0%": { opacity: "0", transform: "translateY(12px)" },
          "100%": { opacity: "1", transform: "none" },
        },
        fadeIn: {
          "0%": { opacity: "0" },
          "100%": { opacity: "1" },
        },
        blink: {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0" },
        },
        glow: {
          "0%, 100%": { opacity: "0.35", transform: "translate(0,0) scale(1)" },
          "50%": { opacity: "0.6", transform: "translate(0,-12px) scale(1.08)" },
        },
        growX: {
          "0%": { transform: "scaleX(0)" },
          "100%": { transform: "scaleX(1)" },
        },
        shimmer: {
          "0%": { transform: "translateX(-100%)" },
          "100%": { transform: "translateX(200%)" },
        },
      },
      animation: {
        "fade-up": "fadeUp 0.6s cubic-bezier(0.22, 1, 0.36, 1) both",
        "fade-in": "fadeIn 0.7s ease both",
        blink: "blink 1.1s step-end infinite",
        glow: "glow 8s ease-in-out infinite",
        "grow-x": "growX 0.8s cubic-bezier(0.22, 1, 0.36, 1) both",
        shimmer: "shimmer 1.6s infinite",
      },
    },
  },
  plugins: [],
};
