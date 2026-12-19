import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "jsdom",
    include: ["tests/js/unit/**/*.test.{js,mjs}"],
    clearMocks: true,
    reporters: ["verbose"],
  },
});
