import type { Config } from "tailwindcss";
const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#06080C", panel: "#0C1016", panel2: "#10151D", line: "#1A222E", line2: "#263142",
        text: "#E7ECF4", mute: "#8591A3", dim: "#5B6678",
        cyan: { DEFAULT: "#35D0FF", dim: "#1B8AAE" }, blue: "#4C7DFF",
        threat: "#FF5C5C", amber: "#F4B740", ok: "#3DDC97",
      },
      fontFamily: { display: ["var(--font-display)", "ui-sans-serif", "system-ui", "sans-serif"],
                    mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
                    sans: ["var(--font-sans)", "ui-sans-serif", "system-ui", "sans-serif"] },
      boxShadow: { card: "0 1px 0 0 rgba(255,255,255,0.03) inset, 0 20px 40px -24px rgba(0,0,0,0.8)" },
    },
  },
  plugins: [],
};
export default config;
