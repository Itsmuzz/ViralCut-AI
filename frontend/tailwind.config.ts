import type { Config } from "tailwindcss";
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#0b0b0f", card: "#14141b", line: "#2a2a35", muted: "#9a9aab",
        brand: { DEFAULT: "#8b5cf6", dark: "#7c3aed" }, accent: "#22d3ee",
      },
      borderRadius: { xl: "14px", "2xl": "18px" },
    },
  },
  plugins: [],
} satisfies Config;
