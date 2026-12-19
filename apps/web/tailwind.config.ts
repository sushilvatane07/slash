import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#171B1F",
        canvas: "#F5F6F4",
        surface: "#FFFFFF",
        muted: "#5B656C",
        "muted-subtle": "#69737A",
        border: "#DCE1E3",
        "border-strong": "#BFC7CB",
        accent: {
          DEFAULT: "#315D73",
          hover: "#264B5E",
          subtle: "#EBF0F3",
        },
        danger: {
          DEFAULT: "#9E2A2B",
          hover: "#7D2021",
          subtle: "#F9ECEC",
        },
        success: {
          DEFAULT: "#266341",
          subtle: "#EBF3EE",
        },
        warning: {
          DEFAULT: "#7A5411",
          subtle: "#F7F1E3",
        },
      },
      borderRadius: {
        control: "4px",
        card: "6px",
      },
      boxShadow: {
        card: "0 1px 2px rgba(23, 27, 31, 0.04)",
      },
      spacing: {
        1: "4px",
        2: "8px",
        3: "12px",
        4: "16px",
        6: "24px",
        8: "32px",
        12: "48px",
        16: "64px",
      },
    },
  },
  plugins: [],
};

export default config;
